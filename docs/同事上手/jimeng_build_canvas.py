#!/usr/bin/env python3
"""
即梦画布一键搭建：按 spec.json 新建画布、上传参考图、挂 1 个生图节点 + 1 个视频节点。
只保存草稿，不运行、不扣积分；生成由人在网页端手动点。重复执行按节点标题复用，不会重复上传。

用法：python jimeng_build_canvas.py spec.json
依赖：已安装并登录 dreamina-canvas（即梦画布 CLI），Python 3.8+，无第三方库。

spec.json 示例（路径相对 spec.json 所在目录，文件用 UTF-8 保存）：
{
  "canvas_name": "08_塘下问路_中心小学",
  "refs": [
    {"key": "photo",  "file": "素材/人物照.jpg",   "title": "参考_人物照"},
    {"key": "facade", "file": "素材/目的地正面.jpg", "title": "参考_目的地门头"},
    {"key": "street", "file": "素材/门前环境.jpg",   "title": "参考_门前环境"}
  ],
  "image": {"title": "生图_人物全身定妆", "model": "seedream_5.5", "ratio": "9:16",
            "resolution": "1.5K", "ref": "photo", "prompt": "……"},
  "video": {"title": "视频_成片", "model": "dreamina_happywan", "mode": "m2v", "ratio": "9:16",
            "resolution": "720P", "duration": 13, "refs": ["image", "facade", "street"],
            "prompt": "…… <<image>> …… <<facade>> …… <<street>> ……"}
}
视频提示词里用 <<key>> 指代参考图（key 为 refs 里的 key，生图节点固定为 image），脚本会换成画布节点引用。
返修：改了哪个节点的提示词，就给它的 title 加版本号（如 _v2）；改了人物图时，视频节点的 title 也一起加版本号。
canvas_name 变了（例如复制旧项目文件夹改成新项目）会自动新建画布。
"""
import json
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path

REF_RE = re.compile(r"<<(\w+)>>")


def fail(msg):
    sys.exit("出错：" + msg)


