#!/usr/bin/env python3
"""
云端 RTX 4090 (24GB) MiniMax H3 后台自动批量图生视频脚本（零第三方依赖，仅用 Python 标准库）

常用后台运行命令（Linux 云主机 / Windows 通用）：
  # 1) 测试检测云端模型并预览计划（不消耗算力）
  python scripts/cloud_batch_minimax_h3.py --server http://127.0.0.1:8188 --dry-run

  # 2) 云端后台无人值守跑完全部 13 镜（每镜抽 2 张随机种子，8步 Turbo 极速模式，支持断点续跑）
  nohup python -u scripts/cloud_batch_minimax_h3.py --server http://127.0.0.1:8188 --seeds 2 --resume > batch_h3.log 2>&1 &

  # 2b) 轮询模式：每轮 13 镜各抽 1 张，抽完自动下一轮，无限循环直到 kill
  nohup python -u scripts/cloud_batch_minimax_h3.py --server http://127.0.0.1:6006 --rounds 0 --resume > batch_h3.log 2>&1 &

  # 3) 只重抽指定几个镜头（并切换 20 步标准高精度）
  python scripts/cloud_batch_minimax_h3.py --server http://127.0.0.1:8188 --shots S06 S07 S10 --no-turbo --seeds 2
"""
import argparse
import json
import mimetypes
import random
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEFAULTS = {
    "unet": "minimax_h3_fl2va_pruned_int8_convrot.safetensors",
    "clip": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
    "video_vae": "minimax_h3_video_vae_int8_convrot.safetensors",
    "audio_vae": "minimax_h3_audio_vae_fp32.safetensors",
    "turbo_lora": "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors",
}


def http_json(url: str, payload: dict | None = None, timeout: int = 30) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def pick_best(choices: list[str], preferred: str, keywords: list[str]) -> str:
    if preferred in choices:
        return preferred
    for kw in keywords:
        for c in choices:
            if kw.lower() in c.lower():
                return c
    return preferred


def detect_cloud_models(server: str, overrides: dict) -> dict:
    models = dict(DEFAULTS)
    try:
        info = http_json(f"{server}/object_info", timeout=20)
        unets = info.get("UNETLoader", {}).get("input", {}).get("required", {}).get("unet_name", [[]])[0]
        clips = info.get("CLIPLoader", {}).get("input", {}).get("required", {}).get("clip_name", [[]])[0]
        vaes = info.get("VAELoader", {}).get("input", {}).get("required", {}).get("vae_name", [[]])[0]
        loras = info.get("LoraLoaderModelOnly", {}).get("input", {}).get("required", {}).get("lora_name", [[]])[0]
        models["unet"] = pick_best(unets, DEFAULTS["unet"], ["fl2va", "minimax_h3_i2v", "minimax_h3"])
        models["clip"] = pick_best(clips, DEFAULTS["clip"], ["qwen3vl", "minimax_h3", "minimax"])
        models["video_vae"] = pick_best(vaes, DEFAULTS["video_vae"], ["minimax_h3_video_vae", "video_vae"])
        models["audio_vae"] = pick_best(vaes, DEFAULTS["audio_vae"], ["minimax_h3_audio_vae", "audio_vae"])
        models["turbo_lora"] = pick_best(loras, DEFAULTS["turbo_lora"], ["fl2v_turbo", "h3_turbo", "turbo"])
        if models["turbo_lora"] not in loras:
            models["turbo_lora"] = ""
        print("[AutoDetect] 已自动匹配云端 ComfyUI 模型文件：")
    except Exception as e:
        print(f"[Warn] 无法连接 {server}/object_info 自动探测模型（{e}），将使用官方默认文件名：")
    for k, v in overrides.items():
        if v:
            models[k] = v
    for k, v in models.items():
        print(f"  - {k:10s}: {v}")
    return models


