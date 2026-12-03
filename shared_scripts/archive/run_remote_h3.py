#!/usr/bin/env python3
"""红果 AI 短剧 v8.3 跨集通用远程 RTX 4090 MiniMax H3 Ref2VA 一键部署、抽卡与回传脚本。"""
import argparse
import io
import json
import re
import sys
import tarfile
import time
from pathlib import Path
import paramiko

SHARED_DIR = Path(__file__).resolve().parent


def ssh_connect(host: str, port: int, pw: str) -> paramiko.SSHClient:
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, port=port, username="root", password=pw, timeout=25)
    return c


def run_remote(c: paramiko.SSHClient, cmd: str, stream: bool = False) -> tuple[int, str]:
    _, out, err = c.exec_command(cmd, get_pty=stream)
    chunks = []
    if stream:
        for line in iter(out.readline, ""):
            sys.stdout.write(line)
            sys.stdout.flush()
            chunks.append(line)
    else:
        chunks.append(out.read().decode("utf-8", "ignore"))
    e = err.read().decode("utf-8", "ignore")
    rc = out.channel.recv_exit_status()
    if e.strip() and not stream:
        chunks.append(f"\n[STDERR] {e}")
    return rc, "".join(chunks)


def ensure_ffmpeg(c: paramiko.SSHClient) -> None:
    """确保云端 4090 容器已具备 ffmpeg + ffprobe（Gate 4.5 实时质检与裸 PCM 验音依赖）。"""
    rc, _ = run_remote(c, "command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1")
    if rc == 0:
        return
    print("[FFmpeg] 云端缺失 ffmpeg/ffprobe，正在自动补齐...", flush=True)
    install_cmd = (
        "if ! command -v ffmpeg >/dev/null 2>&1; then "
        "  PY=$(for p in /root/miniconda3/bin/python /root/ComfyUI/.venv/bin/python /opt/conda/bin/python $(which python3); do "
        "    [ -x \"$p\" ] && echo \"$p\" && break; done); "
        "  IMG_FF=$($PY -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())' 2>/dev/null || true); "
        "  [ -x \"$IMG_FF\" ] && ln -sf \"$IMG_FF\" /usr/local/bin/ffmpeg || true; "
        "fi; "
        "if ! command -v ffprobe >/dev/null 2>&1 || ! command -v ffmpeg >/dev/null 2>&1; then "
        "  DEBIAN_FRONTEND=noninteractive apt-get update -qq && apt-get install -y -qq ffmpeg >/dev/null 2>&1 || true; "
        "fi; "
        "command -v ffmpeg && command -v ffprobe"
    )
    rc2, out2 = run_remote(c, install_cmd)
    if rc2 == 0:
        print(f"[FFmpeg] Ready: {' | '.join(out2.strip().splitlines())}", flush=True)
    else:
        print(f"[WARN] 自动安装 ffmpeg/ffprobe 未完全成功，Gate 4.5 可能跳过 ({out2.strip()[:120]})", flush=True)


def ensure_comfyui(c: paramiko.SSHClient, port: int = 6006) -> None:
    rc, _ = run_remote(c, f"curl -sf http://127.0.0.1:{port}/system_stats >/dev/null 2>&1")
    if rc == 0:
        print(f"[ComfyUI] Already running on :{port}", flush=True)
        return
    print(f"[ComfyUI] Starting /root/ComfyUI on :{port} ...", flush=True)
    start_cmd = (
        "PY=$(for p in /root/miniconda3/bin/python /root/ComfyUI/.venv/bin/python /opt/conda/bin/python "
        "$(which python3) $(which python); do "
        "  [ -x \"$p\" ] && \"$p\" -c 'import torch' 2>/dev/null && echo \"$p\" && break; "
        "done); "
        "SAGE=$($PY -c \"from sageattention import sageattn_qk_int8_pv_fp8_cuda; print('--use-sage-attention')\" 2>/dev/null || true); "
        f"cd /root/ComfyUI && setsid nohup $PY main.py --lowvram $SAGE --listen 127.0.0.1 --port {port} --disable-metadata </dev/null > /root/comfy.log 2>&1 &"
    )
    c.exec_command(start_cmd)
    for i in range(60):
        rc, _ = run_remote(c, f"curl -sf http://127.0.0.1:{port}/system_stats >/dev/null 2>&1")
        if rc == 0:
            print(f"[ComfyUI] Ready on :{port} in {i*2}s!", flush=True)
            return
        time.sleep(2)
    _, log = run_remote(c, "tail -n 40 /root/comfy.log")
    raise RuntimeError(f"ComfyUI failed to start:\n{log}")


