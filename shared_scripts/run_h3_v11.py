#!/usr/bin/env python3
"""Stage 4 · v11.2 MiniMax H3 原生音画同出多镜短包云端批跑脚本（人声+环境拟音 / 0 BGM / 0 首帧 / 支持 9 图+3 音色）。
核心特性：
  - 画布默认官方 768×1344，原生 VAEDecodeAudio 音画同出（有台词挂载 LoadAudio，无人声不挂）；
  - 开放 1–9 张 ref_images（多朝向空镜 ENV + 全身/半身角色图 + 核心道具 PROP）+ 0–3 路参考音色；
  - 远端输入资产按资产目录短哈希自动加前缀隔离，防跨项目同名覆盖；
  - 支持 --round r1/r2 分目录防覆盖、--job-timeout 超时自动 /interrupt 止损、单段 try/except 容错与 finally 硬关机。
"""
import argparse
import hashlib
import json
import socketserver
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from pathlib import Path

COMFY_PORTS = (6006, 6008, 8188)
REMOTE_INPUT_DIR = "/root/ComfyUI/input"
REMOTE_OUTPUT_DIR = "/root/ComfyUI/output"

MODELS = {
    "unet_ref2va": "minimax_h3_ref2va_pruned_fp8_scaled.safetensors",
    "clip": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
    "video_vae": "minimax_h3_video_vae_fp16.safetensors",
    "audio_vae": "minimax_h3_audio_vae_fp32.safetensors",
}


def align_h3_frames(n: int) -> int:
    n = max(124, int(n))
    while n % 17 != 5:
        n += 1
    return n


def load_jobs(build_dir: Path, seg_filter: set[str] | None = None) -> tuple[list[dict], Path]:
    seg_meta = json.loads((build_dir / "segments.json").read_text(encoding="utf-8"))
    assets_dir = Path(seg_meta["assets_dir"])
    ns = hashlib.sha1(str(assets_dir.resolve()).encode("utf-8")).hexdigest()[:8]
    jobs: list[dict] = []
    for idx, seg in enumerate(seg_meta.get("segments", []), 1):
        sid = seg["seg_id"].upper()
        fid = seg["full_seg_id"].upper()
        if seg_filter and sid not in seg_filter and fid not in seg_filter:
            continue
        card_p = build_dir / "seg_cards" / f"{fid}.json"
        pr_p = build_dir / "h3_assembled" / f"{fid}_prompt.txt"
        card = json.loads(card_p.read_text(encoding="utf-8"))
        prompt_text = pr_p.read_text(encoding="utf-8").strip()
        pics = card.get("assets", {}).get("pictures", [])
        img_paths = [assets_dir / p["file"] for p in pics]
        auds = card.get("ref_audios", []) if card.get("has_ref_audio") else []
        aud_paths = [assets_dir / a["file"] for a in auds]
        missing = [str(p) for p in (*img_paths, *aud_paths) if not p.exists()]
        if missing:
            raise FileNotFoundError(f"{fid} 缺少参考资产: {missing}")
        img_uploads = [(p, f"v11_{ns}_{p.name}") for p in img_paths]
        aud_uploads = [(p, f"v11_{ns}_{p.name}") for p in aud_paths]
        jobs.append({
            "order": idx, "short_id": sid, "full_id": fid,
            "length_frames": align_h3_frames(card["length_frames"]),
            "prompt_text": prompt_text,
            "img_paths": img_paths,
            "img_uploads": img_uploads,
            "img_names": [rn for _, rn in img_uploads],
            "aud_paths": aud_paths,
            "aud_uploads": aud_uploads,
            "aud_names": [rn for _, rn in aud_uploads],
            "card": card,
        })
    return jobs, assets_dir


