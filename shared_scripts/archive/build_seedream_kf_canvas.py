#!/usr/bin/env python3
"""红果 AI 短剧 v10.4 Stage 4 Seedream 5.5 高危首帧即梦画布建稿与拉回工具。
职责：
  1. `create`: 收集 storyboard.json 中全部 kf_engine=seedream55 镜，调用 cloud_batch_qwen21
     的双引擎 select_refs(..., engine="seedream55")（上限 10 图）与 build_prompt(...)，
     将 <imageN> 精准映射为即梦 {{node:<nodeId>}} 占位符，创建 0 积分纯草稿画布（绝不带 --run），
     去重上传参考图并建立 --ref node:<id> 上游连线，写入 dreamina_kf_manifest.json。
  2. `pull`: 按 dreamina_kf_manifest.json 查询各镜已选中成品 resourceId，下载并标准化为
     PNG 写入 <ep_dir>/keyframes/{shot}.png。
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cloud_batch_qwen21 as qwen21
import kf_qc

IMG_TAG_RE = re.compile(r"<image(\d+)>")
NEG_CHECK_RE = re.compile(r"(严禁|绝不|绝无|无文字)")


def run_cli(args: list[str]) -> dict:
    exe = shutil.which("dreamina-canvas")
    if not exe:
        raise RuntimeError("未找到 dreamina-canvas CLI，请确认已安装并在 PATH 中")
    cmd = [exe, *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    raw = (proc.stdout or "").strip()
    if proc.returncode != 0:
        raise RuntimeError(f"dreamina-canvas 执行失败 (rc={proc.returncode}):\nCMD: {' '.join(cmd)}\nOUT: {raw}\nERR: {proc.stderr}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"dreamina-canvas 返回非 JSON：{e}\nRAW: {raw[:600]}") from e
    if isinstance(data, dict) and data.get("ok") is False:
        raise RuntimeError(f"dreamina-canvas 接口返回错误：{json.dumps(data.get('error', data), ensure_ascii=False)}")
    return data


def resolve_asset_file(work_root: Path, bible: dict, ref_key: str) -> Path:
    assets_map = bible.get("assets", {})
    if ref_key.startswith("kf_anchor:"):
        raw = ref_key.split(":", 1)[1].strip()
        fname = raw if raw.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) else f"{raw}.png"
        cands = [work_root / "keyframes" / fname, work_root / "assets" / fname, work_root.parent / "assets" / fname]
    else:
        fname = assets_map.get(ref_key, "")
        if not fname:
            raise KeyError(f"参考图键 `{ref_key}` 未在 series_bible.assets 中注册")
        cands = [work_root / "assets" / fname, work_root.parent / "assets" / fname]
    for p in cands:
        if p.is_file():
            return p.resolve()
    raise FileNotFoundError(f"参考图物理文件缺失：`{ref_key}` -> `{fname}`（已检索 {[str(c) for c in cands]}）")


def collect_seedream_plan(sb_path: Path, shots_filter: set[str] | None = None) -> tuple[Path, dict, dict, list[dict]]:
    work_root = sb_path.resolve().parent
    cfg = json.loads(sb_path.read_text(encoding="utf-8"))
    bible = qwen21.load_bible(cfg, work_root)
    items: list[dict] = []
    for s in cfg.get("scenes", []):
        sid = s["shot"]
        if shots_filter is not None:
            if sid not in shots_filter:
                continue
        else:
            eng = str(s.get("kf_engine", "") or "").lower().strip() or kf_qc.classify_kf_engine(s)[0]
            if eng != "seedream55":
                continue
        refs = qwen21.select_refs(s, bible, engine="seedream55")
        if not refs:
            raise ValueError(f"[{sid}] Seedream 5.5 参考图 refs 为空")
        if len(refs) > 10:
            raise ValueError(f"[{sid}] Seedream 5.5 参考图超过 10 张上限：{len(refs)}")
        prompt_raw = qwen21.build_prompt(s, refs, bible, engine="seedream55")
        expected = {f"<image{i+1}>" for i in range(len(refs))}
        found = set(re.findall(r"<image\d+>", prompt_raw))
        if found != expected:
            raise ValueError(f"[{sid}] <imageN> 标签不一致：期望={sorted(expected)} 实际={sorted(found)}")
        if m_neg := NEG_CHECK_RE.search(prompt_raw):
            raise ValueError(f"[{sid}] 正向 Prompt 含负向禁用词：`{m_neg.group(0)}`")
        if "。。" in prompt_raw:
            raise ValueError(f"[{sid}] Prompt 含连续双句号 `。。`")
        ref_files = {rk: resolve_asset_file(work_root, bible, rk) for rk in refs}
        items.append({
            "shot": sid,
            "subject": s.get("subject", ""),
            "shot_size": s.get("shot_size", ""),
            "composition_type": s.get("composition_type", ""),
            "env_zone": s.get("env_zone", ""),
            "kf_tier": s.get("kf_tier") or kf_qc.classify_kf_tier(s)[0],
            "refs": refs,
            "ref_files": ref_files,
            "prompt_raw": prompt_raw,
        })
    return work_root, cfg, bible, items


def translate_prompt_to_nodes(prompt_raw: str, refs: list[str], ref_node_map: dict[str, str]) -> str:
    def _repl(m: re.Match) -> str:
        idx = int(m.group(1)) - 1
        if idx < 0 or idx >= len(refs):
            raise IndexError(f"占位符 {m.group(0)} 越界（refs 长度={len(refs)}）")
        rk = refs[idx]
        nid = ref_node_map[rk]
        return f"{{{{node:{nid}}}}}"

    out = IMG_TAG_RE.sub(_repl, prompt_raw)
    if IMG_TAG_RE.search(out):
        raise ValueError(f"转换后仍残留未替换的 <imageN> 标签：{out}")
    return out


def _extract_nested(obj: dict, *paths: tuple[str, ...]) -> str:
    for path in paths:
        cur = obj
        for k in path:
            if isinstance(cur, dict) and k in cur:
                cur = cur[k]
            else:
                cur = None
                break
        if isinstance(cur, str) and cur.strip():
            return cur.strip()
    return ""


def _pick_node_resource_id(show_resp: dict) -> str:
    data = show_resp.get("data", show_resp) if isinstance(show_resp, dict) else {}
    node = data.get("node")
    if not isinstance(node, dict):
        nodes = data.get("nodes") or data.get("found") or []
        if isinstance(nodes, list) and nodes and isinstance(nodes[0], dict):
            node = nodes[0]
        else:
            node = data if isinstance(data, dict) else {}
    for key in ("selectedResourceId", "selected_resource_id", "primaryResourceId"):
        val = node.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    res_list = node.get("resources") or []
    if isinstance(res_list, list):
        for r in res_list:
            if isinstance(r, dict):
                st = str(r.get("status", "")).lower()
                rid = str(r.get("resourceId") or r.get("id") or "").strip()
                if rid and st in ("", "succeeded", "success", "completed", "ready"):
                    return rid
    return ""


def cmd_create(args: argparse.Namespace) -> None:
    sb_path = Path(args.storyboard).resolve()
    shots_filter = None
    if args.shots:
        shots_filter = {s.strip().upper() for s in args.shots.replace(" ", ",").split(",") if s.strip()}
    work_root, cfg, _bible, items = collect_seedream_plan(sb_path, shots_filter=shots_filter)
    if not items:
        print("[OK] 未匹配到任何 seedream55 首帧镜，无需建稿。")
        return

    unique_refs: list[tuple[str, Path]] = []
    seen_rk: set[str] = set()
    for it in items:
        for rk in it["refs"]:
            if rk not in seen_rk:
                seen_rk.add(rk)
                unique_refs.append((rk, it["ref_files"][rk]))

    if args.dry_run:
        fake_map = {rk: f"node_ref_{rk}" for rk, _ in unique_refs}
        print(f"[DRY-RUN] Seedream 5.5 高危首帧建稿预演：{len(items)} 镜 | 去重参考图 {len(unique_refs)} 张（0 积分，不调 CLI）")
        for rk, p in unique_refs:
            print(f"  [REF] {rk:15s} -> {p.name}")
        print("")
        for it in items:
            translated = translate_prompt_to_nodes(it["prompt_raw"], it["refs"], fake_map)
            print(f"  [{it['shot']}] ({it['kf_tier']} · {it['shot_size']}/{it['composition_type']} · {len(it['refs'])} refs={it['refs']})")
            print(f"    {translated}")
        print(f"\n[OK] DRY-RUN 校验全部通过：{len(items)} 镜 0 残留 <imageN>、0 负向禁词、0 缺失文件。")
        return

    ep_tag = str(cfg.get("episode", "EP01")).replace(".", "")
    proj_name = args.name or f"{cfg.get('project', work_root.name)}_{ep_tag}_高危首帧"
    if args.project_id:
        project_id = args.project_id.strip()
        web_url = f"https://jimeng.jianying.com/ai-tool/ai-canvas/{project_id}"
    else:
        c_resp = run_cli(["canvas", "create", proj_name, "--use", "--non-interactive", "--format", "json"])
        project_id = _extract_nested(c_resp, ("data", "project", "projectId"), ("data", "projectId"))
        web_url = _extract_nested(c_resp, ("data", "project", "webUrl"), ("data", "webUrl")) or (
            f"https://jimeng.jianying.com/ai-tool/ai-canvas/{project_id}"
        )
        if not project_id:
            raise RuntimeError(f"创建画布未返回 projectId：{json.dumps(c_resp, ensure_ascii=False)}")

    print(f"[CANVAS] projectId={project_id} | {web_url}", flush=True)
    ref_node_map: dict[str, str] = {}
    ref_records: dict[str, dict] = {}
    for rk, fpath in unique_refs:
        up = run_cli(["resource", "upload", "--file", str(fpath), "--project-id", project_id, "--format", "json"])
        res_id = _extract_nested(up, ("data", "resourceId"), ("data", "resource", "resourceId"))
        if not res_id:
            raise RuntimeError(f"上传参考图 {rk} 未返回 resourceId：{json.dumps(up, ensure_ascii=False)}")
        nd = run_cli([
            "node", "create", "image", "--project-id", project_id,
            "--resource-id", res_id, "--import-kind", "local_upload",
            "--title", f"REF_{rk}", "--non-interactive", "--format", "json",
        ])
        nid = _extract_nested(nd, ("data", "node", "nodeId"), ("data", "nodeId"))
        if not nid:
            raise RuntimeError(f"创建参考图节点 {rk} 未返回 nodeId：{json.dumps(nd, ensure_ascii=False)}")
        ref_node_map[rk] = nid
        ref_records[rk] = {"file": str(fpath), "resource_id": res_id, "node_id": nid}
        print(f"  [UPLOAD] {rk} -> node:{nid}", flush=True)

    shot_records: list[dict] = []
    for it in items:
        translated = translate_prompt_to_nodes(it["prompt_raw"], it["refs"], ref_node_map)
        title = f"{it['shot']}_{it['subject']}_{it['shot_size']}"
        cli_args = [
            "node", "create", "image", "--project-id", project_id,
            "--mode", "i2i", "--model", "seedream_5.5",
            "--ratio", "9:16", "--resolution", "2K", "--count", "1",
            "--title", title, "--prompt", translated,
        ]
        for rk in it["refs"]:
            cli_args.extend(["--ref", f"node:{ref_node_map[rk]}"])
        cli_args.extend(["--non-interactive", "--format", "json"])
        resp = run_cli(cli_args)
        nid = _extract_nested(resp, ("data", "node", "nodeId"), ("data", "nodeId"))
        if not nid:
            raise RuntimeError(f"创建首帧节点 {it['shot']} 未返回 nodeId：{json.dumps(resp, ensure_ascii=False)}")
        shot_records.append({
            "shot": it["shot"],
            "title": title,
            "node_id": nid,
            "refs": it["refs"],
            "prompt": translated,
            "out_path": f"keyframes/{it['shot']}.png",
        })
        print(f"  [DRAFT] {it['shot']} -> node:{nid} ({len(it['refs'])} refs, 0 credits)", flush=True)

    mf_path = work_root / "dreamina_kf_manifest.json"
    merged_refs = dict(ref_records)
    merged_shots = list(shot_records)
    if shots_filter and mf_path.is_file():
        old_mf = json.loads(mf_path.read_text(encoding="utf-8"))
        if old_mf.get("project_id") == project_id:
            merged_refs = {**old_mf.get("ref_nodes", {}), **ref_records}
            by_sid = {r["shot"]: r for r in old_mf.get("shots", [])}
            for r in shot_records:
                by_sid[r["shot"]] = r
            merged_shots = list(by_sid.values())
    manifest = {
        "schema_version": "v10.4",
        "project_id": project_id,
        "web_url": web_url,
        "model": "seedream_5.5",
        "ratio": "9:16",
        "resolution": "2K",
        "ref_nodes": merged_refs,
        "shots": merged_shots,
    }
    mf_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[OK] 0 积分 Seedream 5.5 草稿画布建稿完成（{len(shot_records)} 镜）：{mf_path}")
    print(f"[URL] {web_url}")


def cmd_pull(args: argparse.Namespace) -> None:
    ep_dir = Path(args.ep_dir).resolve()
    mf_path = ep_dir / "dreamina_kf_manifest.json"
    if not mf_path.is_file():
        raise SystemExit(f"[FAIL] 未找到建稿清单：{mf_path}")
    mf = json.loads(mf_path.read_text(encoding="utf-8"))
    project_id = mf["project_id"]
    shots_filter = None
    if args.shots:
        shots_filter = {s.strip().upper() for s in args.shots.replace(" ", ",").split(",") if s.strip()}

    out_dir = ep_dir / "keyframes"
    out_dir.mkdir(parents=True, exist_ok=True)
    pulled, pending = 0, []
    with tempfile.TemporaryDirectory() as td:
        for rec in mf.get("shots", []):
            sid = rec["shot"]
            if shots_filter is not None and sid not in shots_filter:
                continue
            show = run_cli(["node", "show", rec["node_id"], "--project-id", project_id, "--format", "json"])
            res_id = _pick_node_resource_id(show)
            if not res_id:
                pending.append(sid)
                print(f"  [SKIP] {sid} 尚未有已生成成品（node:{rec['node_id']}）", flush=True)
                continue
            tmp_raw = Path(td) / f"{sid}_raw.img"
            run_cli(["resource", "download", res_id, "--project-id", project_id, "--output", str(tmp_raw), "--format", "json"])
            dst = out_dir / f"{sid}.png"
            with Image.open(tmp_raw) as im:
                im.convert("RGB").save(dst, format="PNG")
            pulled += 1
            print(f"  [PULL] {sid} ({res_id}) -> {dst}", flush=True)
    print(f"\n[DONE] 已拉回 {pulled} 张 Seedream 5.5 2K 首帧；未就绪 {len(pending)} 张：{pending}")


def main() -> None:
    ap = argparse.ArgumentParser(description="红果 AI 短剧 Stage 4 Seedream 5.5 高危首帧即梦画布工具")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_c = sub.add_parser("create", help="创建 0 积分 Seedream 5.5 草稿画布（绝不带 --run）")
    p_c.add_argument("storyboard", type=Path, help="单集 storyboard.json 路径")
    p_c.add_argument("--name", default="", help="新建画布名称")
    p_c.add_argument("--project-id", default="", help="可选：复用已有画布 ID")
    p_c.add_argument("--shots", default="", help="可选：逗号分隔指定镜号（如 S02,S03）")
    p_c.add_argument("--dry-run", action="store_true", help="仅在本地校验并预览建稿计划，不调用即梦 CLI")
    p_c.set_defaults(func=cmd_create)

    p_p = sub.add_parser("pull", help="按 dreamina_kf_manifest.json 拉回已生成首帧到 keyframes/{shot}.png")
    p_p.add_argument("ep_dir", type=Path, help="单集目录（含 dreamina_kf_manifest.json）")
    p_p.add_argument("--shots", default="", help="可选：逗号分隔指定镜号")
    p_p.set_defaults(func=cmd_pull)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
