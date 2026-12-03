#!/usr/bin/env python3
"""红果 AI 短剧通用 MiniMax speech-2.8-hd 配音工具（v10.3 最优解版）：
支持 speech-2.8-hd（19 拟声标签 + 停顿 + emotion="auto"）/ speech-2.6-hd（whisper 自动路由）、
单一固化 voice_id 或 timbre_weights 混音、subtitle_enable (word 毫秒级时间戳)、
language_boost="Chinese"、pronunciation_dict 多音字表、44100Hz WAV、voice_modify.timbre 与 seed。
"""
import argparse
import json
import re
import subprocess
import urllib.request
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
API_URL = "https://api.minimaxi.com/v1/t2a_v2"
DEFAULT_KEY_FILE = WORKSPACE_ROOT / ".minimax_api_key"

# 红果高戏感默认复合人设预设（可扩展）
PRESET_CAST = {
    "badao_xianjun": {
        "timbre_weights": [
            {"voice_id": "male-qn-badao-jingpin", "weight": 65},
            {"voice_id": "lengdan_xiongzhang", "weight": 35},
        ],
        "pitch": 0, "default_intensity": 65, "default_speed": 1.02, "default_emotion": "disgusted", "default_timbre": -6,
    },
    "greentea_senior": {
        "timbre_weights": [
            {"voice_id": "Chinese (Mandarin)_Sweet_Lady", "weight": 60},
            {"voice_id": "Arrogant_Miss", "weight": 40},
        ],
        "pitch": 1, "default_intensity": 58, "default_speed": 1.10, "default_emotion": "sad", "default_timbre": 0,
    },
    "lively_heroine": {
        "timbre_weights": [
            {"voice_id": "qiaopi_mengmei", "weight": 55},
            {"voice_id": "Chinese (Mandarin)_Crisp_Girl", "weight": 45},
        ],
        "pitch": 0, "default_intensity": 55, "default_speed": 1.14, "default_emotion": "happy", "default_timbre": 0,
    },
}

SPEECH_28_EMOTIONS = {"auto", "happy", "sad", "angry", "fearful", "disgusted", "surprised", "calm"}
SPEECH_26_ONLY_EMOTIONS = {"whisper", "fluent"}


def load_api_key(key_file: Path = DEFAULT_KEY_FILE) -> str:
    return key_file.read_text(encoding="utf-8").strip()


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)], text=True
    )
    return float(out.strip())


def count_cn_chars(text: str) -> int:
    clean = re.sub(r"<#[^#]+#>|\([a-z0-9_-]+\)", "", text)
    return len(re.findall(r"[\u4e00-\u9fff]", clean))


