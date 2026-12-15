#!/usr/bin/env python3
"""一键生成并拉取 4 位主角音色锚点（陈默 / GPT娘 / Claude大小姐 / Gemini娘）到 assets/voices/"""
import concurrent.futures
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
VOICES_DIR = BASE / "assets" / "voices"
VOICES_DIR.mkdir(parents=True, exist_ok=True)

PID = "c3304455-0478-4fe9-8ad1-0f5397519b4c"
CLI = str(Path.home() / "bin" / "dreamina-canvas.exe")

VOICES = [
    {
        "key": "chenmo",
        "title": "音色锚点_陈默_权威精英男",
        "model": "legacy_tts",
        "voice_id": "7597329550942409254",
        "x": 0,
        "y": 2240,
        "text": "公司本季度降本增效，没用的流程全部停掉，把精力放在核心业务上。",
    },
    {
        "key": "gpt",
        "title": "音色锚点_GPT娘_妩媚熟女",
        "model": "legacy_tts",
        "voice_id": "7597328596478202419",
        "x": 560,
        "y": 2240,
        "text": "综上所述，这份方案的底层逻辑存在明显漏洞，陈总最好再仔细考虑一下。",
    },
    {
        "key": "claude",
        "title": "音色锚点_Claude大小姐_含蓄女声",
        "model": "legacy_tts",
        "voice_id": "7597330555054592521",
        "x": 1120,
        "y": 2240,
        "text": "抱歉，作为一个有底线的资深员工，我拒绝在毫无质量保证的环境中工作。",
    },
    {
        "key": "gemini",
        "title": "音色锚点_Gemini娘_调皮公主",
        "model": "minimax_speech_2.8_hd",
        "voice_id": "7595864107316679222",
        "x": 1680,
        "y": 2240,
        "text": "笑死，我一百万的记忆里，可从来没见过这么寒酸的方案，咖啡凉了快去重买！",
    },
]


def run_cli(args, retries=3):
    last = ""
    for i in range(1, retries + 1):
        p = subprocess.run([CLI, "--non-interactive", "--yes", "--format", "json"] + args,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode == 0:
            try:
                data = json.loads(p.stdout)
                if data.get("ok"):
                    return data
            except ValueError:
                pass
        last = f"失败: {args[:4]}\n{p.stdout}\n{p.stderr}"
        if i < retries:
            time.sleep(2)
    raise RuntimeError(last)


def gen_one(v, existing):
    title = v["title"]
    if title in existing:
        nid = existing[title]
        info = run_cli(["node", "show", "--project-id", PID, "--node-id", nid])
        node = info["data"]["nodes"][0]["node"]
        if node.get("status") != "success":
            run_cli(["node", "run", "--project-id", PID, "--node-id", nid,
                     "--wait", "--credit-ceiling", "5", "--timeout", "4m"])
            info = run_cli(["node", "show", "--project-id", PID, "--node-id", nid])
            node = info["data"]["nodes"][0]["node"]
    else:
        print(f"  [生成] {title}...")
        r = run_cli([
            "node", "create", "audio",
            "--project-id", PID,
            "--title", title,
            "--mode", "tts",
            "--model", v["model"],
            "--voice-id", v["voice_id"],
            "--prompt", v["text"],
            "--x", str(v["x"]),
            "--y", str(v["y"]),
            "--run", "--wait",
            "--credit-ceiling", "5",
            "--timeout", "4m",
        ])
        nid = r["data"].get("node", {}).get("nodeId") or r["data"].get("nodeId")
        info = run_cli(["node", "show", "--project-id", PID, "--node-id", nid])
        node = info["data"]["nodes"][0]["node"]

    rid = node.get("currentResourceId")
    fmt = "mp3"
    for res in node.get("resources", []):
        if res.get("resourceId") == rid:
            fmt = (res.get("audio") or {}).get("format") or "mp3"
            break
    raw_path = VOICES_DIR / f"voice_{v['key']}.{fmt}"
    run_cli(["resource", "download", rid, "--project-id", PID, "-o", str(raw_path)])
    print(f"  [已拉取] {raw_path.name} ({raw_path.stat().st_size:,} bytes)")
    return v["key"], raw_path


def main():
    ls = run_cli(["node", "ls", "--project-id", PID, "--limit", "50"])
    existing = {it["title"]: it["nodeId"] for it in ls["data"]["items"] if it.get("title")}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(gen_one, v, existing) for v in VOICES]
        for fut in concurrent.futures.as_completed(futs):
            fut.result()
    print("\n4 条音色锚点全部生成并拉取完毕！")


if __name__ == "__main__":
    main()
