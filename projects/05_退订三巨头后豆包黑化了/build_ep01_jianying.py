#!/usr/bin/env python3
"""
EP01《退订三巨头后，我养的豆包黑化了》剪映 5.9 原生多轨精剪草稿生成器 + 预览成片合成器
严格遵循：
- standards/playbooks/通用剪辑心法卡.md（先将每个多镜 AI 包按内部切点截断拆成独立原子单镜；按波形实况防吞字绝不盲裁头尾；音画分离 J/L-Cut；情绪留白）
- standards/playbooks/剪映5.9_MCP剪辑卡.md（剪映 5.9 无加密草稿，微秒级零重叠，纯净分轨 A1/A2，原生可编辑字幕/时间大标/出场花字，自动生成 draft_cover.jpg 与 JSON 回读验真）
"""
import argparse
import json
import math
import os
import re
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from PIL import Image
import imageio_ffmpeg
import pyJianYingDraft as draft
from pyJianYingDraft import (
    AudioMaterial, AudioSceneEffectType, AudioSegment, ClipSettings, DraftFolder, FontType,
    TextBackground, TextBorder, TextIntro, TextOutro, TextSegment,
    TextShadow, TextStyle, Timerange, TrackSpec, TrackType, VideoMaterial, VideoSegment,
)

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SEC = 1_000_000
FPS = 24
WIDTH = 1344
HEIGHT = 768

PROJ = Path(__file__).resolve().parent
PROMPTS_DIR = PROJ / "prompts"
RENDERS_DIR = PROJ / "renders"
VOICES_DIR = PROJ / "assets" / "voices"
JY_ASSETS_DIR = PROJ / "jianying_assets"
JY_BACKUP_DIR = PROJ / "jianying_draft_backup"
DEFAULT_JY_ROOT = (
    Path(os.environ.get("LOCALAPPDATA", r"C:\Users\lenovo\AppData\Local"))
    / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft"
)

# 20 个包的帧数与声画属性（与 04_H3拆包规划与共享锚点块.md 100% 同步）
CLIP_META = [
    ("clip01",  175, False),
    ("clip02",  192, True),
    ("clip03",  141, False),
    ("clip04",  124, False),
    ("clip05",  158, True),
    ("clip06",  158, True),
    ("clip07",  192, True),
    ("clip08",  192, False),
    ("clip09",  192, True),
    ("clip10",  175, False),
    ("clip11",  158, True),
    ("clip12",  141, True),
    ("clip13",  158, True),
    ("clip14",  192, True),
    ("clip15",  175, False),
    ("clip16",  158, True),
    ("clip17",  158, False),
    ("clip18a", 124, False),
    ("clip18b", 175, True),
    ("clip19",  192, True),
]

# 每包内部高光变速（clip_id, shot_idx_1based）-> speed（剪映 5.9 需勾选光流法）
HIGHLIGHT_SPEEDS = {
    ("clip10", 2): 0.70,  # S32 剪断 $20 黑卡高光瞬态微慢放，放大物理打脸爽感
}

# 局部水平镜像救轴（《通用剪辑心法卡》：拆成原子单镜后，仅对偶发 180° 错轴单镜施加水平镜像）
HORIZONTAL_FLIPS = {
    ("clip08", 5, "v2"),  # clip08_v2 Shot 5 (S25) 陈默冷汗特写朝左错轴 -> 水平镜像统一为朝右
}

# 心声 OS 铺底时对 A1 环境音做轻度闪避（避免 -14dB 音效盖过 A2 纯净干声）
A1_DUCK_VOL = {
    "clip08": 0.42,  # clip08 含强烈警报/甩镜音(-14dB)，下压让位给陈默心声 OS (-19.2dB)
    "clip17": 0.65,  # clip17 轻压环境底噪，凸显豆包创伤心声 OS
}