def synth_minimax(
    text: str, out_wav: Path, *,
    voice_id: str = "", timbre_weights: list[dict] | None = None,
    emotion: str = "auto", speed: float = 1.08, pitch: int = 0,
    intensity: int = 55, vol: float = 1.2, model: str = "speech-2.8-hd",
    voice_modify_timbre: int | None = None,
    subtitle_enable: bool = True, subtitle_type: str = "word",
    language_boost: str | None = "Chinese",
    pronunciation_dict: dict | None = None,
    sample_rate: int = 44100,
    seed: int | None = None,
    api_key: str | None = None,
) -> dict:
    speed = min(max(float(speed), 0.70), 1.16)  # 红果防发赶硬上限 1.16
    use_model = model or "speech-2.8-hd"
    emo = str(emotion or "auto").strip().lower()

    # speech-2.8 不支持 whisper / fluent，自动安全切至 speech-2.6-hd
    if emo in SPEECH_26_ONLY_EMOTIONS and use_model.startswith("speech-2.8"):
        print(f"  [TTS-ROUTE] emotion=`{emo}` 仅 speech-2.6 支持，自动切换模型为 speech-2.6-hd", flush=True)
        use_model = "speech-2.6-hd"

    # 若传了明确单一 voice_id（如 Voice Cloning / Voice Design），优先走单音色，不再叠加 timbre_weights
    use_tw = None if voice_id else timbre_weights
    vs: dict = {
        "voice_id": voice_id if voice_id else "",
        "speed": speed,
        "vol": vol,
        "pitch": int(pitch),
    }
    if emo and emo != "auto":
        vs["emotion"] = emo
    elif use_model.startswith("speech-2.8"):
        # speech-2.8 默认即 auto；显式省略或传 auto 均可，按官方兼容省略最稳妥
        pass

    vm = {
        "intensity": int(intensity),
        "pitch": 0,
        "timbre": int(voice_modify_timbre) if voice_modify_timbre is not None else 0,
    }
    payload: dict = {
        "model": use_model,
        "text": text,
        "stream": False,
        "voice_setting": vs,
        "voice_modify": vm,
        "audio_setting": {"sample_rate": int(sample_rate), "format": "wav", "channel": 1},
    }
    if use_tw:
        payload["timbre_weights"] = use_tw
    if language_boost:
        payload["language_boost"] = language_boost
    if pronunciation_dict and isinstance(pronunciation_dict, dict) and pronunciation_dict.get("tone"):
        payload["pronunciation_dict"] = {"tone": list(pronunciation_dict["tone"])}
    if subtitle_enable:
        payload["subtitle_enable"] = True
        if subtitle_type:
            payload["subtitle_type"] = subtitle_type
    if seed is not None:
        payload["seed"] = int(seed)

    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key or load_api_key()}", "Content-Type": "application/json"},
    )
    res = json.loads(urllib.request.urlopen(req, timeout=45).read().decode("utf-8"))
    if res.get("base_resp", {}).get("status_code") != 0:
        raise RuntimeError(f"MiniMax TTS failed: {res.get('base_resp')}")

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    out_wav.write_bytes(bytes.fromhex(res["data"]["audio"]))

    sub_path_str = ""
    sub_url = str(res.get("data", {}).get("subtitle_file", "") or "").strip()
    if subtitle_enable and sub_url:
        sub_p = out_wav.with_suffix(".sub.json")
        try:
            sub_raw = urllib.request.urlopen(sub_url, timeout=20).read()
            sub_p.write_bytes(sub_raw)
            sub_path_str = str(sub_p)
        except Exception as e:
            print(f"  [WARN] subtitle_file 下载失败（不影响音频）：{e}", flush=True)

    dur = probe_duration(out_wav)
    chars = count_cn_chars(text)
    return {
        "path": str(out_wav),
        "sub_path": sub_path_str,
        "model": use_model,
        "dur_s": round(dur, 2),
        "cn_chars": chars,
        "cps": round(chars / dur, 2) if dur else 0.0,
    }


def main():
    ap = argparse.ArgumentParser(description="MiniMax speech-2.8-hd 单句快速配音 CLI")
    ap.add_argument("--preset", choices=list(PRESET_CAST), required=True)
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--voice-id", default="")
    ap.add_argument("--model", default="speech-2.8-hd")
    ap.add_argument("--emotion", default=None)
    ap.add_argument("--speed", type=float, default=None)
    ap.add_argument("--intensity", type=int, default=None)
    ap.add_argument("--timbre", type=int, default=None)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--no-subtitle", action="store_true")
    args = ap.parse_args()
    p = PRESET_CAST[args.preset]
    info = synth_minimax(
        args.text, args.out,
        voice_id=args.voice_id,
        timbre_weights=None if args.voice_id else p["timbre_weights"],
        pitch=p["pitch"],
        model=args.model,
        emotion=args.emotion or p["default_emotion"],
        speed=args.speed if args.speed is not None else p["default_speed"],
        intensity=args.intensity if args.intensity is not None else p["default_intensity"],
        voice_modify_timbre=args.timbre if args.timbre is not None else p.get("default_timbre", 0),
        subtitle_enable=not args.no_subtitle,
        seed=args.seed,
    )
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    main()