def upload_image(server: str, img_path: Path, subfolder: str = "planA_keyframes") -> str:
    boundary = f"----ComfyBoundary{uuid.uuid4().hex}"
    mime = mimetypes.guess_type(img_path.name)[0] or "image/png"
    body = bytearray()
    for field, val in [("subfolder", subfolder), ("type", "input"), ("overwrite", "true")]:
        body.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"\r\n\r\n{val}\r\n".encode())
    body.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{img_path.name}\"\r\nContent-Type: {mime}\r\n\r\n".encode())
    body.extend(img_path.read_bytes())
    body.extend(f"\r\n--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        f"{server}/upload/image",
        data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.loads(r.read().decode("utf-8"))
    sub = res.get("subfolder", "")
    name = res.get("name", img_path.name)
    return f"{sub}/{name}" if sub else name


def align_h3_frames(n: int) -> int:
    n = max(5, int(n))
    while n % 17 != 5:
        n += 1
    return n


def build_prompt_graph(
    img_ref: str, prompt_text: str, width: int, height: int, length: int,
    seed: int, prefix: str, models: dict, use_turbo: bool, steps: int
) -> dict:
    g = {
        "1": {"class_type": "LoadImage", "inputs": {"image": img_ref}},
        "2": {"class_type": "UNETLoader", "inputs": {"unet_name": models["unet"], "weight_dtype": "default"}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": models["clip"], "type": "minimax", "device": "default"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": models["video_vae"]}},
        "5": {"class_type": "VAELoader", "inputs": {"vae_name": models["audio_vae"]}},
    }
    model_out = ["2", 0]
    if use_turbo and models.get("turbo_lora"):
        g["6"] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"model": ["2", 0], "lora_name": models["turbo_lora"], "strength_model": 1.0},
        }
        model_out = ["6", 0]

    g.update({
        "7": {
            "class_type": "MiniMaxH3ImageToVideo",
            "inputs": {
                "clip": ["3", 0], "vae": ["4", 0], "first_frame": ["1", 0],
                "prompt": prompt_text, "width": width, "height": height,
                "length": align_h3_frames(length),
            },
        },
        "8": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "9": {"class_type": "BasicGuider", "inputs": {"model": model_out, "conditioning": ["7", 0]}},
        "10": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "11": {"class_type": "BasicScheduler", "inputs": {"model": model_out, "scheduler": "simple", "steps": steps, "denoise": 1.0}},
        "12": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["8", 0], "guider": ["9", 0], "sampler": ["10", 0], "sigmas": ["11", 0], "latent_image": ["7", 1]}},
        "13": {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["4", 0]}},
        "14": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["12", 0], "vae": ["5", 0]}},
        "15": {"class_type": "CreateVideo", "inputs": {"images": ["13", 0], "audio": ["14", 0], "fps": 24}},
        "16": {"class_type": "SaveVideo", "inputs": {"video": ["15", 0], "filename_prefix": prefix, "format": "mp4", "codec": "h264"}},
    })
    return g


def wait_and_download(server: str, prompt_id: str, dst_mp4: Path, poll_sec: int = 5, timeout_sec: int = 1800) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout_sec:
        hist = http_json(f"{server}/history/{prompt_id}", timeout=20)
        if prompt_id in hist:
            item = hist[prompt_id]
            status = item.get("status", {}).get("status_str", "")
            if status == "error":
                print(f"  [ERR] ComfyUI 执行失败: {json.dumps(item.get('status', {}), ensure_ascii=False)[:400]}")
                return False
            out_node = item.get("outputs", {}).get("16", {})
            for key in ("videos", "images", "gifs"):
                for f in out_node.get(key, []):
                    fn = f.get("filename", "")
                    if fn.lower().endswith((".mp4", ".webm", ".mkv")):
                        q = urllib.parse.urlencode({"filename": fn, "subfolder": f.get("subfolder", ""), "type": f.get("type", "output")})
                        with urllib.request.urlopen(f"{server}/view?{q}", timeout=120) as r:
                            dst_mp4.write_bytes(r.read())
                        print(f"  [OK ] 下载完成 ({time.time()-t0:.1f}s): {dst_mp4.name} ({dst_mp4.stat().st_size/1024/1024:.2f} MB)")
                        return True
            print(f"  [ERR] 任务结束但未在输出节点找到视频文件: {out_node}")
            return False
        time.sleep(poll_sec)
    print(f"  [ERR] 等待超时 ({timeout_sec}s): prompt_id={prompt_id}")
    return False


def server_alive(server: str) -> bool:
    try:
        http_json(f"{server}/system_stats", timeout=5)
        return True
    except Exception:
        return False


def ensure_server(server: str, restart_cmd: str, wait_sec: int = 600) -> None:
    """ComfyUI 挂掉（如内存 OOM 被杀）时：执行重启命令并等待恢复；始终至少 sleep 几秒防止空转。"""
    time.sleep(5)
    if server_alive(server):
        return
    print(f"[WATCHDOG] ComfyUI 无响应 {time.strftime('%H:%M:%S')}", flush=True)
    if restart_cmd:
        print(f"[WATCHDOG] 执行重启: {restart_cmd}", flush=True)
        subprocess.run(restart_cmd, shell=True)
    t0 = time.time()
    while time.time() - t0 < wait_sec:
        if server_alive(server):
            print(f"[WATCHDOG] ComfyUI 已恢复 ({time.time()-t0:.0f}s)", flush=True)
            return
        time.sleep(10)
    print("[WATCHDOG] 等待超时，ComfyUI 仍未恢复，退出。", flush=True)
    sys.exit(2)