def upload_bundle(c: paramiko.SSHClient, remote_work: str, cfg_path: Path, work_root: Path,
                  target_scenes: list[dict], force_upload: bool = False) -> None:
    run_remote(c, f"mkdir -p {remote_work}/keyframes {remote_work}/ref_audio_bank {remote_work}/videos")
    if force_upload:
        have_kf, have_aud = set(), set()
    else:
        _, ex_kf = run_remote(c, f"ls -1 {remote_work}/keyframes 2>/dev/null || true")
        have_kf = set(ex_kf.splitlines())
        _, ex_aud = run_remote(c, f"ls -1 {remote_work}/ref_audio_bank 2>/dev/null || true")
        have_aud = set(ex_aud.splitlines())

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=5) as tf:
        tf.add(str(cfg_path), arcname="storyboard.json")
        for script_name in ("cloud_batch_minimax_h3_r2v.py", "gate_check.py", "kf_qc.py", "video_qc_strip.py"):
            sp = SHARED_DIR / script_name
            if sp.exists():
                tf.add(str(sp), arcname=script_name)
        seen_kf, seen_aud = set(), set()
        for s in target_scenes:
            img_rels = list(s.get("ref_images", []))
            if s.get("last_frame_image"):
                img_rels.append(s["last_frame_image"])
            for r in img_rels:
                p = work_root / r
                if p.exists() and p.name not in have_kf and p.name not in seen_kf:
                    seen_kf.add(p.name)
                    tf.add(str(p), arcname=f"keyframes/{p.name}")
            for r in s.get("ref_audios", []):
                p = work_root / r
                if p.exists() and p.name not in have_aud and p.name not in seen_aud:
                    seen_aud.add(p.name)
                    tf.add(str(p), arcname=f"ref_audio_bank/{p.name}")
    data = buf.getvalue()
    print(f"[FAST-UP] Streaming H3 bundle ({len(data)/1024:.0f} KB, +{len(seen_kf)} PNG, +{len(seen_aud)} WAV) -> {remote_work}", flush=True)
    stdin, out, err = c.exec_command(f"tar -xzf - -C {remote_work}")
    stdin.write(data)
    stdin.channel.shutdown_write()
    rc = out.channel.recv_exit_status()
    if rc != 0:
        raise RuntimeError(f"Upload failed: {err.read().decode('utf-8', 'ignore')}")


def download_videos(c: paramiko.SSHClient, remote_dir: str, local_dir: Path, shot_prefixes: list[str] | None) -> list[Path]:
    local_dir.mkdir(parents=True, exist_ok=True)
    if shot_prefixes:
        globs = " ".join(f"{s}_*.mp4" for s in shot_prefixes)
        tar_cmd = f"cd {remote_dir} && tar -czf - $(ls {globs} manifest_r2v.jsonl 2>/dev/null)"
    else:
        tar_cmd = f"tar -czf - -C {remote_dir} ."
    _, out, _ = c.exec_command(tar_cmd)
    raw = out.read()
    saved = []
    if not raw:
        return saved
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
        for m in tf.getmembers():
            if not m.isfile():
                continue
            dst = local_dir / Path(m.name).name
            dst.write_bytes(tf.extractfile(m).read())
            saved.append(dst)
    return saved