def build_native_av_graph(
    img_names: list[str], aud_names: list[str], prompt_text: str, width: int, height: int, length: int,
    seed: int, prefix: str, steps: int = 20, scheduler: str = "simple",
    ref_image_size: str = "match",
) -> dict:
    """H3 原生音画同出 Ref2VA 节点图（支持环境音+人声，零 BGM / 零 AddGuide / 零 Turbo LoRA，支持 1–9 参考图 + 0–3 参考音）。"""
    assert 1 <= len(img_names) <= 9, f"ref_images 数量越界: {len(img_names)}"
    assert len(aud_names) <= 3, f"ref_audios 数量越界: {len(aud_names)}"
    g: dict = {
        "2": {"class_type": "UNETLoader", "inputs": {"unet_name": MODELS["unet_ref2va"], "weight_dtype": "default"}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": MODELS["clip"], "type": "minimax", "device": "default"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": MODELS["video_vae"]}},
        "5": {"class_type": "VAELoader", "inputs": {"vae_name": MODELS["audio_vae"]}},
        "61": {"class_type": "MiniMaxH3SigmaShift", "inputs": {"model": ["2", 0], "shift_video": 12.0, "shift_audio": 3.0}},
    }
    r2v_inputs: dict = {
        "clip": ["3", 0], "vae": ["4", 0], "audio_vae": ["5", 0],
        "prompt": prompt_text, "width": int(width), "height": int(height),
        "length": align_h3_frames(length), "ref_image_size": ref_image_size,
    }
    for idx, name in enumerate(img_names[:9]):
        nid = str(20 + idx)
        g[nid] = {"class_type": "LoadImage", "inputs": {"image": name}}
        r2v_inputs[f"ref_images.ref_image_{idx}"] = [nid, 0]
    for idx, name in enumerate(aud_names[:3]):
        nid = str(40 + idx)
        g[nid] = {"class_type": "LoadAudio", "inputs": {"audio": name}}
        r2v_inputs[f"ref_audios.ref_audio_{idx}"] = [nid, 0]

    g.update({
        "7": {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": r2v_inputs},
        "8": {"class_type": "RandomNoise", "inputs": {"noise_seed": int(seed)}},
        "9": {"class_type": "BasicGuider", "inputs": {"model": ["61", 0], "conditioning": ["7", 0]}},
        "10": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "11": {"class_type": "BasicScheduler", "inputs": {"model": ["61", 0], "scheduler": scheduler, "steps": int(steps), "denoise": 1.0}},
        "12": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["8", 0], "guider": ["9", 0], "sampler": ["10", 0], "sigmas": ["11", 0], "latent_image": ["7", 1]}},
        "13": {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["4", 0]}},
        "14": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["12", 0], "vae": ["5", 0]}},
        "15": {"class_type": "CreateVideo", "inputs": {"images": ["13", 0], "audio": ["14", 0], "fps": 24}},
        "16": {"class_type": "SaveVideo", "inputs": {"video": ["15", 0], "filename_prefix": prefix, "format": "mp4", "codec": "h264"}},
    })
    return g


def validate_graph(job: dict, graph: dict) -> None:
    classes = set(n["class_type"] for n in graph.values())
    for banned in ("MiniMaxH3AddGuide", "LoraLoaderModelOnly", "MiniMaxH3ImageToVideo"):
        assert banned not in classes, f"{job['full_id']}: 禁止出现节点 {banned}"
    if not job["aud_names"]:
        assert "LoadAudio" not in classes, f"{job['full_id']}: 无人声段不得连 LoadAudio"
    assert "VAEDecodeAudio" in classes, f"{job['full_id']}: 必须解码 H3 原生环境音与人声"
    assert 1 <= len(job["img_names"]) <= 9
    for fn in job["img_names"]:
        assert "四视图" not in fn and "4view" not in fn.lower(), f"{job['full_id']}: 禁止传 4 视图 {fn}"


class _ForwardServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


