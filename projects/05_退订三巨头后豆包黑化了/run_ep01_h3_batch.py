#!/usr/bin/env python3
"""
EP01 全量 20 包 × 2 抽卡（共 40 片）MiniMax H3 (Ref2VA Turbo 8步) 云端 4090 批跑器：
1. 一次性 SFTP 上传全部去重素材（5 空镜 + 5 单人裁剪图 + 3 道具 + 5 WAV）到 /root/ComfyUI/input/
2. 重置远端 7 小时兜底关机看门狗（避免旧 4h 看门狗在 40 片跑到一半时提前关机）
3. 对每个包使用同一份最新定稿提示词，以两个不同随机种子各抽 1 张卡（clipXX_v1.mp4 / clipXX_v2.mp4），支持断点续跑与单卡失败重试
4. 无论成功还是异常，finally 强制执行 AutoDL 硬关机 (sync; /usr/bin/shutdown -h now) 严守算力止损！
"""
import argparse
import json
import sys
import time
from pathlib import Path
import paramiko

import os

HOST = os.environ.get("AUTODL_SSH_HOST", "connect.nmb1.seetacloud.com")
PORT = int(os.environ.get("AUTODL_SSH_PORT", "28633"))
USER = os.environ.get("AUTODL_SSH_USER", "root")
PW = os.environ.get("AUTODL_SSH_PASSWORD", "")

PROJ = Path(__file__).resolve().parent
PROMPTS_DIR = PROJ / "prompts"
RENDERS_DIR = PROJ / "renders"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)

SCENES = PROJ / "assets" / "scenes"
CHARS = PROJ / "assets" / "characters" / "h3_crops"
PROPS = PROJ / "assets" / "props"
VOICES = PROJ / "assets" / "voices"

ASSET_MAP = {
    "rooftop":    SCENES / "scene_rooftop_rain_night.png",
    "apocalypse": SCENES / "scene_city_apocalypse_red.png",
    "office_0":   SCENES / "scene_ceo_office_0deg.png",
    "office_180": SCENES / "scene_ceo_office_180deg.png",
    "office_90":  SCENES / "scene_ceo_office_90deg.png",
    "chenmo":     CHARS / "char_chenmo_front.png",
    "doubao":     CHARS / "char_doubao_front.png",
    "gpt":        CHARS / "char_gpt_front.png",
    "claude":     CHARS / "char_claude_front.png",
    "gemini":     CHARS / "char_gemini_front.png",
    "prop_stamp": PROPS / "prop_stamp_delete.png",
    "prop_card":  PROPS / "prop_black_card_20.png",
    "prop_cooler": PROPS / "prop_wireless_cooler.png",
    "v_doubao":   VOICES / "voice_doubao.wav",
    "v_chenmo":   VOICES / "voice_chenmo.wav",
    "v_gpt":      VOICES / "voice_gpt.wav",
    "v_claude":   VOICES / "voice_claude.wav",
    "v_gemini":   VOICES / "voice_gemini.wav",
}

# 严格对齐 04_H3拆包规划与共享锚点块.md（顺序：空镜 -> 角色 -> 道具）
JOBS = [
    ("clip01",  175, ["rooftop", "gpt", "claude", "gemini", "chenmo", "doubao"], []),
    ("clip02",  192, ["rooftop", "doubao", "chenmo"], ["v_doubao"]),
    ("clip03",  141, ["apocalypse", "office_0", "doubao", "chenmo"], []),
    ("clip04",  124, ["office_90", "chenmo", "doubao", "gpt", "prop_stamp"], []),
    ("clip05",  158, ["office_180", "gpt"], ["v_gpt"]),
    ("clip06",  158, ["office_90", "doubao"], ["v_doubao"]),
    ("clip07",  192, ["office_180", "gemini", "claude"], ["v_gemini", "v_claude"]),
    ("clip08",  192, ["office_90", "apocalypse", "doubao", "chenmo", "prop_stamp"], []),
    ("clip09",  192, ["office_180", "chenmo", "doubao", "gpt", "prop_stamp"], ["v_gpt"]),
    ("clip10",  175, ["office_90", "chenmo", "gpt", "prop_card"], []),
    ("clip11",  158, ["office_90", "gpt", "chenmo"], ["v_gpt", "v_chenmo"]),
    ("clip12",  141, ["office_90", "claude", "chenmo"], ["v_claude", "v_chenmo"]),
    ("clip13",  158, ["office_180", "gemini", "chenmo", "gpt", "claude"], ["v_gemini", "v_chenmo"]),
    ("clip14",  192, ["office_180", "office_90", "chenmo", "doubao"], ["v_chenmo", "v_doubao"]),
    ("clip15",  175, ["office_90", "chenmo", "doubao"], []),
    ("clip16",  158, ["office_90", "office_0", "chenmo", "doubao", "prop_cooler"], ["v_chenmo"]),
    ("clip17",  158, ["office_90", "doubao", "prop_cooler", "prop_card"], []),
    ("clip18a", 124, ["office_90", "doubao", "prop_cooler"], []),
    ("clip18b", 175, ["office_90", "office_0", "doubao", "chenmo"], ["v_doubao"]),
    ("clip19",  192, ["office_90", "chenmo", "doubao", "prop_cooler"], ["v_chenmo"]),
]