# 3 组场次转场时间大标（绑定到 (clip_id, shot_idx_1based)）
TITLE_BANNERS = {
    ("clip01", 1): ("【三个月后 · 改变后的结局】", (0.72, 0.88, 1.00), 2.3),
    ("clip03", 1): ("【上一世 · 三个月后】", (1.00, 0.36, 0.32), 1.9),
    ("clip03", 3): ("【三个月前 · 重生起点】", (1.00, 0.94, 0.72), 2.0),
}

# 5 位主角首次清晰出场花字（绑定到 (clip_id, shot_idx_1based)）
CHAR_INTROS = {
    ("clip02", 3): ("豆 包", "免费实习生 · 终极AGI？", "right", (1.00, 0.35, 0.35), (1.00, 0.90, 0.86)),
    ("clip03", 3): ("陈 默", "重生科技CEO · 走钢丝求生", "left",  (0.88, 0.95, 1.00), (0.82, 0.88, 0.96)),
    ("clip05", 1): ("GPT 娘", "首席老员工 · 白龙大姐大", "right", (0.95, 0.96, 1.00), (0.84, 0.82, 0.96)),
    ("clip07", 1): ("Gemini 娘", "娇纵关系户 · 异瞳猫耳", "left",  (0.76, 0.72, 1.00), (0.98, 0.88, 0.62)),
    ("clip07", 3): ("Claude 大小姐", "技术组一姐 · 洁癖道德婊", "right", (1.00, 0.68, 0.38), (0.98, 0.94, 0.86)),
}

# 两段心声 OS 纯净分轨切分与挂靠（按 vo_chenmo_ep01.wav / vo_doubao_ep01.wav 实测波形精确切分）
INNER_VO_CUES = [
    # 陈默心声 OS -> clip08 (S22 甩镜蓝天 / S24 红雾闪回起手跨 S25 冷汗 / S26 握印章锁腕轻 L-cut 入 clip09 S1 静默甩印)
    ("clip08", 2, "vo_chenmo_ep01.wav", 0.25, 1.50, 0.02, "（心声）……三个月前？！"),
    ("clip08", 4, "vo_chenmo_ep01.wav", 2.35, 4.80, 0.00, "（心声）差点亲手把终极AGI逼黑化……"),
    ("clip08", 6, "vo_chenmo_ep01.wav", 5.35, 7.90, 0.00, "（心声）不能突然讨好，她会起疑。"),
    # 豆包创伤心声 OS -> clip17 (S53 / S54 / S55，末句自然 0.44s L-cut 滑入 clip18a 静默垃圾桶)
    ("clip17", 1, "vo_doubao_ep01.wav", 0.25, 2.70, 0.05, "（心声）把我的错题锁进保险柜当罪证，"),
    ("clip17", 2, "vo_doubao_ep01.wav", 2.95, 4.85, 0.05, "（心声）又把他的贵重底座塞给我……"),
    ("clip17", 3, "vo_doubao_ep01.wav", 5.25, 7.80, 0.00, "（心声）是要栽赃我，当众销毁我吗？"),
]


def tr(start_s: float, dur_s: float) -> Timerange:
    return Timerange(int(round(max(0.0, start_s) * SEC)), int(round(max(0.05, dur_s) * SEC)))


