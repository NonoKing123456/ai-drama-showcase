#!/usr/bin/env python3
"""红果 AI 短剧 v8.2 跨集通用远程 GPU（SeetaCloud/AutoDL）Qwen-Image 2.1 一键生图与回传脚本。"""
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
QWEN_SCRIPT = SHARED_DIR / "cloud_batch_qwen21.py"
QC_SCRIPT = SHARED_DIR / "kf_qc.py"
YUNET_MODEL = SHARED_DIR / "models" / "face_detection_yunet_2023mar.onnx"
REMOTE_INPUT = "/root/ComfyUI/input"


def ssh_connect(host: str, port: int, pw: str) -> paramiko.SSHClient:
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, port=port, username="root", password=pw, timeout=25)
    tr = c.get_transport()
    if tr is not None:
        tr.set_keepalive(30)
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


def find_bible_and_assets(cfg: dict, work_root: Path) -> tuple[Path, list[Path], list[Path]]:
    sb_field = cfg.get("series_bible")
    rel = sb_field if isinstance(sb_field, str) and sb_field else cfg.get("series_bible_file", "series_bible.json")
    p_rel = Path(rel)
    cands = [p_rel] if p_rel.is_absolute() else [work_root / p_rel, work_root.parent / p_rel]
    cands.extend([work_root / "series_bible.json", work_root.parent / "series_bible.json"])
    bible_path = next((c for c in cands if c.exists()), None)
    if bible_path is None:
        raise FileNotFoundError(f"未找到 series_bible.json（检索：{cands[0]}）")
    bible = json.loads(bible_path.read_text(encoding="utf-8"))
    kf_dir = work_root / "keyframes"
    asset_dirs = []
    for d in (work_root / "assets", bible_path.parent / "assets", work_root.parent / "assets"):
        if d.exists() and d.resolve() not in {x.resolve() for x in asset_dirs}:
            asset_dirs.append(d)
    assets_map = bible.get("assets", {})
    wanted = list(assets_map.values())
    seen, asset_files = set(), []
    if wanted:
        search_dirs = asset_dirs + ([kf_dir] if kf_dir.exists() else [])
        for fname in wanted:
            for d in search_dirs:
                p = d / fname
                if p.exists() and p.name not in seen:
                    seen.add(p.name)
                    asset_files.append(p)
                    break
    else:
        for d in asset_dirs:
            for ext in ("*.png", "*.jpg", "*.jpeg", "*.webp"):
                for p in sorted(d.glob(ext)):
                    if p.name not in seen:
                        seen.add(p.name)
                        asset_files.append(p)

    # 自动收集 scenes 中引用的 kf_anchor_shot 与 env_zone.anchor_asset_key 对应本地首帧，确保上传至 /root/ComfyUI/input/
    anchor_keys: list[str] = []
    env_zones = bible.get("env_zones", {})
    for s in cfg.get("scenes", []):
        anc = str(s.get("kf_anchor_shot", "") or "").strip()
        if anc:
            anchor_keys.append(anc)
        ez_anc = str(env_zones.get(s.get("env_zone", ""), {}).get("anchor_asset_key", "") or "").strip()
        if ez_anc:
            anchor_keys.append(ez_anc)

    anchor_seen, anchor_files = set(), []
    anchor_dirs = ([kf_dir] if kf_dir.exists() else []) + asset_dirs
    for ak in anchor_keys:
        if ak in assets_map:
            fname = assets_map[ak]
        elif ak.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            fname = ak
        else:
            fname = f"{ak}.png"
        for d in anchor_dirs:
            p = d / fname
            if p.exists() and p.name not in anchor_seen:
                anchor_seen.add(p.name)
                anchor_files.append(p)
                break
    return bible_path, asset_files, anchor_files


