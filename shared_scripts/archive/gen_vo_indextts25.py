import os
import sys
import json
import subprocess
from pathlib import Path

os.environ["HF_HUB_CACHE"] = r"D:\WorkSpace\Video-Generation\index-tts\checkpoints\hf_cache"

INDEXTTS_ROOT = Path(r"D:\WorkSpace\Video-Generation\index-tts")
os.chdir(INDEXTTS_ROOT)
sys.path.insert(0, str(INDEXTTS_ROOT))

import indextts.utils.model_download as _md
_md._USING_MODELSCOPE = True

from indextts.infer_v2_5 import IndexTTS2

VO_IN = Path(r"D:\WorkSpace\Video-Generation\outputs\planA_audio")
VO_OUT = Path(r"D:\WorkSpace\Video-Generation\outputs\planA_audio_indextts")
VO_OUT.mkdir(parents=True, exist_ok=True)

REF_VILLAIN = str(VO_IN / "VO_V1_trim.wav")  # 自信男声
REF_HEROINE = str(VO_IN / "VO_H1_trim.wav")  # 英气飒姐

# emo_vector order: [happy, angry, sad, afraid, disgusted, melancholic, surprised, calm]
LINES = [
    ("VO_V1", REF_VILLAIN, "十个亿！这只古匣我林少包了——怎么，一个穷酸修复师，也想截胡？",
     [0.20, 0.15, 0.0, 0.0, 0.50, 0.0, 0.0, 0.0], 0.95, 0.92),
    ("VO_H1", REF_HEROINE, "林少，匣里镇着江城百年前的怨煞。钱可以花，封条一撕，神仙也救不了你。",
     [0.0, 0.05, 0.0, 0.0, 0.10, 0.15, 0.0, 0.60], 0.90, 0.94),
    ("VO_V2", REF_VILLAIN, "呵，装神弄鬼吓唬谁呢？给我开！",
     [0.10, 0.55, 0.0, 0.0, 0.45, 0.0, 0.0, 0.0], 1.00, 0.90),
    ("VO_V3", REF_VILLAIN, "啊——！什么鬼东西！滚开！救命啊！",
     [0.0, 0.15, 0.0, 0.90, 0.0, 0.0, 0.45, 0.0], 1.00, 0.88),
    ("VO_V4", REF_VILLAIN, "大、大师饶命！十亿、二十亿我都给，求您收手！",
     [0.0, 0.0, 0.45, 0.80, 0.0, 0.0, 0.0, 0.0], 1.00, 0.92),
    ("VO_H2", REF_HEROINE, "林家的臭钱，我一分不要。",
     [0.0, 0.10, 0.0, 0.0, 0.45, 0.0, 0.0, 0.35], 0.95, 0.95),
    ("VO_H3", REF_HEROINE, "我要的，是你们林家十年前——从谢家老宅偷走的那半块血印。",
     [0.0, 0.25, 0.0, 0.0, 0.15, 0.30, 0.0, 0.30], 0.95, 0.96),
]

def probe_dur(p: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(p)
    ], text=True)
    return float(out.strip())

def trim_wav(src: Path, dst: Path) -> float:
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-i", str(src),
        "-af", "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03,areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03,areverse,aresample=48000,aformat=channel_layouts=stereo",
        str(dst)
    ], check=True)
    return probe_dur(dst)

print(">>> Initializing IndexTTS-2.5 (BF16 on RTX 4060 8GB)...")
tts = IndexTTS2(
    cfg_path="checkpoints/config.yaml",
    model_dir="checkpoints",
    use_bf16=True,
    use_cuda_kernel=False,
    use_deepspeed=False,
    use_qwen_emo=False,
)

results = []
for name, ref, text, emo_vec, alpha, dur_fac in LINES:
    raw_wav = VO_OUT / f"{name}_raw.wav"
    trim_dst = VO_OUT / f"{name}_trim.wav"
    print(f"\n>>> Synthesizing {name} | emo={emo_vec} | dur_factor={dur_fac}")
    tts.infer(
        spk_audio_prompt=ref,
        text=text,
        output_path=str(raw_wav),
        lang="ZH",
        emo_vector=emo_vec,
        emo_alpha=alpha,
        duration_factor=dur_fac,
        verbose=True,
    )
    raw_d = probe_dur(raw_wav)
    trim_d = trim_wav(raw_wav, trim_dst)
    print(f"[OK] {name} | raw={raw_d:.2f}s | trimmed={trim_d:.2f}s")
    results.append({"name": name, "raw_dur": raw_d, "trim_dur": trim_d, "text": text, "emo_vector": emo_vec})

(VO_OUT / "vo_indextts_manifest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nALL DONE: {len(results)}/7 emotional VO clips generated locally with IndexTTS-2.5!")
