#!/usr/bin/env python3
"""拉取画布上所有已生成成功的 v6/v7 角色四视图（含多候选图）到本地 assets/characters/candidates/"""
import json
import subprocess
import time
from pathlib import Path

CLI = str(Path.home() / "bin" / "dreamina-canvas.exe")
PID = "cace6fa6-146b-4e8b-9297-deaa010f83a9"
OUT_DIR = Path(__file__).resolve().parent / "assets" / "characters" / "candidates"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def run_retry(args, retries=4):
    last = ""
    for i in range(1, retries + 1):
        p = subprocess.run([CLI, "--non-interactive", "--format", "json"] + args,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode == 0:
            try:
                data = json.loads(p.stdout)
                if data.get("ok"):
                    return data
            except ValueError:
                pass
        last = p.stdout + "\n" + p.stderr
        time.sleep(2)
    raise SystemExit(f"失败: {args}\n{last}")


def safe_name(s):
    for ch in r'\/:*?"<>| ':
        s = s.replace(ch, "_")
    return s


def main():
    ls = run_retry(["node", "ls", "--project-id", PID, "--limit", "50"])
    items = ls["data"]["items"]
    success_nodes = [
        it for it in items
        if it.get("status") == "success" and any(k in it.get("title", "") for k in ("_v6", "_v7"))
    ]
    print(f"找到 {len(success_nodes)} 个已生成的 v6/v7 节点：")
    for it in success_nodes:
        nid = it["nodeId"]
        title = it["title"]
        info = run_retry(["node", "show", "--project-id", PID, "--node-id", nid])
        node = info["data"]["nodes"][0]["node"]
        cur_rid = node.get("currentResourceId")
        resources = [r for r in node.get("resources", []) if r.get("status") == "success" and r.get("resourceId")]
        print(f"  - {title} ({nid}): {len(resources)} 张候选图")
        for idx, r in enumerate(resources, 1):
            rid = r["resourceId"]
            mark = "_CURRENT" if rid == cur_rid else ""
            fname = f"{safe_name(title)}_cand{idx}{mark}.png"
            dest = OUT_DIR / fname
            if not dest.exists():
                run_retry(["resource", "download", rid, "--project-id", PID, "-o", str(dest)])
            print(f"      -> {fname} ({dest.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