def _pump(src, dst, close_src: bool) -> None:
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except Exception:
        pass
    finally:
        try:
            dst.shutdown(1)
        except Exception:
            pass
        if close_src:
            try:
                src.close()
            except Exception:
                pass


class RemoteComfy:
    def __init__(self, host: str, port: int, password: str, user: str = "root"):
        self.host, self.port, self.password, self.user = host, port, password, user
        self.ssh = self.sftp = self.tunnel = None
        self.local_port = self.remote_port = 0

    def connect(self) -> None:
        import paramiko
        self.ssh = paramiko.SSHClient()
        self.ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        self.ssh.connect(self.host, port=self.port, username=self.user, password=self.password, timeout=25)
        self.ssh.get_transport().set_keepalive(30)
        self.sftp = self.ssh.open_sftp()

    def exec(self, cmd: str, timeout: int = 120) -> tuple[int, str]:
        _, out, err = self.ssh.exec_command(cmd, timeout=timeout)
        rc = out.channel.recv_exit_status()
        return rc, (out.read().decode("utf-8", "replace") + err.read().decode("utf-8", "replace")).strip()

    def open_tunnel(self) -> str:
        for p in COMFY_PORTS:
            rc, _ = self.exec(f"curl -sf http://127.0.0.1:{p}/system_stats >/dev/null", timeout=10)
            if rc == 0:
                self.remote_port = p
                break
        if not self.remote_port:
            raise RuntimeError("云端未检测到运行中的 ComfyUI (6006/6008/8188)")
        tr = self.ssh.get_transport()
        rp = self.remote_port

        class Handler(socketserver.BaseRequestHandler):
            def handle(hself):
                ch = tr.open_channel("direct-tcpip", ("127.0.0.1", rp), hself.request.getpeername())
                t1 = threading.Thread(target=_pump, args=(hself.request, ch, False), daemon=True)
                t2 = threading.Thread(target=_pump, args=(ch, hself.request, True), daemon=True)
                t1.start(); t2.start(); t1.join(); t2.join()

        self.tunnel = _ForwardServer(("127.0.0.1", 0), Handler)
        self.local_port = self.tunnel.server_address[1]
        threading.Thread(target=self.tunnel.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.local_port}"

    def upload_missing(self, pairs: list[tuple[Path, str]]) -> None:
        seen = set()
        for p, rname in pairs:
            if rname in seen:
                continue
            seen.add(rname)
            rpath = f"{REMOTE_INPUT_DIR}/{rname}"
            try:
                if self.sftp.stat(rpath).st_size == p.stat().st_size:
                    continue
            except Exception:
                pass
            self.sftp.put(str(p), rpath)

    def close(self) -> None:
        for obj, fn in ((self.tunnel, "shutdown"), (self.sftp, "close"), (self.ssh, "close")):
            try:
                if obj:
                    getattr(obj, fn)()
            except Exception:
                pass


def _abort_comfy_queue(base_url: str) -> None:
    for path, payload in (("/interrupt", b""), ("/queue", json.dumps({"clear": True}).encode("utf-8"))):
        try:
            headers = {"Content-Type": "application/json"} if payload else {}
            req = urllib.request.Request(f"{base_url}{path}", data=payload, headers=headers, method="POST")
            urllib.request.urlopen(req, timeout=15).read()
        except Exception:
            pass