REMOTE_PREFIX = "ep05_"
WIDTH = 1344
HEIGHT = 768
STEPS = 8
TURBO_LORA = "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors"
TAKE_BASE_SEEDS = [606100, 777200]


def build_graph(img_names, aud_names, prompt_text, length, seed, out_prefix):
    g = {
        "2": {"class_type": "UNETLoader", "inputs": {"unet_name": "minimax_h3_ref2va_pruned_fp8_scaled.safetensors", "weight_dtype": "default"}},
        "61": {"class_type": "MiniMaxH3SigmaShift", "inputs": {"model": ["2", 0], "shift_video": 12.0, "shift_audio": 3.0}},
        "62": {"class_type": "MiniMaxH3TurboLoRA", "inputs": {"model": ["61", 0], "lora_name": TURBO_LORA, "strength": 1.0, "low_vram": True}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "type": "minimax", "device": "default"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_video_vae_fp16.safetensors"}},
        "5": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"}},
    }
    h3_inputs = {
        "clip": ["3", 0],
        "vae": ["4", 0],
        "audio_vae": ["5", 0],
        "prompt": prompt_text,
        "width": WIDTH,
        "height": HEIGHT,
        "length": length,
        "ref_image_size": "match",
    }
    for i, rname in enumerate(img_names):
        nid = str(20 + i)
        g[nid] = {"class_type": "LoadImage", "inputs": {"image": rname}}
        h3_inputs[f"ref_images.ref_image_{i}"] = [nid, 0]
    for i, aname in enumerate(aud_names):
        nid = str(40 + i)
        g[nid] = {"class_type": "LoadAudio", "inputs": {"audio": aname}}
        h3_inputs[f"ref_audios.ref_audio_{i}"] = [nid, 0]

    g["7"] = {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": h3_inputs}
    g["8"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}}
    g["9"] = {"class_type": "BasicGuider", "inputs": {"model": ["62", 0], "conditioning": ["7", 0]}}
    g["10"] = {"class_type": "MiniMaxH3TurboSampler", "inputs": {}}
    g["11"] = {"class_type": "BasicScheduler", "inputs": {"model": ["62", 0], "scheduler": "simple", "steps": STEPS, "denoise": 1.0}}
    g["12"] = {
        "class_type": "SamplerCustomAdvanced",
        "inputs": {"noise": ["8", 0], "guider": ["9", 0], "sampler": ["10", 0], "sigmas": ["11", 0], "latent_image": ["7", 1]},
    }
    g["13"] = {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["4", 0]}}
    g["14"] = {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["12", 0], "vae": ["5", 0]}}
    g["15"] = {"class_type": "CreateVideo", "inputs": {"images": ["13", 0], "audio": ["14", 0], "fps": 24}}
    g["16"] = {"class_type": "SaveVideo", "inputs": {"video": ["15", 0], "filename_prefix": out_prefix, "format": "mp4", "codec": "h264"}}
    return g


def ssh_exec(ssh, cmd):
    _, out, err = ssh.exec_command(cmd)
    return out.read().decode("utf-8", "ignore"), err.read().decode("utf-8", "ignore")


