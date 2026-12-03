#!/usr/bin/env python3
"""
本地 Windows 云端 4090 自动增量拉片 + 实时进度看板脚本（零第三方依赖）
功能：
  1. 定时连接云主机，显示 GPU 负载/显存/温度、当前正在渲染的镜号与 20 步采样进度条；
  2. 自动对比云端与本地目录，只增量拉取尚未下载的新成品 MP4 与 manifest（原子落盘防半截文件）；
  3. 同步刷新本地进度文件 outputs/云端抽卡实时进度.txt，方便随时打开查看；
  4. 云主机自动关机/失联后自动提示并安全退出。

用法：
  python scripts/sync_cloud_r2v.py --once                # 立即拉取并查看一次进度
  python scripts/sync_cloud_r2v.py --interval 60         # 每 60 秒自动循环监控并增量拉片
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LOCAL_DIR = ROOT / "outputs" / "planA_videos_r2v_v4"
STATUS_TXT = ROOT / "outputs" / "云端抽卡实时进度.txt"


def make_askpass(password: str) -> Path:
    fd, path = tempfile.mkstemp(prefix="agy_askpass_", suffix=".bat")
    os.close(fd)
    p = Path(path)
    # Windows cmd echo outputs password cleanly; escape % if any
    safe_pw = password.replace("%", "%%")
    p.write_text(f"@echo {safe_pw}\r\n", encoding="ascii")
    return p


def ssh_env(askpass_path: Path) -> dict:
    env = os.environ.copy()
    env["SSH_ASKPASS"] = str(askpass_path)
    env["SSH_ASKPASS_REQUIRE"] = "force"
    env["DISPLAY"] = ":0"
    return env


def run_ssh(host: str, port: int, user: str, remote_cmd: str, env: dict, timeout: int = 25) -> tuple[int, str, str]:
    cmd = [
        "ssh", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=10",
        "-p", str(port), f"{user}@{host}", remote_cmd,
    ]
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def scp_file(host: str, port: int, user: str, remote_path: str, local_dst: Path, env: dict, timeout: int = 180) -> bool:
    tmp_dst = local_dst.with_name(local_dst.name + ".part")
    cmd = [
        "scp", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=10",
        "-P", str(port), f"{user}@{host}:{remote_path}", str(tmp_dst),
    ]
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if p.returncode == 0 and tmp_dst.exists() and tmp_dst.stat().st_size > 0:
        tmp_dst.replace(local_dst)
        return True
    if tmp_dst.exists():
        tmp_dst.unlink(missing_ok=True)
    return False


def sync_once(args, env: dict) -> bool:
    remote_dir = args.remote_dir.rstrip("/")
    remote_cmd = (
        "echo '---GPU---'; "
        "nvidia-smi --query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu --format=csv,noheader 2>/dev/null || echo 'N/A'; "
        "echo '---LIST---'; "
        f"ls -1 --color=never '{remote_dir}' 2>/dev/null || true; "
        "echo '---SIZES---'; "
        f"stat -c '%n|%s' '{remote_dir}'/*.mp4 2>/dev/null || true; "
        "echo '---BATCH---'; "
        f"tail -n 10 '{args.remote_log}' 2>/dev/null || true; "
        "echo '---STEP---'; "
        "tail -n 4 /root/comfy.log 2>/dev/null | tr '\\r' '\\n' | tail -n 3 || true"
    )
    rc, out, err = run_ssh(args.host, args.port, args.user, remote_cmd, env)
    if rc != 0:
        print(f"[{time.strftime('%H:%M:%S')}] 云主机连接失败 (rc={rc}): {err.strip()[:200]}", flush=True)
        return False

    sections = {"GPU": [], "LIST": [], "SIZES": [], "BATCH": [], "STEP": []}
    cur = None
    for line in out.splitlines():
        s = line.strip()
        if s.startswith("---") and s.endswith("---"):
            key = s.strip("-")
            if key in sections:
                cur = key
                continue
        if cur is not None and line.strip():
            sections[cur].append(line.rstrip())

    remote_sizes: dict[str, int] = {}
    for row in sections["SIZES"]:
        if "|" in row:
            rpath, sz = row.rsplit("|", 1)
            if sz.isdigit():
                remote_sizes[Path(rpath).name] = int(sz)

    args.local_dir.mkdir(parents=True, exist_ok=True)
    pulled = []
    for fname, rsize in sorted(remote_sizes.items()):
        lp = args.local_dir / fname
        if lp.exists() and lp.stat().st_size == rsize:
            continue
        print(f"  [拉取中] {fname} ({rsize/1024/1024:.2f} MB)...", end=" ", flush=True)
        ok = scp_file(args.host, args.port, args.user, f"{remote_dir}/{fname}", lp, env)
        print("完成！" if ok else "失败！", flush=True)
        if ok:
            pulled.append(fname)

    # Also sync manifest_r2v.jsonl if present
    if "manifest_r2v.jsonl" in sections["LIST"]:
        scp_file(args.host, args.port, args.user, f"{remote_dir}/manifest_r2v.jsonl", args.local_dir / "manifest_r2v.jsonl", env)

    local_mp4s = sorted(args.local_dir.glob("*.mp4"))
    gpu_line = sections["GPU"][0] if sections["GPU"] else "N/A"
    step_lines = [l.strip() for l in sections["STEP"] if l.strip()]
    batch_lines = [l for l in sections["BATCH"] if l.strip()]

    report = [
        f"================ 云端 4090 抽卡实时进度 ({time.strftime('%Y-%m-%d %H:%M:%S')}) ================",
        f"云端目录 : {args.user}@{args.host}:{args.port} -> {remote_dir}",
        f"本地目录 : {args.local_dir}",
        f"GPU 状态 : {gpu_line}  (利用率 / 已用显存 / 总显存 / 温度°C)",
        f"本地已收 : {len(local_mp4s)} 条 MP4（本次新拉取 {len(pulled)} 条）",
        "",
        "【当前 ComfyUI 采样进度】",
        *(["  " + l for l in step_lines[-2:]] or ["  (空闲或等待队列)"]),
        "",
        "【最近抽卡日志】",
        *(["  " + l for l in batch_lines[-6:]] or ["  (无日志)"]),
        "",
        "【本地已拉回成品列表】",
        *[f"  - {p.name} ({p.stat().st_size/1024/1024:.2f} MB)" for p in local_mp4s],
        "================================================================================",
    ]
    text = "\n".join(report)
    STATUS_TXT.write_text(text + "\n", encoding="utf-8")
    print("\n" + text, flush=True)
    return True


def main():
    ap = argparse.ArgumentParser(description="云端 4090 自动增量拉片 + 实时进度看板")
    ap.add_argument("--host", default="connect.cqa1.seetacloud.com")
    ap.add_argument("--port", type=int, default=20630)
    ap.add_argument("--user", default="root")
    ap.add_argument("--password", default="tKY@b7=C.sjefA1_kPb08q,x/1=kqgMg")
    ap.add_argument("--remote-dir", default="/root/work/outputs/planA_videos_r2v_v4")
    ap.add_argument("--remote-log", default="/root/work/batch_r2v_v4.log")
    ap.add_argument("--local-dir", type=Path, default=DEFAULT_LOCAL_DIR)
    ap.add_argument("--interval", type=int, default=60, help="自动轮询间隔（秒），默认 60 秒")
    ap.add_argument("--once", action="store_true", help="只拉取并打印一次进度即退出")
    ap.add_argument("--max-fail", type=int, default=5, help="连续失联多少次后自动退出（防关机空转）")
    args = ap.parse_args()

    askpass = make_askpass(args.password)
    env = ssh_env(askpass)
    fails = 0
    try:
        while True:
            ok = sync_once(args, env)
            if ok:
                fails = 0
            else:
                fails += 1
                if fails >= args.max_fail:
                    print(f"\n[退出] 连续 {fails} 次无法连接云主机（可能已自动关机），监控安全结束。", flush=True)
                    break
            if args.once:
                break
            print(f"\n下次自动同步将在 {args.interval} 秒后执行（按 Ctrl+C 停止）...", flush=True)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n已手动停止自动拉片监控。")
    finally:
        askpass.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
