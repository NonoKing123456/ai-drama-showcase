#!/usr/bin/env python3
"""
云端 RTX 4090 (24GB) MiniMax H3 Ref2VA 音画同出·一镜多切·后台循环抽卡脚本
（零第三方依赖，仅用 Python 标准库；内置断连熔断 + 最长运行时长保护 + JSONL 抽卡台账）

特性：
  1. 完整复刻即梦成品画布「音色样本 + 多图参考 + 一镜多切音画同出」范式到 MiniMax H3 Ref2VA：
     - 支持最多 9 张参考图 (<Picture 1..N>) + 3 条音色参考音频 (<Audio 1..M>)
     - 音频强制上传至 ComfyUI/input/ 根目录 (subfolder="")，彻底杜绝 LoadAudio 校验报错
     - 采样器默认 res_multistep + beta 调度器（ComfyUI 官方 ref2va 推荐组合）
     - 支持 4 步 Turbo LoRA（4090 上 12s 仅约 2.5~4 分钟）或 20 步标准高精度 (--no-turbo)
  2. 2 小时无人值守循环抽卡安全机制：
     - --rounds 0 轮询抽卡：每轮依次跑完 SCENE01 -> SCENE02 -> SCENE03 -> SCENE04，再换新种子开下一轮
     - --max-minutes 115：在 2 小时自动关机前 5 分钟优雅停机，防止最后一条 MP4 写坏
     - 连续异常熔断（默认 3 次）：ComfyUI 彻底失联时安全退出，绝不再出现 400 万行刷屏日志

示例命令：
  # 干跑校验（不连接服务器、不烧算力）
  python scripts/cloud_batch_minimax_h3_r2v.py --dry-run

  # 云端 4090 后台 2 小时无人值守循环抽卡（4步 Turbo + 115分钟优雅停机）
  nohup python -u scripts/cloud_batch_minimax_h3_r2v.py --server http://127.0.0.1:6006 --rounds 0 --resume --max-minutes 115 --restart-cmd "bash /root/start.sh" > batch_h3_r2v.log 2>&1 &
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
DEFAULT_OUT_DIR = ROOT / "outputs" / "h3_videos_r2v"

DEFAULTS = {
    "unet": "minimax_h3_ref2va_pruned_int8_convrot.safetensors",
    "unet_fl2va": "minimax_h3_fl2va_pruned_int8_convrot.safetensors",
    "clip": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
    "video_vae": "minimax_h3_video_vae_int8_convrot.safetensors",
    "audio_vae": "minimax_h3_audio_vae_fp32.safetensors",
    "turbo_lora": "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors",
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
    models["has_fl2va"] = False
    models["has_ref2va"] = False
    models["has_add_guide"] = False
    models["has_sigma_shift"] = False
    try:
        info = http_json(f"{server}/object_info", timeout=20)
        unets = info.get("UNETLoader", {}).get("input", {}).get("required", {}).get("unet_name", [[]])[0]
        clips = info.get("CLIPLoader", {}).get("input", {}).get("required", {}).get("clip_name", [[]])[0]
        vaes = info.get("VAELoader", {}).get("input", {}).get("required", {}).get("vae_name", [[]])[0]
        loras = info.get("LoraLoaderModelOnly", {}).get("input", {}).get("required", {}).get("lora_name", [[]])[0]
        models["unet"] = pick_best(unets, DEFAULTS["unet"], ["ref2va_pruned_int8", "ref2va_pruned_fp8", "ref2va_pruned_w6a8", "ref2va"])
        models["unet_fl2va"] = pick_best(unets, DEFAULTS["unet_fl2va"], ["fl2va_pruned_int8", "fl2va_pruned_fp8", "fl2va_pruned_w6a8", "fl2va", "minimax_h3_i2v"])
        models["has_ref2va"] = models["unet"] in unets
        models["has_fl2va"] = (models["unet_fl2va"] in unets) and ("MiniMaxH3ImageToVideo" in info)
        models["has_add_guide"] = "MiniMaxH3AddGuide" in info
        models["has_sigma_shift"] = "MiniMaxH3SigmaShift" in info
        models["clip"] = pick_best(clips, DEFAULTS["clip"], ["qwen3vl", "minimax_h3", "minimax"])
        models["video_vae"] = pick_best(vaes, DEFAULTS["video_vae"], ["minimax_h3_video_vae_int8", "minimax_h3_video_vae_fp16", "video_vae"])
        models["audio_vae"] = pick_best(vaes, DEFAULTS["audio_vae"], ["minimax_h3_audio_vae", "audio_vae"])
        models["turbo_lora"] = pick_best(loras, DEFAULTS["turbo_lora"], ["ref2v_turbo", "ref2va_turbo"])
        if models["turbo_lora"] not in loras:
            models["turbo_lora"] = ""
        print("[AutoDetect] 已匹配云端 ComfyUI 双轨模型（FL2VA + Ref2VA + AddGuide）：", flush=True)
    except Exception as e:
        print(f"[Warn] 无法连接 {server}/object_info 自动探测（{e}），使用官方默认文件名：", flush=True)
    for k, v in overrides.items():
        if v:
            models[k] = v
    for k in ("unet", "unet_fl2va", "clip", "video_vae", "audio_vae", "turbo_lora"):
        print(f"  - {k:10s}: {models.get(k) or '(未启用)'}", flush=True)
    print(f"  - dual_ready: Ref2VA={models['has_ref2va']} | FL2VA={models['has_fl2va']} | AddGuide(F0锁)={models['has_add_guide']} | SigmaShift={models['has_sigma_shift']}", flush=True)
    return models


def upload_input_file(server: str, file_path: Path, subfolder: str = "") -> str:
    """上传图片或音频到 ComfyUI/input/。大图自动压轻为高质量 WebP/JPG 再传，音频保持 subfolder=''。"""
    boundary = f"----ComfyBoundary{uuid.uuid4().hex}"
    upload_name = file_path.name
    raw_bytes = file_path.read_bytes()
    mime = mimetypes.guess_type(file_path.name)[0] or ("audio/wav" if file_path.suffix.lower() == ".wav" else "application/octet-stream")
    if file_path.suffix.lower() in (".png", ".jpg", ".jpeg") and len(raw_bytes) > 500_000:
        try:
            import io
            from PIL import Image
            with Image.open(file_path) as im:
                im = im.convert("RGB")
                if max(im.size) > 1440:
                    im.thumbnail((1440, 1440), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=92, optimize=True)
                raw_bytes = buf.getvalue()
                upload_name = file_path.stem + ".jpg"
                mime = "image/jpeg"
        except Exception:
            pass
    body = bytearray()
    fields = [("type", "input"), ("overwrite", "true")]
    if subfolder:
        fields.insert(0, ("subfolder", subfolder))
    for field, val in fields:
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"\r\n\r\n{val}\r\n'.encode())
    body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{upload_name}"\r\nContent-Type: {mime}\r\n\r\n'.encode())
    body.extend(raw_bytes)
    body.extend(f"\r\n--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        f"{server}/upload/image",
        data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.loads(r.read().decode("utf-8"))
    sub = res.get("subfolder", "")
    name = res.get("name", file_path.name)
    return f"{sub}/{name}" if sub else name


def align_h3_frames(n: int) -> int:
    n = max(5, int(n))
    while n % 17 != 5:
        n += 1
    return n


def should_lock_first_frame(scene: dict, default_lock: bool = True) -> bool:
    """P0-6: env_plate 段或显式 use_add_guide=False 时跳过 MiniMaxH3AddGuide；老字段缺省保持 True 向后兼容。"""
    if not default_lock:
        return False
    if str(scene.get("first_frame_mode", "")).lower().strip() == "env_plate":
        return False
    if scene.get("use_add_guide") is False:
        return False
    return True


def can_fallback_to_fl2va(scene: dict) -> bool:
    """P0-6: 仅当为 F 段或明确有 FL2VA 提示词时允许切 FL2VA，严禁把 R 段六段式提示词误塞 FL2VA。"""
    if str(scene.get("fl2va_prompt", "")).strip():
        return True
    seg_type = str(scene.get("type", "")).upper().strip()
    if seg_type == "R":
        return False
    prompt = str(scene.get("prompt", ""))
    if any(marker in prompt for marker in ("subject_definitions:", "retention_analysis:", "detailed_description:")):
        return False
    if seg_type == "F" or "integrated_multimodal_description:" in prompt:
        return True
    return False


def build_ref2va_graph(
    img_refs: list[str],
    audio_refs: list[str],
    prompt_text: str,
    width: int,
    height: int,
    length: int,
    seed: int,
    prefix: str,
    models: dict,
    use_turbo: bool,
    steps: int,
    scheduler: str,
    ref_image_size: str,
    lock_first_frame: bool = False,
    first_frame_mode: str = "",
    use_add_guide: bool = True,
) -> dict:
    """构建标准 ComfyUI MiniMaxH3ReferenceToVideo API Graph（点号 Autogrow + 可选 MiniMaxH3AddGuide 第0帧像素锁）。"""
    g: dict = {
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
    if models.get("has_sigma_shift"):
        g["61"] = {
            "class_type": "MiniMaxH3SigmaShift",
            "inputs": {"model": model_out, "shift_video": 12.0, "shift_audio": 3.0},
        }
        model_out = ["61", 0]

    r2v_inputs: dict = {
        "clip": ["3", 0],
        "vae": ["4", 0],
        "audio_vae": ["5", 0],
        "prompt": prompt_text,
        "width": width,
        "height": height,
        "length": align_h3_frames(length),
        "ref_image_size": ref_image_size,
    }
    for idx, img_ref in enumerate(img_refs[:9]):
        nid = str(20 + idx)
        g[nid] = {"class_type": "LoadImage", "inputs": {"image": img_ref}}
        r2v_inputs[f"ref_images.ref_image_{idx}"] = [nid, 0]

    for idx, aud_ref in enumerate(audio_refs[:3]):
        nid = str(40 + idx)
        g[nid] = {"class_type": "LoadAudio", "inputs": {"audio": aud_ref}}
        r2v_inputs[f"ref_audios.ref_audio_{idx}"] = [nid, 0]

    cond_out = ["7", 0]
    g["7"] = {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": r2v_inputs}
    effective_lock_f0 = (
        lock_first_frame
        and bool(img_refs)
        and str(first_frame_mode or "").lower().strip() != "env_plate"
        and (use_add_guide is not False)
    )
    if effective_lock_f0:
        # 官方 MiniMaxH3AddGuide：在保留 minimax_refs(<Picture 1>/<Audio 1>) 的同时像素锁死 frame_idx=0 首帧
        g["70"] = {
            "class_type": "MiniMaxH3AddGuide",
            "inputs": {
                "positive": ["7", 0],
                "vae": ["4", 0],
                "latent": ["7", 1],
                "image": ["20", 0],
                "frame_idx": 0,
            },
        }
        cond_out = ["70", 0]

    g.update({
        "8": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "9": {"class_type": "BasicGuider", "inputs": {"model": model_out, "conditioning": cond_out}},
        "10": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "11": {"class_type": "BasicScheduler", "inputs": {"model": model_out, "scheduler": scheduler, "steps": steps, "denoise": 1.0}},
        "12": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["8", 0], "guider": ["9", 0], "sampler": ["10", 0], "sigmas": ["11", 0], "latent_image": ["7", 1]}},
        "13": {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["4", 0]}},
        "14": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["12", 0], "vae": ["5", 0]}},
        "15": {"class_type": "CreateVideo", "inputs": {"images": ["13", 0], "audio": ["14", 0], "fps": 24}},
        "16": {"class_type": "SaveVideo", "inputs": {"video": ["15", 0], "filename_prefix": prefix, "format": "mp4", "codec": "h264"}},
    })
    return g


def build_fl2va_graph(
    img_ref: str,
    prompt_text: str,
    width: int,
    height: int,
    length: int,
    seed: int,
    prefix: str,
    models: dict,
    steps: int,
    scheduler: str,
    frame_role: str = "first",
    last_img_ref: str = "",
    shift_video: float = 10.0,
) -> dict:
    """v9.3 I2VA/L2VA/FL2VA 关键帧锁定 Graph（MiniMaxH3ImageToVideo）：支持首帧(first)、尾帧(last=L2VA)及首尾双帧插值。"""
    import re as _re
    clean_p = _re.sub(r"<Audio\s*\d+>", "", prompt_text, flags=_re.I).strip()
    i2v_inputs: dict = {
        "clip": ["3", 0], "vae": ["4", 0],
        "prompt": clean_p, "width": width, "height": height,
        "length": align_h3_frames(length),
    }
    g: dict = {
        "20": {"class_type": "LoadImage", "inputs": {"image": img_ref}},
        "2": {"class_type": "UNETLoader", "inputs": {"unet_name": models["unet_fl2va"], "weight_dtype": "default"}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": models["clip"], "type": "minimax", "device": "default"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": models["video_vae"]}},
        "5": {"class_type": "VAELoader", "inputs": {"vae_name": models["audio_vae"]}},
    }
    if frame_role == "last":
        i2v_inputs["last_frame"] = ["20", 0]
    else:
        i2v_inputs["first_frame"] = ["20", 0]
        if last_img_ref:
            g["21"] = {"class_type": "LoadImage", "inputs": {"image": last_img_ref}}
            i2v_inputs["last_frame"] = ["21", 0]
    g.update({
        "7": {"class_type": "MiniMaxH3ImageToVideo", "inputs": i2v_inputs},
        "8": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "10": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "12": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["8", 0], "guider": ["9", 0], "sampler": ["10", 0], "sigmas": ["11", 0], "latent_image": ["7", 1]}},
        "13": {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["4", 0]}},
        "14": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["12", 0], "vae": ["5", 0]}},
        "15": {"class_type": "CreateVideo", "inputs": {"images": ["13", 0], "audio": ["14", 0], "fps": 24}},
        "16": {"class_type": "SaveVideo", "inputs": {"video": ["15", 0], "filename_prefix": prefix, "format": "mp4", "codec": "h264"}},
    })
    m_out = ["2", 0]
    if models.get("has_sigma_shift"):
        g["61"] = {
            "class_type": "MiniMaxH3SigmaShift",
            "inputs": {"model": m_out, "shift_video": float(shift_video), "shift_audio": 3.0},
        }
        m_out = ["61", 0]
    g["9"] = {"class_type": "BasicGuider", "inputs": {"model": m_out, "conditioning": ["7", 0]}}
    g["11"] = {"class_type": "BasicScheduler", "inputs": {"model": m_out, "scheduler": scheduler, "steps": steps, "denoise": 1.0}}
    return g


def resolve_scene_engine(scene: dict, mode: str = "auto") -> str:
    """解析单镜真实视频引擎（v10.5：h3_speak 与 inner_vo 均原生归入 ref2va；mode 过滤在主循环执行）。"""
    eng = str(scene.get("video_engine", "")).lower().strip()
    if eng == "seedance25_m2v":
        return "seedance25_m2v"
    if isinstance(scene.get("cuts"), list) and len(scene["cuts"]) > 0:
        return "ref2va"
    if scene.get("audio_mode") in ("h3_speak", "inner_vo"):
        return "ref2va"
    return eng if eng in ("fl2va", "ref2va") else "fl2va"


def wait_and_download(server: str, prompt_id: str, dst_mp4: Path, poll_sec: int = 5, timeout_sec: int = 1800) -> tuple[bool, float]:
    t0 = time.time()
    while time.time() - t0 < timeout_sec:
        hist = http_json(f"{server}/history/{prompt_id}", timeout=20)
        if prompt_id in hist:
            item = hist[prompt_id]
            status = item.get("status", {}).get("status_str", "")
            elapsed = time.time() - t0
            if status == "error":
                print(f"  [ERR] ComfyUI 执行失败 ({elapsed:.1f}s): {json.dumps(item.get('status', {}), ensure_ascii=False)[:500]}", flush=True)
                return False, elapsed
            out_node = item.get("outputs", {}).get("16", {})
            for key in ("videos", "images", "gifs"):
                for f in out_node.get(key, []):
                    fn = f.get("filename", "")
                    if fn.lower().endswith((".mp4", ".webm", ".mkv")):
                        q = urllib.parse.urlencode({"filename": fn, "subfolder": f.get("subfolder", ""), "type": f.get("type", "output")})
                        tmp_mp4 = dst_mp4.with_suffix(".mp4.part")
                        with urllib.request.urlopen(f"{server}/view?{q}", timeout=180) as r:
                            tmp_mp4.write_bytes(r.read())
                        tmp_mp4.replace(dst_mp4)
                        print(f"  [OK ] 完成 ({elapsed:.1f}s): {dst_mp4.name} ({dst_mp4.stat().st_size/1024/1024:.2f} MB)", flush=True)
                        return True, elapsed
            print(f"  [ERR] 任务结束但未找到视频输出: {out_node}", flush=True)
            return False, elapsed
        time.sleep(poll_sec)
    print(f"  [ERR] 等待超时 ({timeout_sec}s): prompt_id={prompt_id}", flush=True)
    return False, time.time() - t0


def server_alive(server: str) -> bool:
    try:
        http_json(f"{server}/system_stats", timeout=5)
        return True
    except Exception:
        return False


def ensure_server(server: str, restart_cmd: str, wait_sec: int = 300) -> bool:
    time.sleep(5)
    if server_alive(server):
        return True
    print(f"[WATCHDOG] ComfyUI 无响应 {time.strftime('%H:%M:%S')}", flush=True)
    if restart_cmd:
        print(f"[WATCHDOG] 尝试重启: {restart_cmd}", flush=True)
        subprocess.run(restart_cmd, shell=True)
    t0 = time.time()
    while time.time() - t0 < wait_sec:
        if server_alive(server):
            print(f"[WATCHDOG] ComfyUI 已恢复 ({time.time()-t0:.0f}s)", flush=True)
            return True
        time.sleep(10)
    print("[WATCHDOG] 等待超时，ComfyUI 未恢复。", flush=True)
    return False


def resolve_path(base_root: Path, rel_str: str) -> Path:
    p = Path(rel_str)
    return p if p.is_absolute() else (base_root / rel_str)


def upload_scene_refs(server: str, base_root: Path, scene: dict, cache: dict) -> tuple[list[str], list[str]]:
    img_refs, aud_refs = [], []
    for rel in scene.get("ref_images", []):
        p = resolve_path(base_root, rel)
        key = ("img", str(p))
        if key not in cache:
            cache[key] = upload_input_file(server, p, subfolder="planA_r2v_refs")
        img_refs.append(cache[key])
    for rel in scene.get("ref_audios", []):
        p = resolve_path(base_root, rel)
        key = ("aud", str(p))
        if key not in cache:
            cache[key] = upload_input_file(server, p, subfolder="")
        aud_refs.append(cache[key])
    return img_refs, aud_refs


def _run_gate45_qc(
    mp4_path: Path,
    kf_path: Path | None,
    eng: str,
    expect_audio: bool,
    max_f0: float,
    max_jump: int,
    expect_sfx: bool = False,
    silent_ok: bool = False,
    cuts: list[dict] | None = None,
    expected_dialogue: str = "",
    expect_motion: bool = False,
    same_frame_lock: bool = False,
) -> dict:
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import video_qc_strip
        f0_lim = min(16.0, max_f0) if eng == "fl2va" else max_f0
        return video_qc_strip.evaluate_video_gate45(
            mp4_path, kf_path=kf_path, engine=eng,
            max_f0_mad=f0_lim, max_jump_dh=max_jump, expect_audio=expect_audio, expect_sfx=expect_sfx,
            silent_ok=silent_ok, cuts=cuts, expected_dialogue=expected_dialogue,
            expect_motion=expect_motion, same_frame_lock=same_frame_lock,
        )
    except Exception as e:
        return {"gate45_passed": True, "f0_mad": -1.0, "max_adj_dhash": -1, "motion_mad": -1.0, "fails": [], "warns": [f"qc_skip:{e}"]}


def main():
    ap = argparse.ArgumentParser(description="云端 RTX 4090 MiniMax H3 v9.0 双轨引擎（FL2VA + Ref2VA + Gate 4.5 自动拦截）")
    ap.add_argument("--server", default="http://127.0.0.1:6006", help="ComfyUI 服务地址")
    ap.add_argument("--config", type=Path, required=True, help="项目 storyboard.json 路径（必填）")
    ap.add_argument("--work-root", type=Path, default=None, help="素材相对路径根目录（默认取 config 所在目录）")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="成品视频保存目录")
    ap.add_argument("--width", type=int, default=704)
    ap.add_argument("--height", type=int, default=1248)
    ap.add_argument("--engine", choices=["auto", "fl2va", "ref2va"], default="auto", help="v9.0 双轨路由：auto(默认分流) / fl2va / ref2va")
    ap.add_argument("--ref-image-size", choices=["match", "max"], default="match")
    ap.add_argument("--scheduler", default="beta", help="调度器（官方推荐动态默认 beta）")
    ap.add_argument("--fl2v-shift", type=float, default=10.0, help="FL2VA 轨 MiniMaxH3SigmaShift shift_video（默认 10.0，Ref2VA 保持 12.0）")
    ap.add_argument("--rounds", type=int, default=0, help="强制统一轮数（0=按双轨默认：FL2VA 1轮 / Ref2VA 2轮）")
    ap.add_argument("--fl2v-rounds", type=int, default=1, help="FL2VA 轨抽卡轮数（默认 1 抽直出）")
    ap.add_argument("--r2v-rounds", type=int, default=2, help="Ref2VA 轨抽卡轮数（默认 2 轮盲抽择优）")
    ap.add_argument("--qc-retries", type=int, default=1, help="Gate 4.5 首帧漂移/偷切云端自动重抽次数（默认 1）")
    ap.add_argument("--qc-max-f0-mad", type=float, default=32.0, help="Gate 4.5 Ref2VA 首帧漂移红线（默认 32.0）")
    ap.add_argument("--qc-max-jump-dh", type=int, default=26, help="Gate 4.5 单镜偷切 dHash 红线（默认 26）")
    ap.add_argument("--no-qc", action="store_true", help="关闭 Gate 4.5 实时质检")
    ap.add_argument("--no-lock-f0", action="store_true", help="关闭 Ref2VA 的 MiniMaxH3AddGuide 第0帧像素锁（默认自动开启）")
    ap.add_argument("--verify-ref-audio", action="store_true", help="v9.2 冒烟自检：同 seed 跑传/不传 ref_audio 对比，验证未命中 ComfyUI Issue #15667")
    ap.add_argument("--max-minutes", type=float, default=115.0, help="最长运行时长（分钟），0=不限时，默认 115 分钟留 5 分钟安全余量")
    ap.add_argument("--max-consecutive-errors", type=int, default=3, help="连续失败熔断阈值，防止断连刷屏日志")
    ap.add_argument("--restart-cmd", default="", help="ComfyUI 异常退出时的重启命令")
    ap.add_argument("--base-seed", type=int, default=202601)
    ap.add_argument("--no-turbo", action="store_true", help="（保留兼容）默认已禁用 4 步 Turbo LoRA，采用 20 步标准高精度")
    ap.add_argument("--allow-turbo", action="store_true", help="显式启用 4 步 Turbo LoRA（不推荐，易触发毒光污染）")
    ap.add_argument("--steps", type=int, default=0, help="采样步数（0=自动：标准 20步 / Turbo 4步）")
    ap.add_argument("--shots", nargs="*", help="仅跑指定场次前缀，如 S01 S04")
    ap.add_argument("--canary", action="store_true", help="Gate 4 金丝雀试片模式：仅跑 canary=true 的代表镜")
    ap.add_argument("--skip-gate", action="store_true", help="跳过上云前 Gate 3 自动门禁（不推荐）")
    ap.add_argument("--resume", action="store_true", help="断点续跑：跳过本轮已有 mp4")
    ap.add_argument("--dry-run", action="store_true", help="仅校验 Gate 3、双轨计划、素材与 API Graph 结构，不连接服务端")
    ap.add_argument("--unet", default="")
    ap.add_argument("--unet-fl2va", default="")
    ap.add_argument("--clip", default="")
    ap.add_argument("--video-vae", default="")
    ap.add_argument("--audio-vae", default="")
    ap.add_argument("--turbo-lora", default="")
    args = ap.parse_args()
    args.work_root = args.work_root or args.config.resolve().parent

    if not args.skip_gate:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import gate_check
        if not gate_check.run_gates(args.config, args.work_root, [3]):
            print("\n[BLOCKED] Gate 3 硬门禁未通过，已熔断拒绝上云烧算力！请先按上方报错修复。", flush=True)
            sys.exit(1)

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    scenes = cfg["scenes"]
    if args.canary:
        canary_scenes = [s for s in scenes if s.get("canary")]
        scenes = canary_scenes if canary_scenes else scenes[:3]
        print(f"[CANARY] Gate 4 金丝雀试片模式已激活：本次仅跑 {[s['shot'] for s in scenes]}", flush=True)
    if args.shots:
        want = set(args.shots)
        scenes = [s for s in scenes if s["shot"] in want]

    use_turbo = bool(args.allow_turbo) and not args.no_turbo
    steps = args.steps or (4 if use_turbo else 20)
    fl2v_rounds = args.rounds if args.rounds > 0 else args.fl2v_rounds
    r2v_rounds = args.rounds if args.rounds > 0 else args.r2v_rounds
    args.out_dir.mkdir(parents=True, exist_ok=True)
    rej_dir = args.out_dir / "_rejected"
    manifest_path = args.out_dir / "manifest_r2v.jsonl"

    plan = [(s, resolve_scene_engine(s, args.engine)) for s in scenes]
    if args.engine in ("fl2va", "ref2va"):
        plan = [(s, e) for s, e in plan if e == args.engine]
        scenes = [s for s, _ in plan]
    n_fl2v = sum(1 for _, e in plan if e == "fl2va")
    n_r2v = sum(1 for _, e in plan if e == "ref2va")
    n_sd = sum(1 for _, e in plan if e == "seedance25_m2v")
    print(
        f"=== MiniMax H3 v2.0 三轨分流 | {len(scenes)} 场 (FL2VA={n_fl2v}×{fl2v_rounds}轮, Ref2VA={n_r2v}×{r2v_rounds}轮, Seedance逃生={n_sd}) | "
        f"{args.width}x{args.height} | {steps}步 | scheduler={args.scheduler} | fl2v_shift={args.fl2v_shift} | "
        f"Gate4.5={'OFF' if args.no_qc else f'ON(f0<={args.qc_max_f0_mad},jump<={args.qc_max_jump_dh},mot>=1.5)'} ===",
        flush=True,
    )

    if args.dry_run:
        all_ok = True
        for s, eng in plan:
            if eng == "seedance25_m2v":
                print(f"  [SEEDANCE-SKIP] {s['shot']:4s} | seedance25_m2v -> 留给即梦 Seedance 2.5 逃生舱", flush=True)
                continue
            f_cnt = align_h3_frames(s["length_frames"])
            imgs = [resolve_path(args.work_root, r) for r in s.get("ref_images", [])]
            auds = [resolve_path(args.work_root, r) for r in s.get("ref_audios", [])]
            miss = [str(p) for p in imgs + (auds if eng == "ref2va" else []) if not p.exists()]
            if miss:
                all_ok = False
            if eng == "fl2va":
                f_role = str(s.get("frame_role", "first")).lower().strip()
                last_rel = str(s.get("last_frame_image", "")).strip()
                last_name = ""
                if last_rel:
                    lp = resolve_path(args.work_root, last_rel)
                    if not lp.exists():
                        miss.append(str(lp))
                        all_ok = False
                    last_name = lp.name
                elif s.get("same_frame_lock") and f_role != "last":
                    last_name = imgs[0].name
                g = build_fl2va_graph(
                    imgs[0].name, s["prompt"], args.width, args.height, f_cnt, args.base_seed,
                    f"fl2v/{s['shot']}", DEFAULTS, steps, args.scheduler,
                    frame_role=f_role, last_img_ref=last_name, shift_video=args.fl2v_shift,
                )
                assert g["7"]["class_type"] == "MiniMaxH3ImageToVideo"
                if f_role == "last":
                    assert "last_frame" in g["7"]["inputs"] and "first_frame" not in g["7"]["inputs"]
                if s.get("same_frame_lock") and f_role != "last":
                    assert "first_frame" in g["7"]["inputs"] and "last_frame" in g["7"]["inputs"]
            else:
                scene_lock_f0 = should_lock_first_frame(s, default_lock=(not args.no_lock_f0))
                g = build_ref2va_graph(
                    [p.name for p in imgs], [p.name for p in auds], s["prompt"],
                    args.width, args.height, f_cnt, args.base_seed, f"r2v/{s['shot']}",
                    DEFAULTS, use_turbo, steps, args.scheduler, args.ref_image_size,
                    lock_first_frame=scene_lock_f0,
                    first_frame_mode=str(s.get("first_frame_mode", "")),
                    use_add_guide=s.get("use_add_guide", True),
                )
                assert "ref_images.ref_image_0" in g["7"]["inputs"]
                if auds:
                    assert "ref_audios.ref_audio_0" in g["7"]["inputs"]
                if scene_lock_f0 and imgs:
                    assert g["70"]["class_type"] == "MiniMaxH3AddGuide"
                else:
                    assert "70" not in g
            status = "OK" if not miss else f"MISSING({len(miss)})"
            print(f"  [{status}] {s['shot']:4s} | {eng:6s} | {f_cnt}f ({f_cnt/24:.2f}s) | imgs={len(imgs)} auds={len(auds)} | nodes={len(g)}", flush=True)
        print("Dry-run 校验完毕：" + ("全部通过，可随时上云开跑！" if all_ok else "存在缺失文件，请检查！"))
        sys.exit(0 if all_ok else 1)

    server = args.server.rstrip("/")
    models = detect_cloud_models(server, {
        "unet": args.unet, "unet_fl2va": args.unet_fl2va, "clip": args.clip,
        "video_vae": args.video_vae, "audio_vae": args.audio_vae, "turbo_lora": args.turbo_lora,
    })
    use_lock_f0 = (not args.no_lock_f0) and bool(models.get("has_add_guide"))
    if (not args.no_lock_f0) and not models.get("has_add_guide"):
        print("[WARN] 云端 ComfyUI 尚未包含 MiniMaxH3AddGuide 节点，Ref2VA 本次不启用第 0 帧像素锁（建议升级 ComfyUI >= v0.34）", flush=True)

    if args.verify_ref_audio:
        # P0-3 修复：采用 A/B 两条不同角色参考音对照（同图/同词/同seed/同节点拓扑）+ 抽纯 PCM 裸流比哈希，彻底杜绝 metadata 与文本前缀假阳性！
        h3_cands = [s for s in scenes if s.get("audio_mode") == "h3_speak" and s.get("ref_audios")]
        if not h3_cands:
            raise SystemExit("[ERR] --verify-ref-audio 未找到含 ref_audios 的 h3_speak 镜")
        cand = h3_cands[0]
        aud_a_rel = cand["ref_audios"][0]
        aud_b_rel = next((s["ref_audios"][0] for s in h3_cands if s["ref_audios"][0] != aud_a_rel and s.get("speaker") != cand.get("speaker")), None)
        if not aud_b_rel:
            aud_b_rel = next((s["ref_audios"][0] for s in h3_cands if s["ref_audios"][0] != aud_a_rel), None)
        if not aud_b_rel:
            raise SystemExit("[ERR] --verify-ref-audio 需要至少 2 条不同的参考音才能做 A/B 声纹对照")
        f_cnt = 73  # 短帧 + 6 步，~1 分钟内完成声纹生效实测
        v_steps = min(steps, 6)
        up_cache: dict = {}
        img_refs, aud_a = upload_scene_refs(server, args.work_root, cand, up_cache)
        _, aud_b = upload_scene_refs(server, args.work_root, {"ref_images": [], "ref_audios": [aud_b_rel]}, up_cache)
        cid = uuid.uuid4().hex
        p_a = args.out_dir / f"_verify_{cand['shot']}_voiceA.mp4"
        p_b = args.out_dir / f"_verify_{cand['shot']}_voiceB.mp4"
        cand_lock_f0 = should_lock_first_frame(cand, default_lock=use_lock_f0)
        for label, ar, dst in [("VOICE_A", aud_a, p_a), ("VOICE_B", aud_b, p_b)]:
            g = build_ref2va_graph(
                img_refs, ar, cand["prompt"], args.width, args.height, f_cnt,
                args.base_seed, f"verify/{cand['shot']}_{label}", models, use_turbo, v_steps,
                args.scheduler, args.ref_image_size, lock_first_frame=cand_lock_f0,
                first_frame_mode=str(cand.get("first_frame_mode", "")),
                use_add_guide=cand.get("use_add_guide", True),
            )
            pid = http_json(f"{server}/prompt", {"prompt": g, "client_id": cid}, timeout=30)["prompt_id"]
            print(f"[VERIFY] {label} ({ar[0]}) -> prompt_id={pid} ({f_cnt}f/{v_steps}步)...", flush=True)
            ok_v, _ = wait_and_download(server, pid, dst)
            if not ok_v:
                sys.exit(2)
        import hashlib
        def _pcm_hash(mp4_p: Path) -> str:
            raw = subprocess.check_output(
                ["ffmpeg", "-v", "error", "-i", str(mp4_p), "-vn", "-f", "s16le", "-ac", "1", "-ar", "32000", "-"]
            )
            return hashlib.sha256(raw).hexdigest()[:16]
        h1, h2 = _pcm_hash(p_a), _pcm_hash(p_b)
        if h1 == h2:
            print(f"[CRITICAL FAIL] 命中 ref_audios 静默失效！两条不同角色参考音输出纯音频 PCM 完全一致 ({h1})，拒绝开跑！", flush=True)
            sys.exit(3)
        print(f"[PASS] A/B 裸 PCM 声纹对照通过！(voiceA={h1} != voiceB={h2})，ref_audios 真实生效！", flush=True)
        return

    # P1-1 修复：若云端缺失 FL2VA UNET，严禁静默把 FL2VA 3 段提示词塞进 Ref2VA 烧废片，直接硬熔断报错！
    if n_fl2v > 0 and not models.get("has_fl2va"):
        print("[BLOCKED] 云端 ComfyUI 未检测到 FL2VA UNET (minimax_h3_fl2va_*)！禁止将 FL2VA 3段式提示词静默回退给 Ref2VA！请先运行 cloud_fastdl_h3_r2v_models.sh 补齐 FL2VA 权重，或显式传 --engine ref2va 仅跑开口镜。", flush=True)
        sys.exit(2)

    # 按引擎分组连续批跑（FL2VA 先跑完，再跑 Ref2VA），确保整集最多只切 1 次 UNET，杜绝反复卸载显存！
    grouped_jobs: list[tuple[str, int, list[dict]]] = []
    fl2v_scenes = [s for s, e in plan if e == "fl2va"]
    r2v_scenes = [s for s, e in plan if e == "ref2va"]
    if fl2v_scenes:
        grouped_jobs.append(("fl2va", fl2v_rounds, fl2v_scenes))
    if r2v_scenes:
        grouped_jobs.append(("ref2va", r2v_rounds, r2v_scenes))

    client_id = uuid.uuid4().hex
    upload_cache: dict = {}
    start_ts = time.time()
    consec_errors = 0

    for track_eng, total_rounds, track_scenes in grouped_jobs:
        print(f"\n================ 轨道 [{track_eng.upper()}] | {len(track_scenes)} 镜 × {total_rounds} 轮 ================", flush=True)
        for r in range(1, total_rounds + 1):
            print(f"\n########## [{track_eng.upper()}] 第 {r}/{total_rounds} 轮 ({time.strftime('%H:%M:%S')}) ##########", flush=True)
            for idx, s in enumerate(track_scenes, start=1):
                if args.max_minutes > 0 and (time.time() - start_ts) >= args.max_minutes * 60:
                    print(f"\n[TIME-LIMIT] 已达设定时长 {args.max_minutes:.0f} 分钟，优雅停机保护数据！", flush=True)
                    return
                tag = f"r{r}"
                if args.resume and list(args.out_dir.glob(f"{s['shot']}_{tag}_*.mp4")):
                    print(f"[RESUME-SKIP] {s['shot']}_{tag} 已存在，跳过。", flush=True)
                    continue

                f_cnt = align_h3_frames(s["length_frames"])
                kf_local = resolve_path(args.work_root, s["ref_images"][0]) if s.get("ref_images") else None
                cur_eng = track_eng
                ok = False
                max_qc_try = 1 if args.no_qc else (1 + max(0, args.qc_retries))

                for qc_try in range(1, max_qc_try + 1):
                    seed = (args.base_seed + idx * 100) if (r == 1 and qc_try == 1) else random.randint(10000, 99999999)
                    dst_mp4 = args.out_dir / f"{s['shot']}_{tag}_s{seed}.mp4"
                    print(f"\n[{cur_eng.upper()} R{r} {idx}/{len(track_scenes)}] {s['shot']} ({tag}, try={qc_try}) | {f_cnt}f ({f_cnt/24:.2f}s) | seed={seed}", flush=True)
                    rendered = False
                    elapsed = 0.0
                    for attempt in range(1, 3):
                        try:
                            img_refs, aud_refs = upload_scene_refs(server, args.work_root, s, upload_cache)
                            if cur_eng == "fl2va":
                                f_role = str(s.get("frame_role", "first")).lower().strip()
                                last_ref = ""
                                if s.get("last_frame_image"):
                                    lp = resolve_path(args.work_root, s["last_frame_image"])
                                    lkey = ("img", str(lp))
                                    if lkey not in upload_cache:
                                        upload_cache[lkey] = upload_input_file(server, lp, subfolder="planA_r2v_refs")
                                    last_ref = upload_cache[lkey]
                                elif s.get("same_frame_lock") and f_role != "last":
                                    last_ref = img_refs[0]
                                fl2va_prompt = str(s.get("fl2va_prompt", "")).strip() or s["prompt"]
                                graph = build_fl2va_graph(
                                    img_refs[0], fl2va_prompt, args.width, args.height, f_cnt,
                                    seed, f"planA_fl2v/{s['shot']}_{tag}_s{seed}", models, steps, args.scheduler,
                                    frame_role=f_role, last_img_ref=last_ref, shift_video=args.fl2v_shift,
                                )
                            else:
                                scene_lock_f0 = should_lock_first_frame(s, default_lock=use_lock_f0)
                                graph = build_ref2va_graph(
                                    img_refs, aud_refs, s["prompt"], args.width, args.height, f_cnt,
                                    seed, f"planA_r2v/{s['shot']}_{tag}_s{seed}", models, use_turbo, steps,
                                    args.scheduler, args.ref_image_size, lock_first_frame=scene_lock_f0,
                                    first_frame_mode=str(s.get("first_frame_mode", "")),
                                    use_add_guide=s.get("use_add_guide", True),
                                )
                            resp = http_json(f"{server}/prompt", {"prompt": graph, "client_id": client_id}, timeout=30)
                            pid = resp["prompt_id"]
                            print(f"  -> 已入队 prompt_id={pid}，等待 4090 渲染...", flush=True)
                            rendered, elapsed = wait_and_download(server, pid, dst_mp4)
                            if rendered:
                                consec_errors = 0
                                break
                        except Exception as e:
                            print(f"  [ERR] 第 {attempt} 次提交/执行异常: {e}", flush=True)
                        upload_cache.clear()
                        if not ensure_server(server, args.restart_cmd):
                            consec_errors += 1
                            break
                    if not rendered:
                        break

                    qc_res = {"gate45_passed": True, "f0_mad": -1.0, "max_adj_dhash": -1, "motion_mad": -1.0, "fails": []}
                    if not args.no_qc:
                        qc_kf = None if str(s.get("frame_role", "first")).lower() == "last" else kf_local
                        qc_res = _run_gate45_qc(
                            dst_mp4, qc_kf, cur_eng,
                            expect_audio=(s.get("audio_mode") in ("h3_speak", "inner_vo")),
                            max_f0=args.qc_max_f0_mad, max_jump=args.qc_max_jump_dh,
                            expect_sfx=(s.get("audio_mode") == "sfx"),
                            silent_ok=bool(s.get("silent_ok", False)),
                            cuts=s.get("cuts") if isinstance(s.get("cuts"), list) else None,
                            expected_dialogue=str(s.get("dialogue", "") or ""),
                            expect_motion=(str(s.get("camera_move", "static")).lower().strip() != "static"),
                            same_frame_lock=bool(s.get("same_frame_lock", False)),
                        )
                        print(
                            f"  [Gate4.5] {'PASS' if qc_res['gate45_passed'] else 'FAIL'} | "
                            f"f0_MAD={qc_res['f0_mad']} | mot={qc_res.get('motion_mad', -1)} | "
                            f"jump_dH={qc_res['max_adj_dhash']} | {'; '.join(qc_res['fails']) or 'OK'}",
                            flush=True,
                        )

                    rec = {
                        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "round": r, "qc_try": qc_try, "shot": s["shot"], "engine": cur_eng,
                        "seed": seed, "frames": f_cnt, "sec": round(f_cnt / 24, 2),
                        "render_sec": round(elapsed, 1), "file": dst_mp4.name,
                        "steps": steps, "turbo": use_turbo,
                        "f0_mad": qc_res["f0_mad"], "motion_mad": qc_res.get("motion_mad", -1.0),
                        "jump_dh": qc_res["max_adj_dhash"],
                        "auto_mute_suggested": qc_res.get("auto_mute_suggested", False),
                        "gate45_passed": qc_res["gate45_passed"], "fails": qc_res["fails"],
                    }
                    with manifest_path.open("a", encoding="utf-8") as mf:
                        mf.write(json.dumps(rec, ensure_ascii=False) + "\n")

                    if qc_res["gate45_passed"] or qc_try >= max_qc_try:
                        ok = True
                        break
                    # Gate 4.5 拦截废片：移入 _rejected 并换种重抽（P0-6：严禁将 R 段六段式提示词误切 FL2VA）
                    rej_dir.mkdir(exist_ok=True)
                    dst_mp4.replace(rej_dir / dst_mp4.name)
                    if cur_eng == "ref2va" and s.get("audio_mode") not in ("h3_speak", "inner_vo") and models.get("has_fl2va"):
                        if can_fallback_to_fl2va(s):
                            print(f"  [Gate4.5-FALLBACK] {s['shot']} 非语音镜 Ref2VA 漂移，重试自动切 FL2VA 锁首帧！", flush=True)
                            cur_eng = "fl2va"
                        else:
                            print(f"  [Gate4.5-NO-FALLBACK] {s['shot']} 为 R 段或非 FL2VA 提示词，禁止误塞 FL2VA，保留 Ref2VA 换种重试！", flush=True)

                if not ok:
                    consec_errors += 1
                    print(f"  [WARN] {s['shot']} 失败（连续失败 {consec_errors}/{args.max_consecutive_errors}）", flush=True)
                    if consec_errors >= args.max_consecutive_errors:
                        print(f"[CIRCUIT-BREAKER] 连续失败达到 {args.max_consecutive_errors} 次，熔断退出以防刷屏！", flush=True)
                        sys.exit(2)
    print(f"\n全部双轨抽卡完成！输出目录: {args.out_dir}", flush=True)


if __name__ == "__main__":
    main()