def remote_curl_json(ssh, url, payload=None):
    if payload is not None:
        raw = json.dumps(payload, ensure_ascii=False)
        sftp = ssh.open_sftp()
        with sftp.open("/tmp/h3_payload.json", "w") as f:
            f.write(raw)
        sftp.close()
        out, _ = ssh_exec(ssh, f"curl -s -X POST -H 'Content-Type: application/json' --data-binary @/tmp/h3_payload.json '{url}'")
    else:
        out, _ = ssh_exec(ssh, f"curl -s '{url}'")
    return json.loads(out)


def submit_and_fetch(ssh, sftp, graph, local_out, label):
    t0 = time.time()
    res = remote_curl_json(ssh, "http://127.0.0.1:6006/prompt", {"prompt": graph})
    pid = res.get("prompt_id")
    if not pid:
        raise RuntimeError(f"提交被拒: {json.dumps(res, ensure_ascii=False)[:400]}")

    vinfo = None
    while True:
        time.sleep(8)
        hist = remote_curl_json(ssh, f"http://127.0.0.1:6006/history/{pid}")
        if pid in hist:
            entry = hist[pid]
            st = entry.get("status", {})
            if st.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI 报错: {json.dumps(st, ensure_ascii=False)[:400]}")
            outs = entry.get("outputs", {})
            for no in outs.values():
                for k in ("videos", "images", "gifs"):
                    for f in no.get(k, []):
                        if str(f.get("filename", "")).lower().endswith((".mp4", ".webm", ".mkv")):
                            vinfo = f
                            break
            break
        if time.time() - t0 > 1800:
            raise TimeoutError(f"{label} 超时 30 分钟")

    if not vinfo:
        raise RuntimeError(f"{label} 完成但未找到 mp4 输出")

    sub = vinfo.get("subfolder", "")
    rpath = f"/root/ComfyUI/output/{sub}/{vinfo['filename']}" if sub else f"/root/ComfyUI/output/{vinfo['filename']}"
    tmp_out = local_out.with_suffix(".tmp.mp4")
    sftp.get(rpath, str(tmp_out))
    if local_out.exists():
        local_out.unlink()
    tmp_out.rename(local_out)
    return time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--takes", type=int, default=2, help="每包抽卡数（默认 2）")
    ap.add_argument("--no-shutdown", action="store_true", help="调试用：跑完不关机")
    args = ap.parse_args()

    for k, p in ASSET_MAP.items():
        if not p.exists():
            sys.exit(f"[FAIL] 缺少本地素材: {k} -> {p}")
    for name, _, _, _ in JOBS:
        pf = PROMPTS_DIR / f"{name}.txt"
        if not pf.exists():
            sys.exit(f"[FAIL] 缺少提示词文件: {pf}")

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    print(f"[SSH] 连接 {USER}@{HOST}:{PORT}...", flush=True)
    ssh.connect(HOST, port=PORT, username=USER, password=PW, timeout=30)
    ssh.get_transport().set_keepalive(30)

    try:
        # 1. 清理旧看门狗并重设 7 小时（25200s）兜底自动关机看门狗（40片 Turbo 8步约 3.5 小时）
        ssh_exec(ssh, "pkill -f 'sleep 14400' 2>/dev/null; pkill -f 'sleep 25200' 2>/dev/null; setsid bash -c 'sleep 25200; sync; /usr/bin/shutdown -h now' >/tmp/ep05_watchdog.log 2>&1 < /dev/null &")
        # 清空可能残留的旧任务
        ssh_exec(ssh, "curl -s -X POST http://127.0.0.1:6006/interrupt >/dev/null 2>&1; curl -s -X POST -H 'Content-Type: application/json' -d '{\"clear\":true}' http://127.0.0.1:6006/queue >/dev/null 2>&1")
        time.sleep(2)

        # 2. 确认 ComfyUI 在 6006 运行
        out, _ = ssh_exec(ssh, "curl -s http://127.0.0.1:6006/system_stats")
        if not out.strip().startswith("{"):
            print("[COMFY] 启动 ComfyUI...", flush=True)
            ssh_exec(ssh, "cd /root/ComfyUI && nohup /root/miniconda3/bin/python main.py --listen 127.0.0.1 --port 6006 --lowvram --async-offload > /root/comfy_run.log 2>&1 < /dev/null &")
            for _ in range(30):
                time.sleep(2)
                out, _ = ssh_exec(ssh, "curl -s http://127.0.0.1:6006/system_stats")
                if out.strip().startswith("{"):
                    break
            else:
                raise RuntimeError("ComfyUI 启动超时")
        print("[COMFY] 6006 已就绪！(已重设 7h 远端兜底看门狗)", flush=True)

        # 3. 上传全部 18 个去重素材到 /root/ComfyUI/input/
        sftp = ssh.open_sftp()
        remote_input = "/root/ComfyUI/input"
        existing_in = set(sftp.listdir(remote_input))
        uploaded = 0
        for k, lp in ASSET_MAP.items():
            rname = f"{REMOTE_PREFIX}{lp.name}"
            if rname not in existing_in:
                sftp.put(str(lp), f"{remote_input}/{rname}")
                uploaded += 1
        print(f"[UPLOAD] 素材就绪（本次新上传 {uploaded} 个，共 {len(ASSET_MAP)} 个）", flush=True)

        # 4. 逐包双卡提交并实时拉回本地（先跑完每包的 v1 & v2，或按包连续抽两卡）
        total_tasks = len(JOBS) * args.takes
        done_num = 0
        ok_count = 0
        failed = []
        t_all = time.time()

        for idx, (clip_name, frames, ref_keys, aud_keys) in enumerate(JOBS, 1):
            prompt_text = (PROMPTS_DIR / f"{clip_name}.txt").read_text(encoding="utf-8").strip()
            img_rnames = [f"{REMOTE_PREFIX}{ASSET_MAP[k].name}" for k in ref_keys]
            aud_rnames = [f"{REMOTE_PREFIX}{ASSET_MAP[k].name}" for k in aud_keys]

            for take in range(1, args.takes + 1):
                done_num += 1
                tag = f"{clip_name}_v{take}"
                local_out = RENDERS_DIR / f"{tag}.mp4"
                if local_out.exists() and local_out.stat().st_size > 200_000:
                    print(f"[{done_num:02d}/{total_tasks}] {tag}.mp4 已存在本地，跳过", flush=True)
                    ok_count += 1
                    continue

                base_seed = TAKE_BASE_SEEDS[take - 1] if take <= len(TAKE_BASE_SEEDS) else (800000 + take * 50000)
                seed = base_seed + idx * 137
                graph = build_graph(img_rnames, aud_rnames, prompt_text, frames, seed, f"ep05_{tag}")
                print(f"[{done_num:02d}/{total_tasks}] 提交 {tag} ({frames}f/{frames/24:.2f}s, seed={seed}, {len(img_rnames)}图, {len(aud_rnames)}音)...", flush=True)

                success = False
                last_err = None
                for attempt in range(1, 3):
                    try:
                        dt = submit_and_fetch(ssh, sftp, graph, local_out, tag)
                        ok_count += 1
                        print(f"[{done_num:02d}/{total_tasks}] [OK] {tag}.mp4 ({local_out.stat().st_size/1024/1024:.2f} MB, {dt:.1f}s)", flush=True)
                        success = True
                        break
                    except Exception as e:
                        last_err = str(e)
                        print(f"[{done_num:02d}/{total_tasks}] [RETRY {attempt}/2] {tag} 异常: {e}", flush=True)
                        time.sleep(5)
                if not success:
                    failed.append((tag, last_err))
                    print(f"[{done_num:02d}/{total_tasks}] [ERR] {tag} 最终失败: {last_err}", flush=True)
                    if done_num == 1:
                        print("[ABORT] 首片即报错，立即中止并触发硬关机止损！", flush=True)
                        break
            if failed and done_num == 1:
                break

        sftp.close()
        print(f"\n=== 双卡批跑汇总：成功 {ok_count}/{total_tasks}，失败 {len(failed)}，总耗时 {(time.time()-t_all)/60:.1f} 分钟 ===", flush=True)
        if failed:
            print("失败清单：", failed, flush=True)
    finally:
        if not args.no_shutdown:
            print("\n[SHUTDOWN] 正在执行 AutoDL 硬关机释放（sync; /usr/bin/shutdown -h now）...", flush=True)
            try:
                ssh.exec_command("sync; nohup /usr/bin/shutdown -h now >/dev/null 2>&1 < /dev/null &")
                time.sleep(3)
            except Exception as e:
                print(f"[SHUTDOWN NOTE] {e}", flush=True)
        ssh.close()
        print("[SHUTDOWN] 已关闭 SSH！", flush=True)


if __name__ == "__main__":
    main()