def main() -> None:
    ap = argparse.ArgumentParser(description="红果 AI 短剧 v9.0 跨集通用远程 RTX 4090 MiniMax H3 双轨执行器（FL2VA+Ref2VA+Gate4.5）")
    ap.add_argument("--config", type=Path, default=None, help="单集 storyboard.json 路径（--shutdown 时可省略）")
    ap.add_argument("--host", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--pw", required=True)
    ap.add_argument("--comfy-port", type=int, default=6006)
    ap.add_argument("--engine", choices=["auto", "fl2va", "ref2va"], default="auto", help="双轨模式：auto(默认) / fl2va / ref2va")
    ap.add_argument("--rounds", type=int, default=0, help="强制统一轮数（0=按双轨默认：FL2VA 1轮 / Ref2VA 2轮）")
    ap.add_argument("--fl2v-rounds", type=int, default=1)
    ap.add_argument("--r2v-rounds", type=int, default=2)
    ap.add_argument("--qc-retries", type=int, default=1, help="Gate 4.5 云端自动重抽次数（默认 1）")
    ap.add_argument("--no-qc", action="store_true", help="关闭 Gate 4.5 实时质检")
    ap.add_argument("--no-lock-f0", action="store_true", help="关闭 Ref2VA MiniMaxH3AddGuide 第0帧像素锁")
    ap.add_argument("--verify-ref-audio", action="store_true", help="跑 1 镜同 seed 有/无 ref_audio 对比排雷 Issue #15667")
    ap.add_argument("--canary", action="store_true", help="Gate 4 金丝雀试片模式（仅跑 canary=true 镜）")
    ap.add_argument("--shots", default="all", help="all 或逗号分隔镜号如 S01,S02")
    ap.add_argument("--out-sub", default="", help="videos 子目录，如 canary")
    ap.add_argument("--resume", action="store_true", help="断点续跑跳过已有 mp4")
    ap.add_argument("--max-minutes", type=float, default=240.0)
    ap.add_argument("--base-seed", type=int, default=202601)
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--fl2v-shift", type=float, default=10.0, help="FL2VA 轨 MiniMaxH3SigmaShift shift_video（默认 10.0）")
    ap.add_argument("--scheduler", default="beta", help="采样调度器（官方推荐动态默认 beta）")
    ap.add_argument("--download-only", action="store_true", help="仅从远程拉取已生成的 mp4")
    ap.add_argument("--force-upload", action="store_true", help="强制覆盖远程已存在的首帧 PNG 与音频（重画首帧后必加）")
    ap.add_argument("--shutdown", action="store_true", help="执行远程安全关机省算力")
    ap.add_argument("--auto-shutdown", action="store_true", help="批跑结束或异常中断时在 finally 中自动关机止损")
    ap.add_argument("--autodl-uuid", default="", help="AutoDL Pro 实例 UUID（配此项时 finally 强制调用 API 关机释放）")
    ap.add_argument("--keep-instance", action="store_true", help="配合 --autodl-uuid 仅关机不释放实例")
    args = ap.parse_args()

    c = ssh_connect(args.host, args.port, args.pw)
    try:
        if args.shutdown:
            print("[SHUTDOWN] Sending safe poweroff to remote 4090...", flush=True)
            run_remote(c, "sync && (shutdown -h now || poweroff)")
            print("[OK] Shutdown command issued.", flush=True)
            return
        if args.config is None or not args.config.exists():
            raise SystemExit("[ERR] 必须通过 --config 指定有效的 storyboard.json")

        work_root = args.config.resolve().parent
        cfg = json.loads(args.config.read_text(encoding="utf-8"))
        slug = re.sub(r"[^a-zA-Z0-9_]+", "_", f"{cfg.get('episode', 'ep')}_{work_root.name}").strip("_") or "ep_h3"
        remote_work = f"/root/h3_jobs/{slug[:40]}"
        remote_out = f"{remote_work}/videos/{args.out_sub}" if args.out_sub else f"{remote_work}/videos"
        local_out = (work_root / "videos" / args.out_sub) if args.out_sub else (work_root / "videos")

        scenes = cfg.get("scenes", [])
        shot_prefixes = None
        if args.canary:
            target = [s for s in scenes if s.get("canary")] or scenes[:3]
            shot_prefixes = [s["shot"] for s in target]
        elif args.shots.lower() != "all":
            slist = [x.strip().upper() for x in args.shots.replace(" ", ",").split(",") if x.strip()]
            target = [s for s in scenes if s["shot"] in set(slist)]
            shot_prefixes = slist
        else:
            target = scenes

        rc = 0
        if not args.download_only:
            # 上云前本地强制执行 Gate 3 全集硬门禁
            sys.path.insert(0, str(SHARED_DIR))
            import gate_check
            if not gate_check.run_gates(args.config.resolve(), work_root, ["3"]):
                raise SystemExit("[BLOCKED] Gate 3 未通过，拒绝上云烧 4090 算力！")
            upload_bundle(c, remote_work, args.config.resolve(), work_root, target, force_upload=args.force_upload)
            ensure_ffmpeg(c)
            ensure_comfyui(c, port=args.comfy_port)
            # 写入简洁可靠的远程重启脚本，供 watchdog 在长批跑内存回收时自动拉起 ComfyUI（含 SageAttention 自动探测注入）
            run_remote(c, (
                f"cat <<'EOF' > /root/restart_comfy_{args.comfy_port}.sh\n"
                "#!/bin/bash\n"
                f"pkill -f 'main.py.*--port {args.comfy_port}' 2>/dev/null || true\n"
                "sleep 1\n"
                "PY=$(for p in /root/miniconda3/bin/python /root/ComfyUI/.venv/bin/python /opt/conda/bin/python $(which python3) $(which python); do "
                "[ -x \"$p\" ] && \"$p\" -c 'import torch' 2>/dev/null && echo \"$p\" && break; done)\n"
                "SAGE=$($PY -c \"from sageattention import sageattn_qk_int8_pv_fp8_cuda; print('--use-sage-attention')\" 2>/dev/null || true)\n"
                f"cd /root/ComfyUI && setsid nohup $PY main.py --lowvram $SAGE --listen 127.0.0.1 --port {args.comfy_port} --disable-metadata </dev/null > /root/comfy.log 2>&1 &\n"
                "EOF\n"
                f"chmod +x /root/restart_comfy_{args.comfy_port}.sh"
            ))
            flags = [
                f"--server http://127.0.0.1:{args.comfy_port}",
                f"--config {remote_work}/storyboard.json",
                f"--work-root {remote_work}",
                f"--out-dir {remote_out}",
                f"--engine {args.engine}",
                f"--rounds {args.rounds}",
                f"--fl2v-rounds {args.fl2v_rounds}",
                f"--r2v-rounds {args.r2v_rounds}",
                f"--qc-retries {args.qc_retries}",
                f"--steps {args.steps}",
                f"--fl2v-shift {args.fl2v_shift}",
                f"--scheduler {args.scheduler}",
                f"--base-seed {args.base_seed}",
                f"--max-minutes {args.max_minutes}",
                f"--restart-cmd 'bash /root/restart_comfy_{args.comfy_port}.sh'",
                "--skip-gate",
            ]
            if args.no_qc:
                flags.append("--no-qc")
            if args.no_lock_f0:
                flags.append("--no-lock-f0")
            if args.verify_ref_audio:
                flags.append("--verify-ref-audio")
            if args.canary:
                flags.append("--canary")
            elif shot_prefixes:
                flags.append("--shots " + " ".join(shot_prefixes))
            if args.resume:
                flags.append("--resume")
            cmd = (
                "PY=$(for p in /root/miniconda3/bin/python /root/ComfyUI/.venv/bin/python /opt/conda/bin/python $(which python3); do "
                "  [ -x \"$p\" ] && echo \"$p\" && break; done); "
                f"$PY -u {remote_work}/cloud_batch_minimax_h3_r2v.py {' '.join(flags)}"
            )
            rc, _ = run_remote(c, cmd, stream=True)

        try:
            saved = download_videos(c, remote_out, local_out, shot_prefixes)
            print(f"[DONE] Downloaded {len(saved)} files -> {local_out}", flush=True)
        except Exception as dl_err:
            print(f"[WARN] 回传已生成视频时出现异常: {dl_err}", flush=True)
            if rc == 0:
                raise
        if rc != 0:
            sys.exit(rc)
    finally:
        if (args.auto_shutdown or args.autodl_uuid) and not args.shutdown:
            if args.autodl_uuid:
                try:
                    sys.path.insert(0, str(SHARED_DIR))
                    import autodl_pro
                    autodl_pro.power_off_and_release(args.autodl_uuid, release=not args.keep_instance)
                except Exception as e:
                    print(f"[WARN] AutoDL Pro 释放异常，改走 SSH 关机兜底: {e}", flush=True)
                    try:
                        run_remote(c, "sync && (shutdown -h now || poweroff)")
                    except Exception:
                        pass
            else:
                try:
                    print("[AUTO-SHUTDOWN] 批跑结束，正在发送远程安全关机指令...", flush=True)
                    run_remote(c, "sync && (shutdown -h now || poweroff)")
                except Exception as e:
                    print(f"[WARN] 自动关机指令回执异常（可能已立即断连关机）: {e}", flush=True)
        c.close()


if __name__ == "__main__":
    main()