def run_cli(args, retries=1):
    last = ""
    for i in range(1, retries + 1):
        p = subprocess.run(["dreamina-canvas", "--non-interactive", "--format", "json"] + args,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode == 0:
            return json.loads(p.stdout)
        last = f"dreamina-canvas {' '.join(args[:2])} 失败\n{p.stdout}\n{p.stderr}"
        if i < retries:
            time.sleep(2)
    fail(last)


def pick(d, *paths):
    for path in paths:
        cur = d
        for k in path.split("."):
            cur = cur.get(k) if isinstance(cur, dict) else None
        if cur:
            return cur
    return None


def need(value, what, resp):
    if not value:
        fail(f"{what}没有取到，CLI 返回：{json.dumps(resp, ensure_ascii=False)[:500]}")
    return value


def check_spec(spec):
    for k in ("canvas_name", "refs", "image", "video"):
        if k not in spec:
            fail(f"spec.json 缺少 {k}")
    keys = [r["key"] for r in spec["refs"]]
    if {"image", "video"} & set(keys):
        fail("refs 的 key 不能叫 image 或 video（这两个名字留给生成节点）")
    if spec["image"]["ref"] not in keys:
        fail(f"image.ref 写的是 {spec['image']['ref']}，refs 里没有这个 key")
    allowed = set(keys) | {"image"}
    vrefs = spec["video"]["refs"]
    bad = [k for k in vrefs if k not in allowed]
    if bad:
        fail(f"video.refs 里的 {bad} 在 refs 里找不到")
    used = set(REF_RE.findall(spec["video"]["prompt"]))
    if used - set(vrefs):
        fail(f"视频提示词用了 {sorted(used - set(vrefs))}，但 video.refs 里没有")
    if set(vrefs) - used:
        fail(f"video.refs 里的 {sorted(set(vrefs) - used)} 在视频提示词里没有用 <<key>> 提到")


def main():
    if len(sys.argv) != 2:
        sys.exit("用法：python jimeng_build_canvas.py spec.json")
    spec_path = Path(sys.argv[1]).resolve()
    base = spec_path.parent
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    check_spec(spec)

    if not run_cli(["auth", "status"], retries=3).get("data", {}).get("loggedIn"):
        fail("即梦还没登录：先运行 dreamina-canvas auth login，在浏览器里完成授权后再执行本脚本。")

    state_path = base / "canvas_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8-sig")) if state_path.exists() else {}
    if state.get("canvas_name") != spec["canvas_name"]:
        state = {"canvas_name": spec["canvas_name"]}

    def save():
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    if not state.get("created"):
        state.setdefault("projectId", str(uuid.uuid4()))
        save()
        r = run_cli(["canvas", "create", spec["canvas_name"], "--project-id", state["projectId"]], retries=3)
        state["projectId"] = need(pick(r, "data.project.projectId", "data.projectId"), "画布 ID", r)
        state["webUrl"] = pick(r, "data.project.webUrl") or f"https://jimeng.jianying.com/ai-tool/ai-canvas/{state['projectId']}"
        state["created"] = True
        save()
    pid = state["projectId"]
    print(f"画布：{spec['canvas_name']}")

    existing = {}
    offset = 0
    while True:
        ls = run_cli(["node", "ls", "--project-id", pid, "--limit", "50", "--offset", str(offset)], retries=3)
        d = ls.get("data", {})
        items = d.get("items", [])
        for it in items:
            if it.get("title"):
                existing[it["title"]] = it["nodeId"]
        offset += len(items)
        if not d.get("hasMore") or not items or offset > 1000:
            break

    nodes = {}
    res_ids = state.setdefault("resourceIds", {})
    for i, ref in enumerate(spec["refs"]):
        title = ref["title"]
        if title in existing:
            nodes[ref["key"]] = existing[title]
            print(f"  复用素材 {title}")
            continue
        f = (base / ref["file"]).resolve()
        if not f.exists():
            fail(f"找不到素材文件：{f}")
        mtype = ref.get("type", "image")
        res_ids.setdefault(title, str(uuid.uuid4()))
        save()
        up = run_cli(["resource", "upload", "--project-id", pid, "--file", str(f), "--type", mtype,
                      "--name", title, "--resource-id", res_ids[title]], retries=3)
        rid = need(pick(up, "data.resourceId", "data.resource.resourceId"), f"{title} 的资源 ID", up)
        nd = run_cli(["node", "create", mtype, "--project-id", pid, "--title", title,
                      "--import-kind", "local_upload", "--resource-id", rid,
                      "--x", "0", "--y", str(i * 520)])
        nodes[ref["key"]] = need(pick(nd, "data.node.nodeId", "data.nodeId"), f"{title} 的节点 ID", nd)
        print(f"  上传素材 {title}")

    def existing_prompt(nid):
        r = run_cli(["node", "show", "--project-id", pid, "--node-id", nid], retries=3)
        ns = r.get("data", {}).get("nodes", [])
        return ((ns[0].get("node") or {}).get("generation") or {}).get("prompt", "") if ns else ""

    def reuse_or_create(key, title, prompt, create_args):
        if title in existing:
            if existing_prompt(existing[title]).strip() != prompt.strip():
                fail(f"画布上已有「{title}」，但提示词或引用变了。把 spec.json 里这个节点的 title 加上版本号（如 {title}_v2）再重跑。")
            nodes[key] = existing[title]
            print(f"  复用节点 {title}")
            return False
        nd = run_cli(create_args + ["--prompt", prompt])
        nodes[key] = need(pick(nd, "data.node.nodeId", "data.nodeId"), f"{title} 的节点 ID", nd)
        print(f"  挂上节点 {title}")
        return True

    img = spec["image"]
    img_new = reuse_or_create("image", img["title"], img["prompt"],
                              ["node", "create", "image", "--project-id", pid, "--title", img["title"],
                               "--mode", "i2i", "--model", img.get("model", "seedream_5.5"),
                               "--ratio", img.get("ratio", "9:16"), "--resolution", img.get("resolution", "1.5K"),
                               "--count", "1", "--ref", f"node:{nodes[img['ref']]}", "--x", "520", "--y", "0"])

    vid = spec["video"]
    prompt = REF_RE.sub(lambda m: "{{node:" + nodes[m.group(1)] + "}}", vid["prompt"])
    if img_new and vid["title"] in existing:
        fail(f"人物图节点是新挂的，但视频节点「{vid['title']}」沿用旧标题。把视频 title 也加上版本号再重跑。")
    vargs = ["node", "create", "video", "--project-id", pid, "--title", vid["title"],
             "--mode", vid.get("mode", "m2v"), "--model", vid.get("model", "dreamina_happywan"),
             "--ratio", vid.get("ratio", "9:16"), "--resolution", vid.get("resolution", "720P"),
             "--duration", str(vid["duration"]), "--count", "1", "--x", "1040", "--y", "520"]
    for key in vid["refs"]:
        vargs += ["--ref", f"node:{nodes[key]}"]
    reuse_or_create("video", vid["title"], prompt, vargs)

    q = subprocess.run(["dreamina-canvas", "--non-interactive", "--format", "json", "node", "quote",
                        "--project-id", pid, "--node-id", nodes["image"], "--node-id", nodes["video"]],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    quotes = {}
    try:
        for it in json.loads(q.stdout).get("data", {}).get("items", []):
            quotes[it.get("nodeId")] = it.get("maxCredits")
    except (ValueError, AttributeError):
        pass

    def show_quote(nid):
        c = quotes.get(nid)
        return f"最多 {c} 积分" if c is not None else "以网页显示为准（人物图出好后才能报价）"

    state["nodes"] = nodes
    save()
    print("\n完成，全部是草稿，没有扣积分。")
    print(f"画布链接：{state['webUrl']}")
    print(f"人物图节点：{show_quote(nodes['image'])}（1.5K 网页端通常可免费抽，以网页显示为准）")
    print(f"视频节点：{show_quote(nodes['video'])}（需要即梦会员或足够积分）")
    print(f"下一步：打开链接 → 先点「{img['title']}」生成并确认像本人 → 再点「{vid['title']}」生成。")


if __name__ == "__main__":
    main()