def submit_and_wait(base_url: str, graph: dict, poll_sec: int = 8, job_timeout: int = 2400) -> dict:
    cid = str(uuid.uuid4())
    body = json.dumps({"prompt": graph, "client_id": cid}).encode("utf-8")
    req = urllib.request.Request(f"{base_url}/prompt", data=body, headers={"Content-Type": "application/json"})
    pid = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())["prompt_id"]
    t_start = time.time()
    poll_errs = 0
    while True:
        elapsed = time.time() - t_start
        if elapsed > job_timeout:
            _abort_comfy_queue(base_url)
            raise TimeoutError(f"ComfyUI 任务超时 ({int(elapsed)}s > {job_timeout}s)，已发 /interrupt 清空队列: {pid}")
        time.sleep(poll_sec)
        try:
            hist = json.loads(urllib.request.urlopen(f"{base_url}/history/{pid}", timeout=30).read().decode())
            poll_errs = 0
        except Exception as exc:
            poll_errs += 1
            if poll_errs >= 4:
                raise RuntimeError(f"ComfyUI 轮询连续失败 4 次: {exc}") from exc
            continue
        if pid in hist:
            entry = hist[pid]
            st = entry.get("status", {}).get("status_str", "")
            if st == "error":
                raise RuntimeError(f"ComfyUI 任务报错: {entry.get('status')}")
            if entry.get("outputs"):
                return entry["outputs"]


def hard_shutdown(rc: RemoteComfy | None, autodl_uuid: str) -> None:
    if autodl_uuid:
        autodl_py = Path(__file__).resolve().parent / "autodl_pro.py"
        if autodl_py.exists():
            res = subprocess.run([sys.executable, str(autodl_py), "poweroff", "--uuid", autodl_uuid], check=False)
            print(f"[SHUTDOWN] autodl_pro poweroff rc={res.returncode}")
            return
    if rc and rc.ssh:
        try:
            code, out = rc.exec("sync && (shutdown -h now || poweroff)", timeout=15)
            print(f"[SHUTDOWN] SSH 容器内关机命令返回 rc={code} {out}")
        except Exception as exc:
            print(f"[SHUTDOWN] SSH 连接已随关机断开: {exc}")


