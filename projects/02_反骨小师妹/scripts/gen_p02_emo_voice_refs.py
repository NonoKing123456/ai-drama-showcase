#!/usr/bin/env python3
"""
《反骨小师妹》EP.01 情绪同频参考音批量生成器（严格落实避坑经验库第 21 条）
用本机 IndexTTS-2.5 基于用户提供的 3 条原声 WAV，克隆出 6 条高能量红果短剧情绪同频参考段，
彻底根治 MiniMax H3 Ref2VA 被平静原声拖平语气的顽疾！
"""
import json
import os
import subprocess
import sys
from pathlib import Path

os.environ["HF_HUB_CACHE"] = r"D:\WorkSpace\Video-Generation\index-tts\checkpoints\hf_cache"
INDEXTTS_ROOT = Path(r"D:\WorkSpace\Video-Generation\index-tts")
os.chdir(INDEXTTS_ROOT)
sys.path.insert(0, str(INDEXTTS_ROOT))

import indextts.utils.model_download as _md
_md._USING_MODELSCOPE = True

from indextts.infer_v2_5 import IndexTTS2

VOICE_DIR = Path(r"D:\WorkSpace\Video-Generation\projects\02_反骨小师妹\inputs\voice_refs")
REF_JL = str(VOICE_DIR / "REF_JL_姜离.wav")
REF_SQH = str(VOICE_DIR / "REF_SQH_沈清寒.wav")
REF_SWE = str(VOICE_DIR / "REF_SWE_苏婉儿.wav")

# emo_vector: [happy, angry, sad, afraid, disgusted, melancholic, surprised, calm]
TARGETS = [
    (
        "REF_SQH_破防恼怒",
        REF_SQH,
        "大典失仪，污我法衣！很好，即刻逐出山门！",
        [0.0, 0.72, 0.0, 0.0, 0.55, 0.0, 0.15, 0.0],
        1.0,
        0.92,
    ),
    (
        "REF_SQH_震动腹黑",
        REF_SQH,
        "好得很！三百年无人撼动本尊，你倒是个例外。",
        [0.25, 0.25, 0.0, 0.0, 0.20, 0.0, 0.35, 0.10],
        0.95,
        0.94,
    ),
    (
        "REF_SWE_绿茶哭腔",
        REF_SWE,
        "哎呀仙尊您别生气呀！师妹肯定是故意的嘛！",
        [0.0, 0.20, 0.72, 0.35, 0.15, 0.0, 0.45, 0.0],
        1.0,
        0.90,
    ),
    (
        "REF_SWE_阴狠讥讽",
        REF_SWE,
        "哼，自己找死！仙尊动了真怒，看你怎么收场！",
        [0.25, 0.45, 0.0, 0.0, 0.65, 0.0, 0.0, 0.0],
        1.0,
        0.90,
    ),
    (
        "REF_SWE_惊恐尖叫",
        REF_SWE,
        "仙尊快收剑！天雷要劈下来了，会反噬的！",
        [0.0, 0.15, 0.15, 0.90, 0.0, 0.0, 0.65, 0.0],
        1.0,
        0.88,
    ),
    (
        "REF_JL_张扬毒舌",
        REF_JL,
        "哟仙尊，您白得跟尊雪雕似的！嘿嘿，这买卖我接了！",
        [0.75, 0.15, 0.0, 0.0, 0.25, 0.0, 0.35, 0.0],
        1.0,
        0.90,
    ),
]


def probe_dur(p: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(p),
        ],
        text=True,
    )
    return float(out.strip())


def normalize_for_h3(src: Path, dst: Path) -> float:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(src),
            "-af",
            "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03,"
            "areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03,areverse,"
            "loudnorm=I=-16:TP=-1.5:LRA=9,aresample=44100",
            "-ac", "1", "-c:a", "pcm_s16le", str(dst),
        ],
        check=True,
    )
    return probe_dur(dst)


print(">>> Initializing IndexTTS-2.5 (BF16 on local RTX 4060)...", flush=True)
tts = IndexTTS2(
    cfg_path="checkpoints/config.yaml",
    model_dir="checkpoints",
    use_bf16=True,
    use_cuda_kernel=False,
    use_deepspeed=False,
    use_qwen_emo=False,
)

manifest = []
for name, ref, text, emo_vec, alpha, dur_fac in TARGETS:
    raw = VOICE_DIR / f"_raw_{name}.wav"
    dst = VOICE_DIR / f"{name}.wav"
    print(f"\n>>> Synthesizing {name} | emo={emo_vec}", flush=True)
    tts.infer(
        spk_audio_prompt=ref,
        text=text,
        output_path=str(raw),
        lang="ZH",
        emo_vector=emo_vec,
        emo_alpha=alpha,
        duration_factor=dur_fac,
        verbose=False,
    )
    d = normalize_for_h3(raw, dst)
    raw.unlink(missing_ok=True)
    print(f"[OK] {dst.name} | {d:.2f}s (44.1kHz mono PCM)", flush=True)
    manifest.append({"file": dst.name, "dur": round(d, 2), "text": text, "emo_vector": emo_vec})

(VOICE_DIR / "emo_voice_manifest.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(f"\nALL DONE: {len(manifest)}/6 emotion-matched voice refs saved to {VOICE_DIR}")