def run_rounds(args, server, shots, models, use_turbo, steps, client_id):
    """轮询抽卡：第 r 轮把所有镜头各抽 1 张，再开下一轮。--resume 时按已有版本数接着编号。"""
    img_refs = {}
    r = 1
    while args.rounds == 0 or r <= args.rounds:
        print(f"\n########## 第 {r} 轮 ##########", flush=True)
        for idx, s in enumerate(shots, start=1):
            img_p = args.img_dir / s["image"]
            if not img_p.exists():
                print(f"[SKIP] 缺少首帧图: {img_p}")
                continue
            tag = f"v{r}"
            if args.resume and list(args.out_dir.glob(f"{s['shot']}_{tag}_*.mp4")):
                print(f"[RESUME-SKIP] {s['shot']}_{tag} 已存在，跳过。")
                continue
            if s["shot"] not in img_refs:
                img_refs[s["shot"]] = upload_image(server, img_p)
            seed = args.base_seed + idx * 100 if r == 1 else random.randint(10000, 99999999)
            f_cnt = align_h3_frames(s["length_frames"])
            dst_mp4 = args.out_dir / f"{s['shot']}_{tag}_s{seed}.mp4"
            print(f"\n[R{r} {idx}/{len(shots)}] 提交 {s['shot']} ({tag}) | {f_cnt}f ({f_cnt/24:.2f}s) | seed={seed}", flush=True)
            graph = build_prompt_graph(
                img_ref=img_refs[s["shot"]], prompt_text=s["prompt"], width=args.width, height=args.height,
                length=f_cnt, seed=seed, prefix=f"planA_casket/{s['shot']}_{tag}_s{seed}",
                models=models, use_turbo=use_turbo, steps=steps,
            )
            for attempt in range(1, 4):
                try:
                    resp = http_json(f"{server}/prompt", {"prompt": graph, "client_id": client_id}, timeout=30)
                    pid = resp["prompt_id"]
                    print(f"  -> 已入队 prompt_id={pid}，等待 4090 渲染...", flush=True)
                    if wait_and_download(server, pid, dst_mp4):
                        break
                except Exception as e:
                    print(f"  [ERR] 第 {attempt} 次失败: {e}", flush=True)
                # 失败后先确认 ComfyUI 还活着；挂了就自动重启，再重抽这一张（不再空转刷屏）
                ensure_server(server, args.restart_cmd)
                if s["shot"] in img_refs:
                    try:
                        img_refs[s["shot"]] = upload_image(server, img_p)
                    except Exception as e:
                        print(f"  [ERR] 重新上传首帧失败: {e}", flush=True)
        r += 1
    print(f"\n轮询抽卡结束。视频保存目录: {args.out_dir}")