def upload_files(c: paramiko.SSHClient, remote_work: str, cfg_path: Path, bible_path: Path,
                 asset_files: list[Path], skip_assets: bool = False,
                 anchor_files: list[Path] | None = None) -> None:
    run_remote(c, f"mkdir -p {remote_work}/keyframes {REMOTE_INPUT}")
    buf = io.BytesIO()
    packed_inputs: set[str] = set()
    with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=6) as tf:
        tf.add(str(cfg_path), arcname="work/storyboard.json")
        tf.add(str(bible_path), arcname="work/series_bible.json")
        tf.add(str(QWEN_SCRIPT), arcname="work/cloud_batch_qwen21.py")
        if QC_SCRIPT.exists():
            tf.add(str(QC_SCRIPT), arcname="work/kf_qc.py")
        if YUNET_MODEL.exists():
            tf.add(str(YUNET_MODEL), arcname="work/models/face_detection_yunet_2023mar.onnx")
        # 同场锚点首帧始终同步上传至 /root/ComfyUI/input/（防本地更新 Seedream 锚点图后远端陈旧或缺图）
        for p in (anchor_files or []):
            if p.exists() and p.name not in packed_inputs:
                tf.add(str(p), arcname=f"input/{p.name}")
                packed_inputs.add(p.name)
        if not skip_assets:
            _, ex_out = run_remote(c, f"ls -1 {REMOTE_INPUT}")
            existing = set(ex_out.splitlines())
            for p in asset_files:
                if p.name not in existing and p.name not in packed_inputs:
                    tf.add(str(p), arcname=f"input/{p.name}")
                    packed_inputs.add(p.name)
    data = buf.getvalue()
    print(f"[FAST-UP] Streaming compressed bundle ({len(data)/1024:.0f} KB, +{len(packed_inputs)} input refs) -> {remote_work}", flush=True)
    stdin, out, err = c.exec_command(
        f"mkdir -p /tmp/qwen_up && tar -xzf - -C /tmp/qwen_up && cp -rf /tmp/qwen_up/work/* {remote_work}/ && "
        f"(cp -f /tmp/qwen_up/input/* {REMOTE_INPUT}/ 2>/dev/null || true) && rm -rf /tmp/qwen_up"
    )
    stdin.write(data)
    stdin.channel.shutdown_write()
    rc = out.channel.recv_exit_status()
    if rc != 0:
        raise RuntimeError(f"Fast upload failed: {err.read().decode('utf-8', 'ignore')}")


def ensure_comfyui(c: paramiko.SSHClient) -> None:
    rc, _ = run_remote(c, "curl -sf http://127.0.0.1:6006/system_stats >/dev/null")
    if rc == 0:
        print("[ComfyUI] Already running on :6006", flush=True)
        return
    print("[ComfyUI] Starting /root/ComfyUI on :6006 ...", flush=True)
    start_cmd = (
        "PY=$(for p in /root/ComfyUI/.venv/bin/python /root/miniconda3/envs/comfy/bin/python "
        "/root/miniconda3/bin/python $(which python3); do "
        "  [ -x \"$p\" ] && \"$p\" -c 'import torch' 2>/dev/null && echo \"$p\" && break; "
        "done); "
        "echo USING_PY=$PY; "
        "nohup $PY /root/ComfyUI/main.py --listen 127.0.0.1 --port 6006 > /root/comfyui.log 2>&1 &"
    )
    _, out = run_remote(c, start_cmd)
    print(out.strip(), flush=True)
    for i in range(45):
        rc, _ = run_remote(c, "curl -sf http://127.0.0.1:6006/system_stats >/dev/null")
        if rc == 0:
            print(f"[ComfyUI] Ready in {i*2}s!", flush=True)
            return
        time.sleep(2)
    _, log = run_remote(c, "tail -n 40 /root/comfyui.log")
    raise RuntimeError(f"ComfyUI failed to start:\n{log}")


