#!/usr/bin/env python3
"""个人短片极简直跑器（Shorts Studio · 跳过 compile_v11 / seg_cards / series_bible）。
用法示例：
  python shared_scripts/run_h3_quick.py --prompt clip1.txt --refs env.png,char.png --auds voice.wav --frames 158 --out clip1.mp4 --dry-run
  python shared_scripts/run_h3_quick.py --prompt clip1.txt --refs env.png,char.png --auds voice.wav --frames 158 --out clip1.mp4 --host <H> --port <P> --pw <PW> --auto-shutdown
"""
import argparse
import hashlib
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_h3_v11 import (
    REMOTE_OUTPUT_DIR,
    RemoteComfy,
    align_h3_frames,
    build_native_av_graph,
    hard_shutdown,
    submit_and_wait,
)


def quick_sanity_check(prompt_text: str, img_paths: list[Path], aud_paths: list[Path]) -> list[str]:
    errs: list[str] = []
    if not (1 <= len(img_paths) <= 9):
        errs.append(f"参考图数量须为 1–9 张，当前 {len(img_paths)} 张")
    if len(aud_paths) > 3:
        errs.append(f"参考音数量须 ≤3 路，当前 {len(aud_paths)} 路")
    for p in (*img_paths, *aud_paths):
        if not p.exists():
            errs.append(f"文件不存在: {p}")
        if "四视图" in p.name or "4view" in p.name.lower():
            errs.append(f"禁止将 4 视图母版喂进视频参考: {p.name}")
    if re.search(r"\{\{L\d+\}\}", prompt_text):
        errs.append("提示词残留未替换的 {{Ln}} 占位符")
    if aud_paths:
        detail = prompt_text.split("detailed_description:", 1)[-1]
        for i in range(1, len(aud_paths) + 1):
            if f"<Audio {i}>" not in detail:
                errs.append(f"挂载了第 {i} 路参考音但正文缺失 <Audio {i}> 绑定")
    elif re.search(r"<Audio\s*\d+>|</?d>", prompt_text):
        errs.append("未挂载参考音但提示词残留 <Audio> 或 <d> 标签")
    return errs


def main() -> None:
    ap = argparse.ArgumentParser(description="Shorts Studio · H3 原生音画单条直跑器（零编译依赖）")
    ap.add_argument("--prompt", type=Path, required=True, help="最终英文 H3 提示词 .txt 路径")
    ap.add_argument("--refs", required=True, help="逗号分隔的参考图路径（1–9 张，对应 <Picture 1..K>）")
    ap.add_argument("--auds", default="", help="可选：逗号分隔的说话人干声 WAV 路径（0–3 路，对应 <Audio 1..A>）")
    ap.add_argument("--frames", type=int, default=158, help="目标帧数（自动对齐 17k+5：124/141/158/175/192）")
    ap.add_argument("--out", type=Path, required=True, help="输出 MP4 路径")
    ap.add_argument("--width", type=int, default=768)
    ap.add_argument("--height", type=int, default=1344)
    ap.add_argument("--steps", type=int, default=8, help="默认 H3 Turbo 8 步（标准非 Turbo 才传 20）")
    ap.add_argument("--scheduler", choices=["simple", "normal", "beta"], default="simple")
    ap.add_argument("--ref-image-size", choices=["match", "max"], default="match")
    ap.add_argument("--seed", type=int, default=301100)
    ap.add_argument("--job-timeout", type=int, default=2400)
    ap.add_argument("--dry-run", action="store_true", help="仅做本地检查与拓扑校验，不连云端")
    ap.add_argument("--host", default="")
    ap.add_argument("--port", type=int, default=22)
    ap.add_argument("--pw", default="")
    ap.add_argument("--auto-shutdown", action="store_true")
    ap.add_argument("--autodl-uuid", default="")
    args = ap.parse_args()

    prompt_text = args.prompt.resolve().read_text(encoding="utf-8").strip()
    img_paths = [Path(x.strip()).resolve() for x in args.refs.split(",") if x.strip()]
    aud_paths = [Path(x.strip()).resolve() for x in args.auds.split(",") if x.strip()] if args.auds else []
    errs = quick_sanity_check(prompt_text, img_paths, aud_paths)
    if errs:
        sys.exit("[FAIL] 本地体检未通过：\n  - " + "\n  - ".join(errs))

    length = align_h3_frames(args.frames)
    ns = hashlib.sha1(str(args.prompt.resolve().parent).encode("utf-8")).hexdigest()[:8]
    img_uploads = [(p, f"qs_{ns}_{p.name}") for p in img_paths]
    aud_uploads = [(p, f"qs_{ns}_{p.name}") for p in aud_paths]
    prefix = f"qs_{args.out.stem}"
    graph = build_native_av_graph(
        [rn for _, rn in img_uploads], [rn for _, rn in aud_uploads],
        prompt_text, args.width, args.height, length, args.seed,
        prefix, args.steps, args.scheduler, args.ref_image_size,
    )
    print(f"[PLAN] {args.out.name} | {length}f ({length/24:.2f}s) | {args.width}x{args.height} | refs({len(img_paths)})={[p.name for p in img_paths]} | auds({len(aud_paths)})={[p.name for p in aud_paths]}")
    if args.dry_run:
        print("[DRY-RUN PASS] 个人短片直跑拓扑校验全绿")
        return

    if not (args.host and args.pw):
        sys.exit("[FAIL] 实跑必须提供 --host 与 --pw")
    args.out.resolve().parent.mkdir(parents=True, exist_ok=True)
    rc = RemoteComfy(args.host, args.port, args.pw)
    try:
        rc.connect()
        base_url = rc.open_tunnel()
        rc.upload_missing([*img_uploads, *aud_uploads])
        t0 = time.time()
        outs = submit_and_wait(base_url, graph, job_timeout=args.job_timeout)
        vinfo = next(
            (f for no in outs.values() for k in ("videos", "images", "gifs") for f in no.get(k, [])
             if str(f.get("filename", "")).lower().endswith((".mp4", ".webm", ".mkv"))),
            None,
        )
        if not vinfo:
            raise RuntimeError("云端未返回视频文件")
        sub = vinfo.get("subfolder", "")
        rpath = f"{REMOTE_OUTPUT_DIR}/{sub}/{vinfo['filename']}" if sub else f"{REMOTE_OUTPUT_DIR}/{vinfo['filename']}"
        rc.sftp.get(rpath, str(args.out.resolve()))
        print(f"[OK] {args.out.name} 下载完成 ({time.time() - t0:.1f}s) -> {args.out.resolve()}")
    finally:
        if args.auto_shutdown:
            print("[SHUTDOWN] 触发 finally 硬关机...")
            hard_shutdown(rc, args.autodl_uuid)
        rc.close()


if __name__ == "__main__":
    main()