def main():
    ap = argparse.ArgumentParser(description="云端 RTX 4090 MiniMax H3 后台自动批量抽卡")
    ap.add_argument("--server", default="http://127.0.0.1:8188", help="ComfyUI 服务地址")
    ap.add_argument("--config", type=Path, required=True, help="分镜配置 JSON（必填）")
    ap.add_argument("--img-dir", type=Path, default=None, help="本地首帧图片目录（默认 <config同级>/keyframes）")
    ap.add_argument("--out-dir", type=Path, default=None, help="成品视频保存目录（默认 <config同级>/videos）")
    ap.add_argument("--width", type=int, default=704, help="竖屏宽度 (32倍数，4090 24GB 推荐 704 或 768)")
    ap.add_argument("--height", type=int, default=1248, help="竖屏高度 (32倍数，4090 24GB 推荐 1248 或 1344)")
    ap.add_argument("--seeds", type=int, default=1, help="每镜连续抽卡次数 (例如 2 = 每镜抽 2 版供挑片)")
    ap.add_argument("--restart-cmd", default="", help="ComfyUI 挂掉时自动执行的重启命令，如 'bash /root/start.sh'")
    ap.add_argument("--rounds",type=int, default=-1, help="轮询模式：每轮每镜只抽 1 张，抽完 13 镜再进下一轮；0=无限轮直到手动停止，-1=关闭(用 --seeds 旧模式)")
    ap.add_argument("--base-seed", type=int, default=42, help="起始随机种子")
    ap.add_argument("--no-turbo", action="store_true", help="关闭 8 步 Turbo LoRA，改用 20 步标准高精度")
    ap.add_argument("--steps", type=int, default=0, help="自定义步数 (0=自动: Turbo=8, 标准=20)")
    ap.add_argument("--shots", nargs="*", help="仅跑指定镜号，如 --shots S05 S06 S07")
    ap.add_argument("--resume", action="store_true", help="断点续跑：已存在的 mp4 自动跳过")
    ap.add_argument("--skip-gate", action="store_true", help="跳过 Gate 3 门禁（不推荐）")
    ap.add_argument("--dry-run", action="store_true", help="仅检查配置与模型探测，不提交任务")
    ap.add_argument("--unet", default="")
    ap.add_argument("--clip", default="")
    ap.add_argument("--video-vae", default="")
    ap.add_argument("--audio-vae", default="")
    ap.add_argument("--turbo-lora", default="")
    args = ap.parse_args()
    cfg_dir = args.config.resolve().parent
    args.img_dir = args.img_dir or (cfg_dir / "keyframes")
    args.out_dir = args.out_dir or (cfg_dir / "videos")

    server = args.server.rstrip("/")
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    if not args.skip_gate and "scenes" in cfg:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import gate_check
        if not gate_check.run_gates(args.config, args.config.resolve().parent, ["3"]):
            print("\n[BLOCKED] Gate 3 硬门禁未通过，拒绝上云！")
            sys.exit(1)
    shots = cfg.get("shots") or cfg.get("scenes", [])
    if args.shots:
        want = set(args.shots)
        shots = [s for s in shots if s["shot"] in want]

    use_turbo = not args.no_turbo
    steps = args.steps or (8 if use_turbo else 20)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    print(f"=== MiniMax H3 批量抽卡 | {len(shots)} 镜 × {args.seeds} 抽 | {args.width}x{args.height} | {'Turbo '+str(steps)+'步' if use_turbo else '标准 '+str(steps)+'步'} ===")
    models = detect_cloud_models(server, {
        "unet": args.unet, "clip": args.clip, "video_vae": args.video_vae,
        "audio_vae": args.audio_vae, "turbo_lora": args.turbo_lora,
    })

    if args.dry_run:
        for s in shots:
            img_p = args.img_dir / s["image"]
            ok = "OK" if img_p.exists() else "MISSING"
            f_cnt = align_h3_frames(s["length_frames"])
            print(f"  [{ok}] {s['shot']:4s} | {s['image']:8s} | {f_cnt:3d}f ({f_cnt/24:.2f}s) | {s['prompt'][:42]}...")
        print("Dry-run 校验完毕，未提交任何任务。")
        return

    client_id = uuid.uuid4().hex
    if args.rounds >= 0:
        run_rounds(args, server, shots, models, use_turbo, steps, client_id)
        return
    for idx, s in enumerate(shots, start=1):
        img_p = args.img_dir / s["image"]
        if not img_p.exists():
            print(f"[SKIP] 缺少首帧图: {img_p}")
            continue
        img_ref = upload_image(server, img_p)
        for k in range(args.seeds):
            seed = args.base_seed + idx * 100 + k if k == 0 else random.randint(10000, 99999999)
            tag = f"v{k+1}"
            dst_mp4 = args.out_dir / f"{s['shot']}_{tag}_s{seed}.mp4"
            if args.resume and list(args.out_dir.glob(f"{s['shot']}_{tag}_*.mp4")):
                print(f"[RESUME-SKIP] {s['shot']}_{tag} 已存在，跳过。")
                continue
            f_cnt = align_h3_frames(s["length_frames"])
            print(f"\n[{idx}/{len(shots)}] 提交 {s['shot']} ({tag}) | {f_cnt}f ({f_cnt/24:.2f}s) | seed={seed}")
            graph = build_prompt_graph(
                img_ref=img_ref, prompt_text=s["prompt"], width=args.width, height=args.height,
                length=f_cnt, seed=seed, prefix=f"planA_casket/{s['shot']}_{tag}_s{seed}",
                models=models, use_turbo=use_turbo, steps=steps,
            )
            try:
                resp = http_json(f"{server}/prompt", {"prompt": graph, "client_id": client_id}, timeout=30)
                pid = resp["prompt_id"]
                print(f"  -> 已入队 prompt_id={pid}，等待 4090 渲染...")
                wait_and_download(server, pid, dst_mp4)
            except Exception as e:
                print(f"  [ERR] 提交失败: {e}")

    print(f"\n全部批量抽卡完成！视频保存目录: {args.out_dir}")


if __name__ == "__main__":
    main()