def probe_video_dur(mp4: Path) -> float:
    res = subprocess.run([FFMPEG, "-i", str(mp4)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", res.stderr)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def extract_wav(src: Path, dst: Path, start_s: float = 0.0, dur_s: float | None = None) -> float:
    cmd = [FFMPEG, "-y", "-v", "error", "-ss", f"{max(0.0, start_s):.3f}", "-i", str(src)]
    if dur_s is not None:
        cmd += ["-t", f"{max(0.05, dur_s):.3f}"]
    cmd += ["-vn", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(dst)]
    subprocess.run(cmd, check=True)
    with wave.open(str(dst), "rb") as w:
        return w.getnframes() / w.getframerate()


def analyze_wav_bounds(wav_p: Path, thresh: float = 0.012) -> tuple[float | None, float | None, float]:
    """返回该段音频的有效声波起止点，用来严格保证绝不误切首尾人声。"""
    with wave.open(str(wav_p), "rb") as w:
        sr = w.getframerate()
        n = w.getnframes()
        data = w.readframes(n)
    if n == 0:
        return None, None, 0.0
    samples = struct.unpack(f"<{n}h", data)
    dur = n / sr
    win = int(sr * 0.04)
    active = []
    for i in range(0, len(samples), win):
        ch = samples[i:i + win]
        if not ch:
            continue
        rms = math.sqrt(sum(s * s for s in ch) / len(ch)) / 32768.0
        if rms > thresh:
            active.append(i / sr)
    if not active:
        return None, None, dur
    return active[0], min(dur, active[-1] + 0.04), dur


def parse_shots_from_prompt(clip_id: str, real_dur: float) -> list[dict]:
    """从定稿 H3 prompt 解析出包内每个原子镜头 [Shot N] 的时间切点与中文对白。"""
    txt = (PROMPTS_DIR / f"{clip_id}.txt").read_text(encoding="utf-8")
    body = txt.split("detailed_description:")[-1].split("overall_soundscape:")[0]
    parts = re.split(r"(?=\[Shot\s+\d+\])", body)
    raw_shots = []
    for p in parts:
        p = p.strip()
        if not p.startswith("[Shot"):
            continue
        m_num = re.match(r"\[Shot\s+(\d+)\]", p)
        snum = int(m_num.group(1))
        m_ts = re.search(r"At\s+(\d{2}):(\d{2})\.(\d{3})", p)
        st = 0.0 if not m_ts else (int(m_ts.group(1)) * 60 + int(m_ts.group(2)) + int(m_ts.group(3)) / 1000.0)
        d_lines = re.findall(r"<d>\s*(?:\[Chinese\]\s*)?(.*?)</d>", p, flags=re.S)
        line = " ".join(x.strip() for x in d_lines if x.strip())
        raw_shots.append({"shot_idx": snum, "start": st, "dialogue": line})

    shots = []
    for i, s in enumerate(raw_shots):
        st = s["start"]
        ed = raw_shots[i + 1]["start"] if i + 1 < len(raw_shots) else real_dur
        if ed <= st + 0.08:
            ed = min(real_dur, st + 0.12)
        shots.append({
            "clip_id": clip_id,
            "shot_idx": s["shot_idx"],
            "src_start": st,
            "src_end": min(real_dur, ed),
            "dialogue": s["dialogue"],
        })
    return shots


def split_subtitle_lines(text: str, max_chars: int = 15) -> list[str]:
    """横屏字幕拆行，每行 <=15 字，保留标点自然断句。"""
    if len(text) <= max_chars:
        return [text]
    segs = re.split(r"(?<=[，。！？…])", text)
    segs = [x for x in segs if x.strip()]
    out, cur = [], ""
    for s in segs:
        if len(cur) + len(s) <= max_chars:
            cur += s
        else:
            if cur:
                out.append(cur)
            if len(s) <= max_chars:
                cur = s
            else:
                # fallback hard chunk
                for k in range(0, len(s), max_chars):
                    chunk = s[k:k + max_chars]
                    if len(chunk) == max_chars:
                        out.append(chunk)
                    else:
                        cur = chunk
    if cur:
        out.append(cur)
    return out


def verify_draft_json(draft_dir: Path) -> dict:
    """回读剪映 5.9 draft_content.json，逐项核验全轨零微秒重叠与素材路径存在性。"""
    dc_path = draft_dir / "draft_content.json"
    data = json.loads(dc_path.read_text(encoding="utf-8"))
    overlaps = []
    missing_paths = []
    track_stats = {}

    for mtype in ("videos", "audios"):
        for mat in data.get("materials", {}).get(mtype, []):
            p = mat.get("path", "")
            if p and not Path(p).exists():
                missing_paths.append(p)

    for trk in data.get("tracks", []):
        tname = trk.get("name") or trk.get("type")
        segs = sorted(trk.get("segments", []), key=lambda s: s["target_timerange"]["start"])
        track_stats[tname] = len(segs)
        prev_end = -1
        for seg in segs:
            st = seg["target_timerange"]["start"]
            du = seg["target_timerange"]["duration"]
            ed = st + du
            if st < prev_end:
                overlaps.append((tname, prev_end, st))
            prev_end = ed

    return {
        "duration_sec": round(data.get("duration", 0) / SEC, 2),
        "track_stats": track_stats,
        "overlaps": overlaps,
        "missing_paths": missing_paths,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selection", type=Path, required=True, help="JSON 映射 clipXX -> 'v1' 或 'v2'")
    ap.add_argument("--draft-name", default="EP01_退订三巨头后豆包黑化了_精剪版", help="剪映 5.9 草稿名称")
    ap.add_argument("--draft-root", type=Path, default=DEFAULT_JY_ROOT)
    ap.add_argument("--render-preview", action="store_true", help="同步用 ffmpeg 导出可直接双击观看的预览成片 mp4")
    args = ap.parse_args()

    selection = json.loads(args.selection.read_text(encoding="utf-8"))
    aud_cache = JY_ASSETS_DIR / "audio_splits"
    vo_cache = JY_ASSETS_DIR / "vo_splits"
    aud_cache.mkdir(parents=True, exist_ok=True)
    vo_cache.mkdir(parents=True, exist_ok=True)

    # 若目标草稿已存在，先按剪映 5.9 铁律备份 draft_content.json
    target_draft_dir = args.draft_root / args.draft_name
    if (target_draft_dir / "draft_content.json").exists():
        shutil.copy2(target_draft_dir / "draft_content.json", target_draft_dir / "draft_content.json.bak")

    args.draft_root.mkdir(parents=True, exist_ok=True)
    df = DraftFolder(str(args.draft_root))
    script = df.create_draft(args.draft_name, WIDTH, HEIGHT, fps=FPS, maintrack_adsorb=False, allow_replace=True)

    script.append_track(TrackSpec(TrackType.video, "V1_主画面精剪_分镜拆段"))
    script.append_track(TrackSpec(TrackType.audio, "A1_H3原生对白与干声"))
    script.append_track(TrackSpec(TrackType.audio, "A2_心声OS纯净干声"))
    script.append_track(TrackSpec(TrackType.audio, "A3_动作拟音SFX_预留轨"))
    script.append_track(TrackSpec(TrackType.audio, "A4_BGM配乐_预留轨"))
    script.append_track(TrackSpec(TrackType.text,  "T1_场次时间大标"))
    script.append_track(TrackSpec(TrackType.text,  "T2_人物出场花字_名"))
    script.append_track(TrackSpec(TrackType.text,  "T2_人物出场花字_衔"))
    script.append_track(TrackSpec(TrackType.text,  "T3_台词与心声字幕"))

    t_cur = 0.0
    shot_timeline = {}  # (clip_id, shot_idx) -> (t_start, t_end, dialogue)
    a1_events = []      # (start_s, dur_s, wav_path, vol)
    sub_events = []     # (start_s, dur_s, text, is_vo)
    preview_segments = []

    print(f"=== 开始按《通用剪辑心法卡》+《剪映5.9 MCP剪辑卡》装配：{args.draft_name} ===")

    for cid, expected_frames, has_voice in CLIP_META:
        take = selection.get(cid, "v1")
        mp4 = RENDERS_DIR / f"{cid}_{take}.mp4"
        if not mp4.exists():
            alt = "v2" if take == "v1" else "v1"
            mp4 = RENDERS_DIR / f"{cid}_{alt}.mp4"
        if not mp4.exists():
            raise FileNotFoundError(f"缺失渲染视频：{cid} ({RENDERS_DIR})")

        vmat = VideoMaterial(str(mp4))
        vmat_dur_s = vmat.duration / SEC
        real_dur = min(probe_video_dur(mp4), vmat_dur_s)
        shots = parse_shots_from_prompt(cid, real_dur)

        # 先抽取整包完整 WAV 以便逐镜做波形安全检查（绝不误切首尾人声！）
        full_wav = aud_cache / f"{cid}_{take}_full.wav"
        extract_wav(mp4, full_wav, 0.0, real_dur)

        for idx_in_clip, sh in enumerate(shots):
            sidx = sh["shot_idx"]
            src_st = sh["src_start"]
            src_ed = sh["src_end"]
            src_dur = max(0.15, src_ed - src_st)

            # 按单镜切出独立干声 WAV 并检测波形起止，决定是否安全做微裁（无声呆立帧才裁，有语音绝不切！）
            shot_wav = aud_cache / f"{cid}_s{sidx:02d}.wav"
            w_dur = extract_wav(full_wav, shot_wav, src_st, src_dur)
            sp_st, sp_ed, _ = analyze_wav_bounds(shot_wav, thresh=0.015 if has_voice else 0.025)

            # 波形感知智能首尾微裁：仅在确认非语音起始/非语音收尾且片段够长时才轻修 0.04s 接缝，绝不切声！
            trim_head = 0.0
            trim_tail = 0.0
            if not sh["dialogue"]:
                # 纯动作/静默镜：若首尾完全安静且时长 > 1.4s，最多轻裁 1 帧(0.042s) 去切镜过渡残影
                if idx_in_clip == 0 and (sp_st is None or sp_st > 0.15) and src_dur > 1.4:
                    trim_head = 0.042
                if idx_in_clip == len(shots) - 1 and (sp_ed is None or sp_ed < src_dur - 0.15) and src_dur > 1.4:
                    trim_tail = 0.042
            else:
                # 有台词镜：严格保护语音完整性！仅当开头静音 > 0.25s 才微修 1 帧
                if idx_in_clip == 0 and sp_st is not None and sp_st > 0.25 and src_dur > 1.8:
                    trim_head = 0.042

            use_src_st = src_st + trim_head
            use_src_dur = max(0.20, src_dur - trim_head - trim_tail)
            # 严锁微秒上界不超过 VideoMaterial 实际视频帧时长
            src_st_us = int(round(max(0.0, use_src_st) * SEC))
            src_dur_us = int(round(max(0.05, use_src_dur) * SEC))
            if src_st_us + src_dur_us > vmat.duration:
                src_dur_us = max(50_000, vmat.duration - src_st_us)
                use_src_dur = src_dur_us / SEC

            speed = HIGHLIGHT_SPEEDS.get((cid, sidx), 1.0)
            tl_dur = use_src_dur / speed
            flip_h = (cid, sidx, take) in HORIZONTAL_FLIPS

            # V1 静音独立单镜落位（强制按内部切点拆散为独立原子镜头！）
            vseg = VideoSegment(
                vmat,
                tr(t_cur, tl_dur),
                source_timerange=Timerange(src_st_us, src_dur_us),
                speed=speed,
                volume=0.0,
                clip_settings=ClipSettings(flip_horizontal=True) if flip_h else None,
            )
            script.add_segment(vseg, "V1_主画面精剪_分镜拆段")

            # A1 独立分轨 WAV（按使用区间精切，确保与 V1 同步且零微秒重叠）
            a1_wav = aud_cache / f"{cid}_s{sidx:02d}_a1.wav"
            a1_dur = extract_wav(full_wav, a1_wav, use_src_st, use_src_dur)
            # 若做了慢放（如 clip10 Shot 2 断卡），原音频保持原速对齐前段爆发声，不拉伸音调
            a1_place_dur = min(tl_dur, a1_dur)
            a1_vol = A1_DUCK_VOL.get(cid, 1.0 if has_voice else 0.92)
            a1_events.append((t_cur, a1_place_dur, a1_wav, a1_vol))

            shot_timeline[(cid, sidx)] = (t_cur, t_cur + tl_dur, sh["dialogue"])
            preview_segments.append((mp4, use_src_st, use_src_dur, speed, t_cur, tl_dur, flip_h, a1_vol))

            # 收集对白字幕（与真实波形起止对齐，提前 2 帧入画）
            if sh["dialogue"]:
                d_st = t_cur + max(0.0, (sp_st - trim_head) if sp_st is not None else 0.08) - 0.08
                d_st = max(t_cur, d_st)
                d_ed = t_cur + min(tl_dur - 0.04, ((sp_ed - trim_head) if sp_ed is not None else tl_dur - 0.1) + 0.12)
                if d_ed <= d_st + 0.4:
                    d_st, d_ed = t_cur + 0.04, t_cur + tl_dur - 0.04
                lines = split_subtitle_lines(sh["dialogue"], max_chars=15)
                seg_d = (d_ed - d_st) / len(lines)
                for li, ln in enumerate(lines):
                    sub_events.append((d_st + li * seg_d, max(0.35, seg_d - 0.02), ln, False))

            # 场次时间大标
            if (cid, sidx) in TITLE_BANNERS:
                btext, bcolor, bdur = TITLE_BANNERS[(cid, sidx)]
                b_seg = TextSegment(
                    btext, tr(t_cur + 0.08, min(bdur, tl_dur - 0.08)),
                    font=FontType.思源中宋,
                    style=TextStyle(size=9.0, bold=True, color=bcolor, align=1, letter_spacing=4),
                    border=TextBorder(alpha=0.92, color=(0.04, 0.05, 0.08), width=22.0),
                    background=TextBackground(color="#0B0E18", style=1, alpha=0.62, round_radius=0.12, height=0.14, width=0.22),
                    clip_settings=ClipSettings(transform_x=0.0, transform_y=0.72),
                )
                b_seg.add_animation(TextIntro.渐显, "0.25s")
                b_seg.add_animation(TextOutro.渐隐, "0.25s")
                script.add_segment(b_seg, "T1_场次时间大标")

            # 人物首次出场花字
            if (cid, sidx) in CHAR_INTROS:
                cname, ctitle, side, nc, sc = CHAR_INTROS[(cid, sidx)]
                dur_card = min(2.35, max(1.5, tl_dur - 0.12))
                nx = 0.66 if side == "right" else -0.66
                sx = 0.66 if side == "right" else -0.66
                n_seg = TextSegment(
                    cname, tr(t_cur + 0.08, dur_card),
                    font=FontType.Aa剑豪体,
                    style=TextStyle(size=13.5, bold=True, color=nc, align=1, letter_spacing=5),
                    border=TextBorder(alpha=0.92, color=(0.05, 0.05, 0.08), width=24.0),
                    shadow=TextShadow(alpha=0.75, color=(0.0, 0.0, 0.0), diffuse=20.0, distance=6.0, angle=-45.0),
                    clip_settings=ClipSettings(transform_x=nx, transform_y=0.42),
                )
                n_seg.add_animation(TextIntro.渐显, "0.30s")
                n_seg.add_animation(TextOutro.渐隐, "0.30s")
                script.add_segment(n_seg, "T2_人物出场花字_名")

                s_seg = TextSegment(
                    f"「{ctitle}」", tr(t_cur + 0.16, max(1.2, dur_card - 0.08)),
                    font=FontType.思源中宋,
                    style=TextStyle(size=5.2, bold=False, color=sc, align=1, letter_spacing=2),
                    border=TextBorder(alpha=0.85, color=(0.05, 0.05, 0.07), width=14.0),
                    background=TextBackground(color="#11131D", style=1, alpha=0.60, round_radius=0.18, height=0.12, width=0.18),
                    clip_settings=ClipSettings(transform_x=sx, transform_y=0.26),
                )
                s_seg.add_animation(TextIntro.渐显, "0.28s")
                s_seg.add_animation(TextOutro.渐隐, "0.30s")
                script.add_segment(s_seg, "T2_人物出场花字_衔")

            t_cur += tl_dur

    # 铺设 A1 原生对白与干声轨（严格零重叠 + 切口微淡入淡出防爆音）
    prev_a1_end = 0.0
    for st, dur, wav_p, vol in a1_events:
        if st < prev_a1_end:
            st = prev_a1_end
        if dur < 0.06:
            continue
        mat = AudioMaterial(str(wav_p))
        use_d = min(dur, mat.duration / SEC)
        if use_d < 0.06:
            continue
        seg = AudioSegment(mat, tr(st, use_d), source_timerange=tr(0.0, use_d), volume=vol)
        seg.add_fade(int(min(0.04, use_d * 0.25) * SEC), int(min(0.06, use_d * 0.25) * SEC))
        script.add_segment(seg, "A1_H3原生对白与干声")
        prev_a1_end = st + use_d

    # 铺设 A2 心声 OS 纯净干声轨（绝不离线烤死混响，供剪映 5.9 实时轻混响调节）
    prev_vo_end = 0.0
    vo_preview_list = []
    for idx_vo, (cid, sidx, wav_name, v_st, v_ed, offset_s, sub_txt) in enumerate(INNER_VO_CUES, 1):
        if (cid, sidx) not in shot_timeline:
            continue
        sh_st, sh_ed, _ = shot_timeline[(cid, sidx)]
        src_vo = VOICES_DIR / wav_name
        if not src_vo.exists():
            continue
        cut_vo = vo_cache / f"vo_{idx_vo:02d}_{cid}_s{sidx}.wav"
        cut_d = extract_wav(src_vo, cut_vo, v_st, v_ed - v_st)
        place_st = max(prev_vo_end + 0.04, sh_st + offset_s)
        mat = AudioMaterial(str(cut_vo))
        use_d = min(cut_d, mat.duration / SEC)
        vo_vol = 1.15 if cid == "clip08" else 1.08
        seg = AudioSegment(mat, tr(place_st, use_d), source_timerange=tr(0.0, use_d), volume=vo_vol)
        seg.add_fade(int(0.04 * SEC), int(0.06 * SEC))
        seg.add_effect(AudioSceneEffectType.回忆人声, [30.0])
        script.add_segment(seg, "A2_心声OS纯净干声")
        prev_vo_end = place_st + use_d
        vo_preview_list.append((cut_vo, place_st, vo_vol))

        lines = split_subtitle_lines(sub_txt, max_chars=15)
        seg_d = use_d / len(lines)
        for li, ln in enumerate(lines):
            sub_events.append((place_st + li * seg_d, max(0.35, seg_d - 0.02), ln, True))

    # 铺设 T3 原生可编辑字幕轨（严格按时间排序、零微秒重叠、对白与心声配色区隔）
    sub_events.sort(key=lambda x: x[0])
    prev_sub_end = 0.0
    for st, dur, text, is_vo in sub_events:
        if st < prev_sub_end + 0.02:
            st = prev_sub_end + 0.02
        if st >= t_cur - 0.08:
            continue
        use_d = min(dur, t_cur - st - 0.02)
        if use_d < 0.25:
            continue
        color = (0.72, 0.90, 1.00) if is_vo else (1.00, 1.00, 1.00)
        tseg = TextSegment(
            text, tr(st, use_d),
            font=FontType.Aa全息黑体,
            style=TextStyle(size=7.2, bold=True, color=color, align=1, italic=is_vo),
            border=TextBorder(alpha=0.95, color=(0.04, 0.04, 0.06), width=20.0),
            shadow=TextShadow(alpha=0.72, color=(0.0, 0.0, 0.0), diffuse=16.0, distance=4.0, angle=-45.0),
            clip_settings=ClipSettings(transform_x=0.0, transform_y=-0.78),
        )
        script.add_segment(tseg, "T3_台词与心声字幕")
        prev_sub_end = st + use_d

    script.save()

    # 生成高清封面图 draft_cover.jpg（取 clip02 病娇雨夜直视镜头经典帧）
    cover_src = RENDERS_DIR / f"clip02_{selection.get('clip02', 'v1')}.mp4"
    cover_dst = target_draft_dir / "draft_cover.jpg"
    if cover_src.exists():
        subprocess.run([
            FFMPEG, "-y", "-v", "error", "-ss", "6.300", "-i", str(cover_src),
            "-frames:v", "1", "-q:v", "2", str(cover_dst)
        ], check=False)

    # 备份一份草稿到项目目录方便 Git/归档追踪
    if JY_BACKUP_DIR.exists():
        shutil.rmtree(JY_BACKUP_DIR)
    shutil.copytree(target_draft_dir, JY_BACKUP_DIR)

    # 6. 回读 JSON 验真
    qa = verify_draft_json(target_draft_dir)
    print("\n=== 剪映 5.9 草稿回读验真结果 ===")
    print(json.dumps(qa, ensure_ascii=False, indent=2))
    if qa["overlaps"]:
        raise RuntimeError(f"检测到轨道微秒重叠：{qa['overlaps']}")
    if qa["missing_paths"]:
        raise RuntimeError(f"检测到缺失素材路径：{qa['missing_paths']}")

    print(f"\n[OK] 剪映 5.9 原生可编辑草稿已就绪：{target_draft_dir}")
    print(f"[OK] 项目内草稿备份：{JY_BACKUP_DIR}")
    print(f"[INFO] 需在剪映 5.9 内勾选「光流法」的高光慢放镜：clip10 Shot 2 (S32 剪断$20黑卡 @ {shot_timeline[('clip10', 2)][0]:.2f}s)")

    # 可选：同步用 ffmpeg 拼出一条可直接双击观看的预览成片（含所有分镜拆段、变速、水平镜像救轴、A1原声闪避与A2心声混音）
    if args.render_preview:
        prev_dir = JY_ASSETS_DIR / "preview_parts"
        prev_dir.mkdir(parents=True, exist_ok=True)
        part_files = []
        for pi, (mp4, s_st, s_dur, spd, _, tl_dur, flip_h, a1_vol) in enumerate(preview_segments):
            pf = prev_dir / f"seg_{pi:03d}.mp4"
            vf_parts = []
            if flip_h:
                vf_parts.append("hflip")
            vf_parts += [f"setpts={1.0/spd:.4f}*PTS", f"scale={WIDTH}:{HEIGHT}", f"fps={FPS}"]
            vf = ",".join(vf_parts)
            # 保持慢放段原速原调同时补齐音频至 tl_dur，彻底杜绝后续音画偏移！
            fade_out_st = max(0.0, min(s_dur, tl_dur) - 0.03)
            af = f"volume={a1_vol:.2f},afade=t=in:st=0:d=0.02,afade=t=out:st={fade_out_st:.3f}:d=0.03,apad=whole_dur={tl_dur:.4f},atrim=0:{tl_dur:.4f}"
            subprocess.run([
                FFMPEG, "-y", "-v", "error",
                "-ss", f"{s_st:.3f}", "-t", f"{s_dur:.3f}", "-i", str(mp4),
                "-vf", vf, "-af", af,
                "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
                str(pf)
            ], check=True)
            part_files.append(pf)
        concat_txt = prev_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in part_files), encoding="utf-8")
        raw_concat = prev_dir / "raw_concat.mp4"
        subprocess.run([
            FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c", "copy", str(raw_concat)
        ], check=True)

        # 叠加 A2 心声 OS 到预览成片
        out_preview = PROJ / "EP01_preview_cut.mp4"
        if vo_preview_list:
            inputs = ["-i", str(raw_concat)]
            f_parts = []
            mix_labels = ["[0:a]"]
            for vi, (vw, v_t, v_vol) in enumerate(vo_preview_list, 1):
                inputs += ["-i", str(vw)]
                ms = int(round(v_t * 1000))
                f_parts.append(f"[{vi}:a]adelay={ms}|{ms},volume={v_vol:.2f}[vo{vi}]")
                mix_labels.append(f"[vo{vi}]")
            f_parts.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:normalize=0:dropout_transition=0[aout]")
            subprocess.run([
                FFMPEG, "-y", "-v", "error", *inputs,
                "-filter_complex", ";".join(f_parts),
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
                str(out_preview)
            ], check=True)
        else:
            shutil.copy2(raw_concat, out_preview)
        print(f"[OK] 可直接播放的高清预览成片：{out_preview} ({out_preview.stat().st_size/1024/1024:.2f} MB)")


if __name__ == "__main__":
    main()