def download_keyframes(c: paramiko.SSHClient, remote_work: str, local_dir: Path,
                       shot_filter: set[str] | None, remote_sub: str = "keyframes",
                       protect_shots: set[str] | None = None) -> list[Path]:
    local_dir.mkdir(parents=True, exist_ok=True)
    prot = protect_shots or set()
    if shot_filter is not None:
        effective = sorted(s for s in shot_filter if s not in prot)
        if not effective:
            return []
        names = " ".join(f"{s}.png" for s in effective)
        tar_cmd = f"cd {remote_work}/{remote_sub} && FILES=$(ls {names} 2>/dev/null) && [ -n \"$FILES\" ] && tar -czf - $FILES || true"
    else:
        tar_cmd = f"[ -d {remote_work}/{remote_sub} ] && tar -czf - -C {remote_work}/{remote_sub} . || true"
    _, out, _ = c.exec_command(tar_cmd)
    raw = out.read()
    saved = []
    if not raw:
        return saved
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
        for m in tf.getmembers():
            if not m.isfile() or "_candidates" in m.name:
                continue
            fname = Path(m.name).name
            if fname == "_escalate_seedream.json":
                (local_dir / fname).write_bytes(tf.extractfile(m).read())
                continue
            if not m.name.endswith(".png"):
                continue
            if "_failed_cv" in Path(m.name).parts:
                fail_dir = local_dir / "_failed_cv"
                fail_dir.mkdir(parents=True, exist_ok=True)
                (fail_dir / fname).write_bytes(tf.extractfile(m).read())
                continue
            stem = Path(fname).stem
            if shot_filter is not None and stem not in shot_filter:
                continue
            dst = local_dir / fname
            if stem in prot:
                if dst.exists():
                    print(f"[PROTECT] 跳过覆盖本地 Seedream 精修图：{dst.name}", flush=True)
                continue
            dst.write_bytes(tf.extractfile(m).read())
            saved.append(dst)
    return saved