def main() -> None:
    ap = argparse.ArgumentParser(description="v11.2 MiniMax H3 原生音画同出多镜短包云端批跑器")
    ap.add_argument("--build-dir", type=Path, required=True)
    ap.add_argument("--segments", default="", help="金丝雀/定向段，如 G01,G02（留空跑全集）")
    ap.add_argument("--round", choices=["", "r1", "r2", "r3"], default="", help="轮次子目录（如 r1/r2，防止 R2 重抽覆盖 R1）")
    ap.add_argument("--width", type=int, default=768)
    ap.add_argument("--height", type=int, default=1344)
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--scheduler", choices=["simple", "normal", "beta"], default="simple")
    ap.add_argument("--ref-image-size", choices=["match", "max"], default="match")
    ap.add_argument("--seed-base", type=int, default=301000)
    ap.add_argument("--job-timeout", type=int, default=2400, help="单段超时秒数（默认 2400s，超时自动 /interrupt）")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="仅校验节点图与资产，不连云端")
    ap.add_argument("--host", default="")
    ap.add_argument("--port", type=int, default=22)
    ap.add_argument("--pw", default="")
    ap.add_argument("--auto-shutdown", action="store_true")
    ap.add_argument("--autodl-uuid", default="")
    args = ap.parse_args()

    bdir = args.build_dir.resolve()
    seg_filter = {x.strip().upper() for x in args.segments.split(",") if x.strip()} if args.segments else None
    jobs, _ = load_jobs(bdir, seg_filter)
    out_dir = (bdir / "videos" / args.round) if args.round else (bdir / "videos")
    out_dir.mkdir(parents=True, exist_ok=True)

    # 先在本地 0 元全量校验所有节点图
    graphs = {}
    pfx_round = f"{args.round}_" if args.round else ""
    for j in jobs:
        seed = args.seed_base + j["order"] * 100
        g = build_native_av_graph(
            j["img_names"], j["aud_names"], j["prompt_text"], args.width, args.height, j["length_frames"],
            seed, f"v11av_{pfx_round}{j['full_id']}", args.steps, args.scheduler, args.ref_image_size,
        )
        validate_graph(j, g)
        graphs[j["full_id"]] = (seed, g)
        print(f"[PLAN] {j['full_id']} -> {out_dir.name}/{j['full_id']}.mp4 | {j['length_frames']}f ({j['length_frames']/24:.2f}s) | {args.width}x{args.height} | refs({len(j['img_names'])})={[p.name for p in j['img_paths']]} | auds({len(j['aud_names'])})={[p.name for p in j['aud_paths']]}")

    if args.dry_run:
        print(f"[DRY-RUN PASS] {len(jobs)} 短包音画同出拓扑校验全绿（round={args.round or 'default'} / timeout={args.job_timeout}s / 远端前缀隔离）")
        return

    if not (args.host and args.pw):
        sys.exit("[FAIL] 实跑必须提供 --host 与 --pw")
    if args.auto_shutdown and not args.autodl_uuid and any(k in args.host.lower() for k in ("autodl", "seetacloud")):
        print("[WARN] 已开启 --auto-shutdown 但未传 --autodl-uuid：云容器内 shutdown 可能仅停机不退计费，跑完后请立即核验控制台/API 零计费！")

    rc = RemoteComfy(args.host, args.port, args.pw)
    report_items = []
    failed_count = 0
    tunnel_ready = False
    try:
        rc.connect()
        base_url = rc.open_tunnel()
        tunnel_ready = True
        all_pairs = [pair for j in jobs for pair in (*j["img_uploads"], *j["aud_uploads"])]
        rc.upload_missing(all_pairs)
        for j in jobs:
            fid = j["full_id"]
            dst = out_dir / f"{fid}.mp4"
            seed, g = graphs[fid]
            if args.skip_existing and dst.exists() and dst.stat().st_size > 100_000:
                print(f"[SKIP] {fid} 已存在")
                report_items.append({"seg_id": fid, "seed": seed, "status": "skipped", "mp4": str(dst)})
                continue
            t0 = time.time()
            try:
                outs = submit_and_wait(base_url, g, job_timeout=args.job_timeout)
                vinfo = None
                for node_out in outs.values():
                    for key in ("videos", "images", "gifs"):
                        for f in node_out.get(key, []):
                            if str(f.get("filename", "")).lower().endswith((".mp4", ".webm", ".mkv")):
                                vinfo = f
                                break
                        if vinfo:
                            break
                    if vinfo:
                        break
                if not vinfo:
                    raise RuntimeError(f"{fid} 未返回视频文件")
                sub = vinfo.get("subfolder", "")
                rpath = f"{REMOTE_OUTPUT_DIR}/{sub}/{vinfo['filename']}" if sub else f"{REMOTE_OUTPUT_DIR}/{vinfo['filename']}"
                rc.sftp.get(rpath, str(dst))
                sec = round(time.time() - t0, 1)
                print(f"[OK] {fid} -> {dst.name} ({sec}s)")
                report_items.append({"seg_id": fid, "seed": seed, "status": "ok", "render_sec": sec, "mp4": str(dst)})
            except Exception as exc:
                failed_count += 1
                sec = round(time.time() - t0, 1)
                print(f"[ERR] {fid} 渲染失败 ({sec}s): {exc}", file=sys.stderr)
                report_items.append({"seg_id": fid, "seed": seed, "status": "error", "render_sec": sec, "error": str(exc)})
    finally:
        if report_items:
            (out_dir / "h3_run_report_v11.json").write_text(json.dumps(report_items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.auto_shutdown and tunnel_ready:
            print("[SHUTDOWN] 触发 finally 硬关机释放云端算力...")
            hard_shutdown(rc, args.autodl_uuid)
        elif args.auto_shutdown:
            print("[SHUTDOWN-SKIP] ComfyUI 隧道未就绪，跳过自动关机以防误杀新开机实例")
        rc.close()
    if failed_count:
        sys.exit(f"[PARTIAL FAIL] 共 {failed_count}/{len(jobs)} 段渲染失败，详见 {out_dir / 'h3_run_report_v11.json'}")


if __name__ == "__main__":
    main()