def main() -> None:
    ap = argparse.ArgumentParser(description="红果 AI 短剧 v8.3 跨集通用远程 GPU Qwen-Image 2.1 分级多抽执行器")
    ap.add_argument("--config", type=Path, default=None, help="单集 storyboard.json 路径（--shutdown 时可省略）")
    ap.add_argument("--host", required=True, help="远程 GPU 主机名")
    ap.add_argument("--port", type=int, required=True, help="远程 SSH 端口")
    ap.add_argument("--pw", required=True, help="远程 SSH 密码")
    ap.add_argument("--mode", choices=["turbo", "std"], default="turbo")
    ap.add_argument("--t2-mode", choices=["turbo", "std"], default="std")
    ap.add_argument("--res-budget", type=int, default=1280)
    ap.add_argument("--no-tiered", action="store_true")
    ap.add_argument("--t2-candidates", type=int, default=2)
    ap.add_argument("--t3-candidates", type=int, default=3)
    ap.add_argument("--max-retries", type=int, default=2)
    ap.add_argument("--keep-candidates", action="store_true")
    ap.add_argument("--cfg", type=float, default=0.0)
    ap.add_argument("--canary", action="store_true", help="仅跑 storyboard.json 中的 kf_canary_shots")
    ap.add_argument("--shots", default="all", help="all 或逗号分隔镜号如 S13,S49")
    ap.add_argument("--include-seedream", action="store_true", help="包含 kf_engine=seedream55 镜由 Qwen 一并生成（默认自动跳过并保护本地 2K Seedream 精修图）")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--skip-assets", action="store_true")
    ap.add_argument("--clear-remote", action="store_true", help="清空远程输出目录防旧图混淆")
    ap.add_argument("--out-sub", default="", help="本地与远程子目录，如 canary_v11")
    ap.add_argument("--seed-base", type=int, default=20260401)
    ap.add_argument("--shutdown", action="store_true", help="仅执行远程安全关机省算力")
    ap.add_argument("--auto-shutdown", action="store_true", help="批跑结束或异常中断时在 finally 中自动关机止损")
    ap.add_argument("--autodl-uuid", default="", help="AutoDL Pro 实例 UUID（配此项时 finally 强制调用 API 关机释放）")
    ap.add_argument("--keep-instance", action="store_true", help="配合 --autodl-uuid 仅关机不释放实例")
    args = ap.parse_args()

    c = ssh_connect(args.host, args.port, args.pw)
    try:
        if args.shutdown:
            print("[SHUTDOWN] Sending safe poweroff to remote GPU...", flush=True)
            run_remote(c, "sync && (shutdown -h now || poweroff)")
            print("[OK] Shutdown command issued.", flush=True)
            return
        if args.config is None or not args.config.exists():
            raise SystemExit("[ERR] 必须通过 --config 指定有效的 storyboard.json 路径")

        work_root = args.config.resolve().parent
        cfg = json.loads(args.config.read_text(encoding="utf-8"))
        bible_path, asset_files, anchor_files = find_bible_and_assets(cfg, work_root)
        slug = re.sub(r"[^a-zA-Z0-9_]+", "_", f"{cfg.get('episode', 'ep')}_{work_root.name}").strip("_") or "ep_job"
        remote_work = f"/root/qwen_jobs/{slug[:40]}"

        sys.path.insert(0, str(SHARED_DIR))
        import kf_qc
        seedream_shots = {
            s["shot"] for s in cfg.get("scenes", [])
            if kf_qc.classify_kf_engine(s)[0] == "seedream55"
        }

        upload_files(
            c, remote_work, args.config.resolve(), bible_path, asset_files,
            skip_assets=args.skip_assets, anchor_files=anchor_files,
        )
        ensure_comfyui(c)
        remote_sub = f"keyframes/{args.out_sub}" if args.out_sub else "keyframes"
        if args.clear_remote:
            run_remote(c, f"rm -rf {remote_work}/{remote_sub} && mkdir -p {remote_work}/{remote_sub}")

        flags = [
            f"--config {remote_work}/storyboard.json",
            f"--mode {args.mode}",
            f"--t2-mode {args.t2_mode}",
            f"--res-budget {args.res_budget}",
            f"--t2-candidates {args.t2_candidates}",
            f"--t3-candidates {args.t3_candidates}",
            f"--max-retries {args.max_retries}",
            f"--out-dir {remote_work}/{remote_sub}",
            f"--seed-base {args.seed_base}",
        ]
        if not args.include_seedream:
            flags.append("--skip-seedream")
        if args.no_tiered:
            flags.append("--no-tiered")
        if args.keep_candidates:
            flags.append("--keep-candidates")
        if args.cfg > 0:
            flags.append(f"--cfg {args.cfg}")
        if args.skip_existing:
            flags.append("--skip-existing")
        filt = None
        if args.canary:
            flags.append("--canary")
            can = cfg.get("kf_canary_shots", [])
            filt = set(can) if can else {s["shot"] for s in cfg.get("scenes", [])[:6]}
        elif args.shots.lower() != "all":
            slist = [s.strip().upper() for s in args.shots.replace(" ", ",").split(",") if s.strip()]
            flags.append("--shots " + " ".join(slist))
            filt = set(slist)

        cmd = (
            f"PY=$(command -v /root/miniconda3/bin/python || command -v python3); "
            f"$PY -u {remote_work}/cloud_batch_qwen21.py {' '.join(flags)}"
        )
        rc, _ = run_remote(c, cmd, stream=True)
        local_dir = work_root / "keyframes" / args.out_sub if args.out_sub else work_root / "keyframes"
        protect_shots = set() if args.include_seedream else seedream_shots
        try:
            saved = download_keyframes(
                c, remote_work, local_dir, filt,
                remote_sub=remote_sub, protect_shots=protect_shots,
            )
            print(f"[DONE] Downloaded {len(saved)} PNGs -> {local_dir}", flush=True)
        except Exception as dl_err:
            print(f"[WARN] 回传已生成 PNG 时出现异常: {dl_err}", flush=True)
            if rc == 0:
                raise
        if rc != 0:
            sys.exit(rc)
    finally:
        if (args.auto_shutdown or args.autodl_uuid) and not args.shutdown:
            if args.autodl_uuid:
                try:
                    sys.path.insert(0, str(Path(__file__).resolve().parent))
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
