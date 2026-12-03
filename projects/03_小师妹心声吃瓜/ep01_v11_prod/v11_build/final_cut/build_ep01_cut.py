#!/usr/bin/env python3
"""EP01 v11 剪辑与四层音轨混音总装脚本（Hat4B 模块化复用版）

用法：
    python build_ep01_cut.py                    # 生成成片 MP4 + SRT + manifest + 剪映 5.9 多轨草稿
    python build_ep01_cut.py --no-jianying      # 仅生成 MP4 + SRT + manifest

替换 G06 时：只需修改下方 PACK_CONFIG 中 gid == "G06" 的 "rel_mp4"（及可选 trim），重新运行即可一键重导出。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
import numpy as np

# ==============================================================================
# 1. 路径配置
# ==============================================================================
SCRIPT_DIR = Path(__file__).resolve().parent
BUILD_DIR = SCRIPT_DIR.parent
VIDEO_ROOT = BUILD_DIR / "videos"
SEG_CARDS_DIR = BUILD_DIR / "seg_cards"
VO_CLIPS_DIR = BUILD_DIR / "inner_vo_dub" / "clips"
BGM_PATH = Path(
    r"D:\WorkSpace\Video-Generation\assets\hongguo_pack\02_烂大街洗脑配乐_ViralBGM\沙雕日常_Fluffing_a_Duck.mp3"
)

OUT_DIR = SCRIPT_DIR
WORK_DIR = OUT_DIR / "_work"
OUT_MP4 = OUT_DIR / "EP01_v11_cut_v3.mp4"
OUT_SRT = OUT_DIR / "EP01_v11_subtitles.srt"
OUT_MANIFEST = OUT_DIR / "cut_manifest_v11.json"

# 预混有效语音目标基准（LUFS）：保持剪映线性音量系数落在舒适区间 [0.55, 2.0]，终混再整体 linear loudnorm 至 -14 LUFS
TARGET_SPEECH_LUFS = -18.0
FOLEY_GAIN_DB = -3.0
BGM_GAIN_DB = -22.0

JY_DRAFT_ROOT = (
    Path(os.environ.get("LOCALAPPDATA", r"C:\Users\fangy\AppData\Local"))
    / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft"
)
JY_DRAFT_NAME = "EP01_小师妹心声吃瓜_v11初剪_v3"

# ==============================================================================
# 2. 22 包选片、微裁与心声贴片总表（改 G06 路径即可一键替换重导出）
#    native_role: "dialogue" = 有原生开口人声（做轻响度规范化）
#                 "foley"    = 纯动作/环境干声（不做 loudnorm 避免拉爆底噪）
#                 "muted"    = 原轨静音
# ==============================================================================
PACK_CONFIG: list[dict] = [
    {
        "gid": "G01", "rel_mp4": "r3/EP01_G01.mp4",
        "trim": (0.0, None), "mute_native_audio": False, "native_role": "dialogue",
        "vo_cues": [], "note": "开篇强钩子，原轨干净对白",
    },
    {
        "gid": "G02", "rel_mp4": "r2/EP01_G02.mp4",
        "trim": (0.0, None), "mute_native_audio": False, "native_role": "foley",
        "vo_cues": [], "note": "转场动作镜，保留原轨干声",
    },
    {
        "gid": "G03", "rel_mp4": "r1/EP01_G03.mp4",
        "trim": (0.0, None), "mute_native_audio": False, "native_role": "dialogue",
        "speech_window": (0.0, 4.80),
        "native_af": "afade=t=out:st=4.77:d=0.03,volume=enable='gte(t,4.80)':volume=0",
        "vo_cues": [
            {"wav": "01_G03_S09.wav", "shot": "S09", "offset": 4.92, "atempo": 1.00, "text": "完了，洁癖师尊要把我片成烤鸭！"},
        ],
        "note": "前段0-4.80s保留姜离开口台词，4.80s-end静音裁掉H3原生S09心声(30ms平滑淡出)，4.92s贴入即梦01_G03_S09.wav",
    },
    {
        "gid": "G04", "rel_mp4": "r1/EP01_G04.mp4",
        "trim": (0.45, None), "mute_native_audio": False, "native_role": "dialogue",
        "vo_cues": [], "note": "去起手0.45s呆立帧",
    },
    {
        "gid": "G05", "rel_mp4": "r1/EP01_G05.mp4",
        "trim": (0.0, None), "mute_native_audio": False, "native_role": "dialogue",
        "vo_cues": [], "note": "白莲师姐送灵石原轨对白",
    },
    {
        # >>> 后续 G06 重抽完成后，仅需修改此行 rel_mp4（及可选 trim）再重跑脚本 <<<
        "gid": "G06", "rel_mp4": "r1/EP01_G06.mp4",
        "trim": (0.0, None), "mute_native_audio": False, "native_role": "dialogue",
        "vo_cues": [], "note": "[占位] 暂用 r1/EP01_G06.mp4，待重抽完一键替换",
    },
    {
        "gid": "G07", "rel_mp4": "r1/EP01_G07.mp4",
        "trim": (0.0, None), "mute_native_audio": False, "native_role": "dialogue",
        "vo_cues": [], "note": "姜离辩解原轨对白",
    },
    {
        "gid": "G08", "rel_mp4": "r1/EP01_G08.mp4",
        "trim": (0.0, None), "mute_native_audio": True, "native_role": "muted",
        "vo_cues": [
            {"wav": "02_G08_S20.wav", "shot": "S20", "offset": 0.05, "atempo": 1.10, "text": "哇，师尊睫毛能荡秋千！"},
            {"wav": "03_G08_S21.wav", "shot": "S21", "offset": 2.45, "atempo": 1.10, "text": "这细腰冷脸，绝世冰雕啊！"},
        ],
        "note": "静音原轨，贴S20/S21即梦心声（1.10x适配5.167s）",
    },
    {
        "gid": "G09", "rel_mp4": "r1/EP01_G09.mp4",
        "trim": (0.0, None), "mute_native_audio": False, "native_role": "foley",
        "vo_cues": [
            {"wav": "04_G09_S22.wav", "shot": "S22", "offset": 0.15, "atempo": 1.00, "text": "穿进这本虐文真要命！"},
            {"wav": "05_G09_S23.wav", "shot": "S23", "offset": 2.55, "atempo": 1.00, "text": "我只想拿攒的三百灵石，"},
        ],
        "note": "保留原轨纯干声，贴S22/S23即梦心声",
    },
    {
        "gid": "G10", "rel_mp4": "r2/EP01_G10.mp4",
        "trim": (0.0, None), "mute_native_audio": True, "native_role": "muted",
        "vo_cues": [
            {"wav": "06_G10_S24.wav", "shot": "S24", "offset": 0.10, "atempo": 1.00, "text": "下山开脆皮烤鸭店！"},
            {"wav": "07_G10_S25.wav", "shot": "S25", "offset": 2.00, "atempo": 1.03, "text": "可惜半个月后，白莲师姐会盗走千年冰髓，"},
        ],
        "note": "静音原轨，贴S24/S25即梦心声（S25提前0.08s预告式切入+1.03x）",
    },
    {
        "gid": "G11", "rel_mp4": "r1/EP01_G11.mp4",
        "trim": (0.0, None), "mute_native_audio": True, "native_role": "muted",
        "vo_cues": [
            {"wav": "08_G11_S26.wav", "shot": "S26", "offset": 0.15, "atempo": 1.00, "text": "连夜跟魔教少主私奔，"},
            {"wav": "09_G11_S27.wav", "shot": "S27", "offset": 2.40, "atempo": 1.00, "text": "把师尊卖去魔教当人形冰块炉鼎！"},
        ],
        "note": "全段静音原轨，统一贴入即梦08_G11_S26.wav与09_G11_S27.wav心声",
    },
    {
        "gid": "G12", "rel_mp4": "r3/EP01_G12.mp4",
        "trim": (0.0, None), "mute_native_audio": False, "native_role": "foley",
        "native_af": "volume=enable='between(t,3.5,4.2)':volume=0.25",
        "vo_cues": [
            {"wav": "10_G12_S29.wav", "shot": "S29", "offset": 2.05, "atempo": 1.08, "text": "嘶，铁牌烫手，刚从暖手炉掏的吧？"},
            {"wav": "11_G12_S30.wav", "shot": "S30", "offset": 5.15, "atempo": 1.08, "text": "还沾新朱砂，栽赃不晾凉，差评！"},
        ],
        "note": "保留原轨纯干声并轻压3.5-4.2s抽气(-12dB)，贴S29/S30即梦心声",
    },
    {
        "gid": "G13", "rel_mp4": "r1/EP01_G13.mp4",
        "trim": (0.40, 5.00), "mute_native_audio": False, "native_role": "dialogue",
        "vo_cues": [], "note": "精裁[0.40, 5.00]去头尾僵直",
    },
    {
        "gid": "G14", "rel_mp4": "r1/EP01_G14.mp4",
        "trim": (0.40, 4.00), "mute_native_audio": False, "native_role": "dialogue",
        "vo_cues": [], "note": "精裁[0.40, 4.00]去头尾僵直",
    },
    {
        "gid": "G15", "rel_mp4": "r3/EP01_G15.mp4",
        "trim": (0.0, None), "mute_native_audio": False, "native_role": "dialogue",
        "vo_cues": [], "note": "白莲狡辩原轨对白",
    },
    {
        "gid": "G16", "rel_mp4": "r1/EP01_G16.mp4",
        "trim": (0.40, None), "mute_native_audio": False, "native_role": "dialogue",
        "vo_cues": [], "note": "精裁[0.40, end]去起手僵直",
    },
    {
        "gid": "G17", "rel_mp4": "r2/EP01_G17.mp4",
        "trim": (0.0, None), "mute_native_audio": True, "native_role": "muted",
        "vo_cues": [
            {"wav": "12_G17_S40.wav", "shot": "S40", "offset": 0.10, "atempo": 1.00, "text": "白莲溜啦！快给三百灵石开烤鸭店，"},
            {"wav": "13_G17_S41.wav", "shot": "S41", "offset": 3.30, "atempo": 1.00, "text": "少只鸭腿都不干！"},
        ],
        "note": "静音原轨，贴S40/S41即梦心声",
    },
    {
        "gid": "G18", "rel_mp4": "r1/EP01_G18.mp4",
        "trim": (0.30, None), "mute_native_audio": False, "native_role": "dialogue",
        "vo_cues": [], "note": "精裁[0.30, end]去起手僵直",
    },
    {
        "gid": "G19", "rel_mp4": "r1/EP01_G19.mp4",
        "trim": (0.0, None), "mute_native_audio": False, "native_role": "dialogue",
        "vo_cues": [], "note": "姜离委屈谢恩原轨对白",
    },
    {
        "gid": "G20", "rel_mp4": "r2/EP01_G20.mp4",
        "trim": (0.0, None), "mute_native_audio": True, "native_role": "muted",
        "vo_cues": [
            {"wav": "14_G20_S46.wav", "shot": "S46", "offset": 0.02, "atempo": 1.12, "text": "扣钱还抓壮丁？书里说你月圆夜"},
            {"wav": "15_G20_S47.wav", "shot": "S47", "offset": 3.31, "atempo": 1.12, "text": "总躲软榻下，抱神秘玉匣发抖，"},
        ],
        "note": "静音原轨，贴S46/S47即梦心声（1.12x+L-cut顺延，不撞G21）",
    },
    {
        "gid": "G21", "rel_mp4": "r3/EP01_G21.mp4",
        "trim": (0.0, None), "mute_native_audio": False, "native_role": "dialogue",
        "speech_window": (2.50, None),
        "vo_cues": [
            {"wav": "16_G21_S48.wav", "shot": "S48", "offset": 0.12, "atempo": 1.00, "text": "今晚进寝殿先扒你底细！"},
        ],
        "note": "镜1(0-2.5s静音)贴S48于0.12-2.30s，不撞镜2(2.50s)师尊开口；仅按镜2(2.50s+)实测师尊人声响度校准",
    },
    {
        "gid": "G22", "rel_mp4": "r1/EP01_G22.mp4",
        "trim": (0.0, None), "mute_native_audio": True, "native_role": "muted",
        "vo_cues": [
            {"wav": "17_G22_S50.wav", "shot": "S50", "offset": 0.08, "atempo": 1.06, "text": "此地无银三百两！越不让看越有瓜，"},
            {"wav": "18_G22_S51.wav", "shot": "S51", "offset": 3.68, "atempo": 1.00, "text": "今晚非瞅一眼不可！"},
        ],
        "note": "静音原轨消大笑声，贴S50/S51即梦心声，尾镜S52留悬念",
    },
]

# 心声镜头集合（用于字幕自动加 `（心声）` 前缀）
INNER_VO_SHOTS = {
    "S09", "S20", "S21", "S22", "S23", "S24", "S25",
    "S26", "S27", "S29", "S30", "S40", "S41", "S46",
    "S47", "S48", "S50", "S51",
}

# ==============================================================================
# 2.5 主要人物首次出场介绍花字（MP4 drawtext 与 剪映 5.9 T2_人物出场介绍 共用）
# ==============================================================================
CHAR_INTRO_CARDS: list[dict] = [
    {
        "char_key": "jiang_li",
        "gid": "G01",
        "name": "姜离",
        "tagline": "表面乖巧 · 满脑吃瓜卖烤鸭",
        "start": 0.30,
        "end": 2.65,
        "fade": 0.25,
        "accent_hex": "#FFD666",
        "accent_rgb": (1.00, 0.84, 0.40),
        "mp4_x_expr": "(w-text_w)/2",
        "mp4_y_name": 102,
        "mp4_y_tag": 162,
        "jy_x": 0.0,
        "jy_y": 0.76,
        "jy_align": 1,
    },
    {
        "char_key": "shen_qinghan",
        "gid": "G02",
        "name": "沈清寒",
        "tagline": "高冷洁癖师尊 · 被迫在线听心声",
        "start": 9.30,
        "end": 11.75,
        "fade": 0.25,
        "accent_hex": "#B8ECFF",
        "accent_rgb": (0.72, 0.93, 1.00),
        "mp4_x_expr": "44",
        "mp4_y_name": 108,
        "mp4_y_tag": 168,
        "jy_x": -0.34,
        "jy_y": 0.75,
        "jy_align": 0,
    },
    {
        "char_key": "su_waner",
        "gid": "G05",
        "name": "苏婉儿",
        "tagline": "表面温柔师姐 · 满级白莲茶艺师",
        "start": 26.90,
        "end": 29.40,
        "fade": 0.25,
        "accent_hex": "#FFB6D3",
        "accent_rgb": (1.00, 0.71, 0.83),
        "mp4_x_expr": "(w-text_w)/2",
        "mp4_y_name": 112,
        "mp4_y_tag": 172,
        "jy_x": 0.06,
        "jy_y": 0.74,
        "jy_align": 1,
    },
]


def resolve_cn_fonts() -> tuple[Path, Path]:
    """核实本机中文字体存在，返回 (粗体主标字体, 常规/中等副标字体)。"""
    fonts_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    bold_candidates = ["msyhbd.ttc", "Noto Sans SC Bold (TrueType).otf", "simhei.ttf", "msyh.ttc"]
    reg_candidates = ["msyh.ttc", "Noto Sans SC Medium (TrueType).otf", "simhei.ttf", "msyhbd.ttc"]
    bold_font = next((fonts_dir / f for f in bold_candidates if (fonts_dir / f).exists()), None)
    reg_font = next((fonts_dir / f for f in reg_candidates if (fonts_dir / f).exists()), None)
    if bold_font is None or reg_font is None:
        raise FileNotFoundError(f"未在 {fonts_dir} 找到可用中文字体（需 msyhbd.ttc / simhei.ttf / msyh.ttc）")
    return bold_font, reg_font


def _ff_escape_path(p: Path) -> str:
    return p.as_posix().replace(":", r"\:")


def build_intro_filter_script(cards: list[dict], out_path: Path) -> Path:
    """生成 ffmpeg drawtext 人物出场介绍滤镜脚本（带柔和半透明底框与 0.25s 淡入淡出）。"""
    bold_font, reg_font = resolve_cn_fonts()
    bold_esc = _ff_escape_path(bold_font)
    reg_esc = _ff_escape_path(reg_font)
    filters: list[str] = []

    for c in cards:
        st = float(c["start"])
        ed = float(c["end"])
        fd = float(c.get("fade", 0.25))
        alpha_expr = (
            f"if(lt(t,{st:.3f}),0,"
            f"if(lt(t,{st + fd:.3f}),(t-{st:.3f})/{fd:.3f},"
            f"if(lt(t,{ed - fd:.3f}),1,"
            f"if(lt(t,{ed:.3f}),({ed:.3f}-t)/{fd:.3f},0))))"
        )
        accent_hex = c["accent_hex"].lstrip("#")
        x_expr = c["mp4_x_expr"]
        # 主标大字姓名（分角色点缀色 + 柔和深色半透明底框 + 描边）
        filters.append(
            f"drawtext=fontfile='{bold_esc}'"
            f":text='{c['name']}'"
            f":fontsize=46:fontcolor=0x{accent_hex}"
            f":borderw=2:bordercolor=0x0A0D16@0.92"
            f":box=1:boxcolor=0x0E121E@0.72:boxborderw=14"
            f":x={x_expr}:y={int(c['mp4_y_name'])}"
            f":alpha='{alpha_expr}'"
            f":enable='between(t,{st:.3f},{ed:.3f})'"
        )
        # 副标人设梗（纯白高对比 + 同色系柔和深色底框）
        filters.append(
            f"drawtext=fontfile='{reg_esc}'"
            f":text='{c['tagline']}'"
            f":fontsize=25:fontcolor=0xF8FAFC"
            f":borderw=1.5:bordercolor=0x0A0D16@0.90"
            f":box=1:boxcolor=0x0E121E@0.72:boxborderw=10"
            f":x={x_expr}:y={int(c['mp4_y_tag'])}"
            f":alpha='{alpha_expr}'"
            f":enable='between(t,{st:.3f},{ed:.3f})'"
        )

    out_path.write_text(",\n".join(filters) + "\n", encoding="utf-8")
    return out_path


def run_cmd(cmd: list[str], capture: bool = False) -> subprocess.CompletedProcess:
    res = subprocess.run(cmd, capture_output=capture, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        err = res.stderr if capture else ""
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd)}\n{err}")
    return res


def probe_duration(path: Path) -> float:
    res = run_cmd([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(path),
    ], capture=True)
    return float(res.stdout.strip())


def parse_cut_ts(ts: str) -> float:
    parts = ts.strip().split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60.0 + float(parts[1])
    if len(parts) == 3:
        return int(parts[0]) * 3600.0 + int(parts[1]) * 60.0 + float(parts[2])
    return float(ts)


def db_to_linear(db: float) -> float:
    return round(10.0 ** (db / 20.0), 4)


def measure_active_speech_lufs(
    src_path: Path, ss: float = 0.0, dur: float | None = None, highpass_hz: int = 80
) -> float:
    """使用 ffmpeg ebur128 测量有效语音段响度（ITU-R BS.1770 相对门限，排除静音停顿干扰）。"""
    cmd = ["ffmpeg", "-v", "info"]
    if ss > 0.0:
        cmd.extend(["-ss", f"{ss:.4f}"])
    if dur is not None and dur > 0.0:
        cmd.extend(["-t", f"{dur:.4f}"])
    af = f"aresample=48000,highpass=f={highpass_hz},ebur128=peak=true"
    cmd.extend(["-i", str(src_path), "-vn", "-af", af, "-f", "null", "-"])
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    m_vals = [float(x) for x in re.findall(r"M:\s*(-?\d+\.?\d*)", res.stderr) if float(x) > -70.0]
    if m_vals:
        p95 = float(np.percentile(m_vals, 95))
        gate = max(-35.0, p95 - 10.0)
        act_m = [v for v in m_vals if v >= gate]
        if act_m:
            return round(float(10.0 * np.log10(np.mean([10.0 ** (v / 10.0) for v in act_m]))), 2)
    i_m = re.findall(r"I:\s*(-?\d+\.?\d*)\s*LUFS", res.stderr)
    return float(i_m[-1]) if i_m else TARGET_SPEECH_LUFS


def measure_loudnorm(wav_path: Path, target_i: float = -14.0, target_tp: float = -1.0, target_lra: float = 7.0) -> dict:
    cmd = [
        "ffmpeg", "-v", "info", "-i", str(wav_path),
        "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, flags=re.S)
    if not m:
        raise RuntimeError(f"Failed to parse loudnorm JSON for {wav_path}")
    return json.loads(m[-1])


def process_pack_video_and_native_audio(cfg: dict, idx: int) -> dict:
    """裁剪并标准化单包视频(768x1344@24fps)与 L1/L3 原生音轨。
    - MP4 混音端：按有效语音段实测 LUFS 计算精确线性增益（校准至 TARGET_SPEECH_LUFS），杜绝单遍 loudnorm 抽吸与男主偏响。
    - 剪映 5.9 端：输出零增益焊死的纯净原声 WAV，把精确校准系数写入 AudioSegment.volume，滑块直观可调。
    """
    gid = cfg["gid"]
    src = VIDEO_ROOT / cfg["rel_mp4"]
    if not src.exists():
        raise FileNotFoundError(f"Missing video for {gid}: {src}")

    raw_dur = probe_duration(src)
    t_start = float(cfg["trim"][0] or 0.0)
    t_end = float(cfg["trim"][1]) if cfg["trim"][1] is not None else raw_dur
    t_end = min(t_end, raw_dur)
    dur = max(0.1, t_end - t_start)

    v_out = WORK_DIR / f"{idx:02d}_{gid}_v.mp4"
    a_out = WORK_DIR / f"{idx:02d}_{gid}_nat.wav"
    jy_a_out = WORK_DIR / f"{idx:02d}_{gid}_nat_dry_jy.wav"

    # 视频标准化：768x1344 @ 24fps H.264 CRF 18（无音频）
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-ss", f"{t_start:.4f}", "-t", f"{dur:.4f}", "-i", str(src),
        "-an", "-vf", "scale=768:1344:flags=lanczos,fps=24,setsar=1",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        str(v_out),
    ])
    actual_v_dur = probe_duration(v_out)

    # 原生音轨处理
    fade = min(0.04, actual_v_dur * 0.25)
    fade_out_st = max(0.0, actual_v_dur - fade)
    raw_active_lufs: float | None = None
    gain_db: float = 0.0
    jy_volume: float = 1.0

    if cfg["mute_native_audio"]:
        jy_volume = 0.0
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
            "-t", f"{actual_v_dur:.4f}", "-c:a", "pcm_s16le", str(a_out),
        ])
    else:
        if cfg.get("native_role") == "dialogue":
            # 在有效人声窗口（如 G03 0-4.8s、G21 2.5s+ 镜2）测量真实有效语音响度
            sw = cfg.get("speech_window")
            if sw:
                sw_st = t_start + float(sw[0] or 0.0)
                sw_ed = (t_start + float(sw[1])) if sw[1] is not None else (t_start + actual_v_dur)
                sw_dur = max(0.2, min(t_start + actual_v_dur, sw_ed) - sw_st)
            else:
                sw_st, sw_dur = t_start, actual_v_dur
            raw_active_lufs = measure_active_speech_lufs(src, ss=sw_st, dur=sw_dur, highpass_hz=80)
            gain_db = round(max(-10.0, min(10.0, TARGET_SPEECH_LUFS - raw_active_lufs)), 2)
            jy_volume = db_to_linear(gain_db)
        else:
            # L3 纯干声拟音层：保留自然环境，统一压低 3 dB 避免干扰心声
            gain_db = FOLEY_GAIN_DB
            jy_volume = db_to_linear(gain_db)

        # 1) 剪映非破坏性干净原声（仅去低频喷麦 + 局部静音窗口 + 40ms 淡入淡出，零增益焊死！）
        jy_af = ["aresample=48000", "highpass=f=80"]
        if cfg.get("native_af"):
            jy_af.append(cfg["native_af"])
        jy_af.append(f"afade=t=in:st=0:d={fade:.4f}")
        jy_af.append(f"afade=t=out:st={fade_out_st:.4f}:d={fade:.4f}")
        jy_af.append("apad")
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{t_start:.4f}", "-t", f"{actual_v_dur:.4f}", "-i", str(src),
            "-vn", "-ac", "2", "-ar", "48000",
            "-af", ",".join(jy_af),
            "-t", f"{actual_v_dur:.4f}", "-c:a", "pcm_s16le", str(jy_a_out),
        ])

        # 2) MP4 渲染端校准音频（纯线性增益 + 软保护限幅，绝不使用单遍 dynamic loudnorm！）
        mp4_af = ["aresample=48000", "highpass=f=80"]
        if cfg.get("native_af"):
            mp4_af.append(cfg["native_af"])
        mp4_af.append(f"volume={gain_db:+.2f}dB")
        if cfg.get("native_role") == "dialogue":
            mp4_af.append("alimiter=limit=0.89:attack=5:release=60")
        mp4_af.append(f"afade=t=in:st=0:d={fade:.4f}")
        mp4_af.append(f"afade=t=out:st={fade_out_st:.4f}:d={fade:.4f}")
        mp4_af.append("apad")
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{t_start:.4f}", "-t", f"{actual_v_dur:.4f}", "-i", str(src),
            "-vn", "-ac", "2", "-ar", "48000",
            "-af", ",".join(mp4_af),
            "-t", f"{actual_v_dur:.4f}", "-c:a", "pcm_s16le", str(a_out),
        ])

    return {
        "gid": gid,
        "src_mp4": str(src),
        "rel_mp4": cfg["rel_mp4"],
        "raw_dur": round(raw_dur, 4),
        "trim_start": round(t_start, 4),
        "trim_end": round(t_end, 4),
        "clip_dur": round(actual_v_dur, 4),
        "mute_native_audio": cfg["mute_native_audio"],
        "native_role": cfg["native_role"],
        "raw_active_lufs": raw_active_lufs,
        "calibrated_gain_db": gain_db,
        "jy_volume": jy_volume,
        "v_path": v_out,
        "a_path": a_out,
        "jy_a_path": jy_a_out if not cfg["mute_native_audio"] else None,
        "note": cfg.get("note", ""),
    }


def build_inner_vo_track(timeline_packs: list[dict], total_dur: float) -> tuple[Path, Path, list[dict]]:
    """生成 L2 心声整轨总线：
    1) 先将 18 条纯净干声 WAV 仅做变速与有效语音响度配平（零混响/零 EQ 焊死），按时间轴拼成整条干声总线 EP01_L2_inner_vo_dry_bus.wav（供剪映 5.9 非破坏性挂载原生效果）；
    2) 再在 L2 整条干声总线上统一挂一次脑内 EQ + 立体声多抽头扩散混响，生成 EP01_L2_inner_vo_wet_bus.wav（供 MP4 渲染端终混，混响尾音全轨统一连贯）。
    """
    vo_dry_bus = WORK_DIR / "EP01_L2_inner_vo_dry_bus.wav"
    vo_wet_bus = WORK_DIR / "EP01_L2_inner_vo_wet_bus.wav"
    vo_wet_raw = WORK_DIR / "EP01_L2_inner_vo_wet_raw.wav"
    processed_cues: list[dict] = []

    for pack in timeline_packs:
        cfg = next(c for c in PACK_CONFIG if c["gid"] == pack["gid"])
        for cue in cfg.get("vo_cues", []):
            src_wav = VO_CLIPS_DIR / cue["wav"]
            if not src_wav.exists():
                raise FileNotFoundError(f"Missing VO wav: {src_wav}")
            raw_d = probe_duration(src_wav)
            atempo = float(cue.get("atempo", 1.0))
            voice_d = raw_d / atempo
            dry_clip_wav = WORK_DIR / f"vo_dry_{pack['gid']}_{cue['shot']}.wav"

            # 实测单条纯净干声的有效语音响度，线性配平至与 L1 相同的 TARGET_SPEECH_LUFS（零混响/零 EQ！）
            raw_lufs = measure_active_speech_lufs(src_wav, highpass_hz=80)
            gain_db = round(max(-10.0, min(12.0, TARGET_SPEECH_LUFS - raw_lufs)), 2)

            dry_chain = ["aresample=48000"]
            if abs(atempo - 1.0) > 1e-4:
                dry_chain.append(f"atempo={atempo:.4f}")
            fade_out_st = max(0.02, voice_d - 0.015)
            dry_chain.extend([
                f"volume={gain_db:+.2f}dB",
                "afade=t=in:st=0:d=0.015",
                f"afade=t=out:st={fade_out_st:.4f}:d=0.015",
            ])
            run_cmd([
                "ffmpeg", "-y", "-v", "error", "-i", str(src_wav),
                "-af", ",".join(dry_chain),
                "-ac", "2", "-ar", "48000",
                "-c:a", "pcm_s16le", str(dry_clip_wav),
            ])
            eff_d = probe_duration(dry_clip_wav)
            abs_start = pack["tl_start"] + float(cue["offset"])
            voice_tl_end = abs_start + eff_d
            processed_cues.append({
                "gid": pack["gid"],
                "shot": cue["shot"],
                "wav": cue["wav"],
                "wav_path": str(src_wav),
                "dry_wav": str(dry_clip_wav),
                "text": cue["text"],
                "raw_dur": round(raw_d, 3),
                "atempo": atempo,
                "raw_active_lufs": raw_lufs,
                "calibrated_gain_db": gain_db,
                "voice_dur": round(eff_d, 3),
                "eff_dur": round(eff_d, 3),
                "pack_offset": round(float(cue["offset"]), 3),
                "tl_start": round(abs_start, 3),
                "voice_tl_end": round(voice_tl_end, 3),
                "tl_end": round(voice_tl_end, 3),
                "pack_tl_end": round(pack["tl_end"], 3),
                "margin_to_pack_end": round(pack["tl_end"] - voice_tl_end, 3),
            })

    if not processed_cues:
        for out_p in (vo_dry_bus, vo_wet_bus):
            run_cmd([
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                "-t", f"{total_dur:.4f}", "-c:a", "pcm_s16le", str(out_p),
            ])
        return vo_wet_bus, vo_dry_bus, processed_cues

    # 1) 拼接 L2 整轨纯净干声总线（零混响、零 EQ，严格按时间轴对齐）
    inputs = ["-f", "lavfi", "-t", f"{total_dur:.4f}", "-i", "anullsrc=r=48000:cl=stereo"]
    filters = []
    mix_labels = ["[0:a]"]
    for i, c in enumerate(processed_cues, start=1):
        inputs.extend(["-i", c["dry_wav"]])
        delay_ms = int(round(c["tl_start"] * 1000))
        lbl = f"[v{i}]"
        filters.append(f"[{i}:a]adelay={delay_ms}|{delay_ms}{lbl}")
        mix_labels.append(lbl)

    fc_dry = (
        ";".join(filters)
        + f";{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,atrim=0:{total_dur:.4f}[out]"
    )
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        *inputs, "-filter_complex", fc_dry, "-map", "[out]",
        "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(vo_dry_bus),
    ])

    # 2) L2 整轨总线统一挂一次心声效果（仅用于 MP4 渲染端）：
    #    脑内抽离 EQ + 干湿分离立体声多抽头扩散混响，全轨共享一致声场与自然连贯尾音
    fc_bus = (
        "[0:a]highpass=f=240,lowpass=f=5600,"
        "equalizer=f=900:t=q:w=1.4:g=-1.8,equalizer=f=2600:t=q:w=1.2:g=2.5,"
        "aformat=channel_layouts=mono,asplit=2[dry][wet_in];"
        "[wet_in]asplit=2[wl][wr];"
        "[wl]aecho=0.8:0.88:36|79|131|197:0.34|0.25|0.17|0.10,highpass=f=320,lowpass=f=4200[wl_out];"
        "[wr]aecho=0.8:0.88:44|91|149|221:0.34|0.25|0.17|0.10,highpass=f=320,lowpass=f=4200[wr_out];"
        "[wl_out][wr_out]amerge=inputs=2[wet];"
        "[dry]pan=stereo|c0=c0|c1=c0[dry_st];"
        "[dry_st][wet]amix=inputs=2:weights=0.68 0.52:normalize=0,"
        f"atrim=0:{total_dur:.4f}[out]"
    )
    run_cmd([
        "ffmpeg", "-y", "-v", "error", "-i", str(vo_dry_bus),
        "-filter_complex", fc_bus, "-map", "[out]",
        "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(vo_wet_raw),
    ])

    # 3) 对整条 L2 湿声总线做一次全局线性响度微调，使有效语音与 L1 对白精准齐平
    wet_active_lufs = measure_active_speech_lufs(vo_wet_raw, highpass_hz=80)
    wet_trim_db = round(max(-6.0, min(6.0, (TARGET_SPEECH_LUFS + 0.3) - wet_active_lufs)), 2)
    run_cmd([
        "ffmpeg", "-y", "-v", "error", "-i", str(vo_wet_raw),
        "-af", f"volume={wet_trim_db:+.2f}dB,alimiter=limit=0.89:attack=5:release=60,atrim=0:{total_dur:.4f}",
        "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(vo_wet_bus),
    ])
    print(f"  => L2 心声整轨总线完成: dry_bus={vo_dry_bus.name} | wet_bus trim={wet_trim_db:+.2f}dB (raw_wet={wet_active_lufs:.2f} LUFS)")
    return vo_wet_bus, vo_dry_bus, processed_cues


def concat_media(paths: list[Path], out_path: Path, is_video: bool) -> None:
    lst = WORK_DIR / ("concat_v.txt" if is_video else "concat_a.txt")
    lines = [f"file '{p.as_posix()}'" for p in paths]
    lst.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if is_video:
        run_cmd([
            "ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
            "-c", "copy", str(out_path),
        ])
    else:
        run_cmd([
            "ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
            "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(out_path),
        ])


def build_bgm_and_master_mix(
    native_wav: Path, vo_wav: Path, total_dur: float
) -> tuple[Path, Path, dict]:
    """L4 BGM 平稳恒定低电平铺底(-22dB + 2.2kHz/-3.5dB EQ 避让，无 Ducking 抽吸) -> 四层终混 -> 两遍 linear loudnorm(-14 LUFS)。
    同时输出 0dB 未压低版 bgm_bed_0db 供剪映 5.9 通过原生 volume 滑块非破坏性压低 -22dB。
    """
    bgm_bed_0db = WORK_DIR / "EP01_L4_bgm_bed_0db.wav"
    bgm_bed = WORK_DIR / "EP01_L4_bgm_bed.wav"
    pre_master = WORK_DIR / "EP01_pre_master.wav"
    master_wav = WORK_DIR / "EP01_master_loudnorm.wav"

    fade_out_st = max(0.0, total_dur - 1.2)
    # 1) 先生成 0dB 频段避让铺底轨（供剪映非破坏性用 volume 滑块控制），再压低 BGM_GAIN_DB (-22dB) 用于 MP4 终混
    af_bgm_0db = (
        f"aresample=48000,aformat=channel_layouts=stereo,"
        f"atrim=0:{total_dur:.4f},asetpts=PTS-STARTPTS,"
        f"equalizer=f=2200:width_type=o:width=1.6:g=-3.5,"
        f"highpass=f=45,lowpass=f=14000,"
        f"afade=t=in:st=0:d=0.5,afade=t=out:st={fade_out_st:.4f}:d=1.2"
    )
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-stream_loop", "-1", "-i", str(BGM_PATH),
        "-af", af_bgm_0db,
        "-t", f"{total_dur:.4f}", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(bgm_bed_0db),
    ])
    run_cmd([
        "ffmpeg", "-y", "-v", "error", "-i", str(bgm_bed_0db),
        "-af", f"volume={BGM_GAIN_DB:+.1f}dB",
        "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(bgm_bed),
    ])

    # 2) 四层预混（先将 native_wav 补齐至整片 total_dur，确保零截尾）
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(native_wav), "-i", str(vo_wav), "-i", str(bgm_bed),
        "-filter_complex", (
            f"[0:a]apad=whole_dur={total_dur:.4f},atrim=0:{total_dur:.4f}[nat_pad];"
            f"[nat_pad][1:a][2:a]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.95[mix]"
        ),
        "-map", "[mix]", "-t", f"{total_dur:.4f}", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le",
        str(pre_master),
    ])

    # 3) 两遍精准 linear loudnorm 至 I=-14 LUFS, TP=-1.2 dBTP（稳锁实测 <= -1.0 dBTP）, LRA=7
    m1 = measure_loudnorm(pre_master, target_i=-14.0, target_tp=-1.2, target_lra=7.0)
    ln_filter = (
        f"loudnorm=I=-14:TP=-1.2:LRA=7:linear=true:"
        f"measured_I={m1['input_i']}:measured_TP={m1['input_tp']}:"
        f"measured_LRA={m1['input_lra']}:measured_thresh={m1['input_thresh']}:"
        f"offset={m1['target_offset']},"
        f"apad=whole_dur={total_dur:.4f},atrim=0:{total_dur:.4f}"
    )
    run_cmd([
        "ffmpeg", "-y", "-v", "error", "-i", str(pre_master),
        "-af", ln_filter, "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(master_wav),
    ])
    m2 = measure_loudnorm(master_wav, target_i=-14.0, target_tp=-1.0, target_lra=7.0)
    return bgm_bed_0db, master_wav, {
        "pre_master": m1,
        "final_master": {
            "integrated_lufs": float(m2["input_i"]),
            "true_peak_dbtp": float(m2["input_tp"]),
            "lra_lu": float(m2["input_lra"]),
        },
    }


def wrap_subtitle_line(text: str, is_inner_vo: bool, max_chars: int = 15) -> str:
    """竖屏字幕智能断行：单行 <=15 字、最多双行；心声带 `（心声）` 前缀。"""
    prefix = "（心声）" if is_inner_vo else ""
    full = f"{prefix}{text.strip()}"
    if len(full) <= max_chars:
        return full
    # 优先在标点处折行（避开前缀内部的右括号）
    body = text.strip()
    puncts = ["！", "？", "。", "，", "、", "——", "……"]
    best_split = -1
    target_pos = max(4, max_chars - len(prefix))
    for i, ch in enumerate(body):
        if ch in puncts and i + 1 < len(body):
            l1 = len(prefix) + i + 1
            l2 = len(body) - (i + 1)
            if l1 <= max_chars and l2 <= max_chars:
                best_split = i + 1
                break
    if best_split > 0:
        return f"{prefix}{body[:best_split]}\n{body[best_split:]}"
    # 无合适标点时，按中点折行
    mid = min(target_pos, (len(full) + 1) // 2 - len(prefix))
    mid = max(2, mid)
    return f"{prefix}{body[:mid]}\n{body[mid:]}"


def fmt_srt_time(sec: float) -> str:
    sec = max(0.0, sec)
    ms = int(round(sec * 1000))
    hh = ms // 3_600_000
    ms %= 3_600_000
    mm = ms // 60_000
    ms %= 60_000
    ss = ms // 1000
    ms %= 1000
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def build_subtitles(timeline_packs: list[dict], vo_cues: list[dict]) -> list[dict]:
    """根据 seg_cards 与精准心声贴片时间轴生成 SRT 字幕（提前 ~0.10s 入画，严禁重叠）。"""
    vo_map = {(c["gid"], c["shot"]): c for c in vo_cues}
    subs: list[dict] = []

    for pack in timeline_packs:
        gid = pack["gid"]
        card_path = SEG_CARDS_DIR / f"EP01_{gid}.json"
        if not card_path.exists():
            continue
        card = json.loads(card_path.read_text(encoding="utf-8"))
        trim_st = pack["trim_start"]
        tl_st = pack["tl_start"]
        tl_ed = pack["tl_end"]

        for sh in card.get("shots", []):
            txt = str(sh.get("dialogue", "") or "").strip()
            if not txt:
                continue
            sid = sh.get("shot", "")
            is_vo = sid in INNER_VO_SHOTS
            key = (gid, sid)
            if key in vo_map:
                c = vo_map[key]
                st = max(0.0, c["tl_start"] - 0.10)
                ed = min(tl_ed + 0.15, c["voice_tl_end"] + 0.05)
            else:
                cut_s = parse_cut_ts(str(sh.get("cut_ts", "00:00.000")))
                gen_s = float(sh.get("gen_sec", 2.0))
                rel_st = max(0.0, cut_s - trim_st)
                rel_ed = min(pack["clip_dur"], (cut_s + gen_s) - trim_st)
                if rel_ed <= rel_st + 0.15:
                    continue
                st = max(0.0, tl_st + rel_st - 0.10)
                ed = tl_st + rel_ed - 0.04
            subs.append({
                "gid": gid, "shot": sid, "is_inner_vo": is_vo,
                "start": round(st, 3), "end": round(max(st + 0.4, ed), 3),
                "raw_text": txt, "display_text": wrap_subtitle_line(txt, is_vo, max_chars=15),
            })

    subs.sort(key=lambda x: x["start"])
    # 消除任何相邻字幕重叠（留 0.04s 呼吸间隙）
    for i in range(len(subs) - 1):
        if subs[i]["end"] > subs[i + 1]["start"] - 0.04:
            subs[i]["end"] = round(max(subs[i]["start"] + 0.35, subs[i + 1]["start"] - 0.04), 3)

    srt_blocks = []
    for idx, s in enumerate(subs, start=1):
        srt_blocks.append(
            f"{idx}\n{fmt_srt_time(s['start'])} --> {fmt_srt_time(s['end'])}\n{s['display_text']}\n"
        )
    OUT_SRT.write_text("\n".join(srt_blocks), encoding="utf-8")
    return subs


def export_jianying_draft(
    timeline_packs: list[dict],
    vo_dry_bus_wav: Path,
    bgm_bed_0db_wav: Path,
    subtitles: list[dict],
    total_dur: float,
) -> Path | None:
    """导出剪映 5.9 非破坏性多轨草稿（EP01_小师妹心声吃瓜_v11初剪_v3）：
    - L1 原生对白与干声：零增益焊死干声 + 剪映原生精确 volume 增益系数（男主自动压低、女声配平，滑块直观可调）；
    - L2 即梦心声OS：18 条纯净干声按时间轴拼成 1 条整轨纯净干声总线（绝不离线焊死混响/EQ），统一挂载 1 个剪映 5.9 原生免费场景效果 `AudioSceneEffectType.回音`（参数 [35, 28]），单旋钮控整轨；
    - L4 BGM铺底：0dB 频段避让干声 + 剪映原生 volume=-22dB（0.0794），滑块直观可调。
    """
    try:
        from pyJianYingDraft import (
            AudioMaterial, AudioSceneEffectType, AudioSegment, ClipSettings, DraftFolder,
            FontType, TextBackground, TextBorder, TextIntro, TextOutro, TextSegment,
            TextStyle, Timerange, TrackSpec, TrackType, VideoMaterial, VideoSegment,
        )
    except Exception as exc:
        print(f"[WARN] pyJianYingDraft 不可用，跳过剪映草稿导出: {exc}")
        return None

    class DualLineIntroTextSegment(TextSegment):
        """剪映 5.9 原生双行富文本人物介绍片段（同一可拖动文本框内：主标大字分色 + 副标小字纯白）。"""

        def __init__(self, title: str, tagline: str, timerange: Timerange, *, title_size: float,
                     title_color: tuple[float, float, float], tagline_size: float = 5.4,
                     tagline_color: tuple[float, float, float] = (0.98, 0.99, 1.00), **kwargs):
            self._title_len = len(title)
            self._title_size = title_size
            self._title_color = title_color
            self._tagline_size = tagline_size
            self._tagline_color = tagline_color
            super().__init__(f"{title}\n{tagline}", timerange, **kwargs)

        def export_material(self) -> dict:
            ret = super().export_material()
            content = json.loads(ret["content"])
            base_style = content["styles"][0]
            stroke_list = base_style.get("strokes", [])
            font_cfg = base_style.get("font")

            def _make_span(start_i: int, end_i: int, size: float, bold: bool,
                           color: tuple[float, float, float]) -> dict:
                sp = {
                    "fill": {
                        "alpha": 1.0,
                        "content": {
                            "render_type": "solid",
                            "solid": {"alpha": 1.0, "color": list(color)},
                        },
                    },
                    "range": [start_i, end_i],
                    "size": size,
                    "bold": bold,
                    "italic": False,
                    "underline": False,
                    "strokes": stroke_list,
                }
                if font_cfg:
                    sp["font"] = font_cfg
                return sp

            content["styles"] = [
                _make_span(0, self._title_len, self._title_size, True, self._title_color),
                _make_span(self._title_len + 1, len(self.text), self._tagline_size, False, self._tagline_color),
            ]
            ret["content"] = json.dumps(content, ensure_ascii=False)
            return ret

    SEC = 1_000_000

    def tr(s: float, d: float) -> Timerange:
        return Timerange(int(round(max(0.0, s) * SEC)), int(round(max(0.05, d) * SEC)))

    JY_DRAFT_ROOT.mkdir(parents=True, exist_ok=True)
    df = DraftFolder(str(JY_DRAFT_ROOT))
    draft_name = JY_DRAFT_NAME
    jy_media = OUT_DIR / "jianying_media_v3"
    try:
        script = df.create_draft(draft_name, 768, 1344, fps=24, maintrack_adsorb=True, allow_replace=True)
    except PermissionError:
        draft_name = re.sub(r"_v3$", "_v4", JY_DRAFT_NAME) if JY_DRAFT_NAME.endswith("_v3") else f"{JY_DRAFT_NAME}_v4"
        jy_media = OUT_DIR / "jianying_media_v4"
        print(f"  [WARN] 草稿 '{JY_DRAFT_NAME}' 正在剪映中打开（.locked 占用），自动改写为新草稿: '{draft_name}'")
        script = df.create_draft(draft_name, 768, 1344, fps=24, maintrack_adsorb=True, allow_replace=True)

    jy_media.mkdir(parents=True, exist_ok=True)

    script.append_track(TrackSpec(TrackType.video, "主视频_精剪"))
    script.append_track(TrackSpec(TrackType.audio, "L1_原生对白与干声"))
    script.append_track(TrackSpec(TrackType.audio, "L2_即梦心声OS"))
    script.append_track(TrackSpec(TrackType.audio, "L4_BGM铺底"))
    script.append_track(TrackSpec(TrackType.text, "台词与心声字幕"))
    script.append_track(TrackSpec(TrackType.text, "T2_人物出场介绍"))

    # 1) 主视频轨（静音）+ L1 原生对白与干声轨（纯净原声 + 剪映原生精确 volume 校准）
    for pack in timeline_packs:
        vmat = VideoMaterial(pack["src_mp4"])
        vseg = VideoSegment(
            vmat,
            tr(pack["tl_start"], pack["clip_dur"]),
            source_timerange=tr(pack["trim_start"], pack["clip_dur"]),
            volume=0.0,
        )
        script.add_segment(vseg, "主视频_精剪")

        nat_dst = jy_media / f"{pack['gid']}_native_dry.wav"
        if not pack["mute_native_audio"] and pack.get("jy_a_path"):
            shutil.copy2(pack["jy_a_path"], nat_dst)
            amat = AudioMaterial(str(nat_dst))
            use_d = min(pack["clip_dur"], amat.duration / SEC)
            if use_d >= 0.06:
                aseg = AudioSegment(
                    amat,
                    tr(pack["tl_start"], use_d),
                    source_timerange=tr(0.0, use_d),
                    volume=float(pack["jy_volume"]),
                )
                script.add_segment(aseg, "L1_原生对白与干声")

    # 2) L2 心声整轨纯净干声总线 + 统一挂载 1 次剪映 5.9 原生免费「回音」效果（非破坏性可随时开关/调参）
    vo_bus_dst = jy_media / "EP01_L2_inner_vo_dry_bus.wav"
    shutil.copy2(vo_dry_bus_wav, vo_bus_dst)
    vomat = AudioMaterial(str(vo_bus_dst))
    vo_dur = min(total_dur, vomat.duration / SEC)
    voseg = AudioSegment(
        vomat,
        tr(0.0, vo_dur),
        source_timerange=tr(0.0, vo_dur),
        volume=1.0,
    )
    voseg.add_effect(AudioSceneEffectType.回音, [35.0, 28.0])
    script.add_segment(voseg, "L2_即梦心声OS")

    # 3) L4 BGM 独立轨（0dB 频段避让干声 + 剪映原生 volume=-22dB，零抽吸，滑块直观可调）
    bgm_dst = jy_media / "EP01_L4_bgm_bed_0db.wav"
    shutil.copy2(bgm_bed_0db_wav, bgm_dst)
    bmat = AudioMaterial(str(bgm_dst))
    b_dur = min(total_dur, bmat.duration / SEC)
    bseg = AudioSegment(
        bmat,
        tr(0.0, b_dur),
        source_timerange=tr(0.0, b_dur),
        volume=db_to_linear(BGM_GAIN_DB),
    )
    script.add_segment(bseg, "L4_BGM铺底")

    # 4) 台词与心声字幕轨（口播纯白黑边，心声浅金斜体区隔，居中偏下安全区）
    for s in subtitles:
        dur_s = max(0.35, s["end"] - s["start"])
        is_vo = s["is_inner_vo"]
        tseg = TextSegment(
            s["display_text"],
            tr(s["start"], dur_s),
            font=FontType.思源黑体 if hasattr(FontType, "思源黑体") else None,
            style=TextStyle(
                size=6.2 if is_vo else 6.6,
                bold=not is_vo,
                italic=is_vo,
                color=(1.00, 0.90, 0.56) if is_vo else (1.00, 1.00, 1.00),
                align=1,
            ),
            border=TextBorder(alpha=0.92, color=(0.05, 0.05, 0.08), width=18.0),
            clip_settings=ClipSettings(transform_x=0.0, transform_y=-0.62),
        )
        script.add_segment(tseg, "台词与心声字幕")

    # 5) T2_人物出场介绍（主标大字分色 + 副标人设梗，半透明圆角底框 + 剪映免费渐显/渐隐动画，可自由拖动改字）
    intro_font = FontType.思源黑体 if hasattr(FontType, "思源黑体") else (
        FontType.经典雅黑 if hasattr(FontType, "经典雅黑") else None
    )
    for card in CHAR_INTRO_CARDS:
        dur_c = max(0.5, float(card["end"]) - float(card["start"]))
        fade_s = f"{float(card.get('fade', 0.25)):.2f}s"
        iseg = DualLineIntroTextSegment(
            card["name"],
            card["tagline"],
            tr(float(card["start"]), dur_c),
            title_size=10.5,
            title_color=tuple(card["accent_rgb"]),
            tagline_size=5.4,
            tagline_color=(0.98, 0.99, 1.00),
            font=intro_font,
            style=TextStyle(
                size=10.5,
                bold=True,
                color=tuple(card["accent_rgb"]),
                align=int(card.get("jy_align", 1)),
                line_spacing=4,
            ),
            border=TextBorder(alpha=0.92, color=(0.04, 0.05, 0.09), width=16.0),
            background=TextBackground(
                color="#0E121E", style=1, alpha=0.68, round_radius=0.35, height=0.22, width=0.24
            ),
            clip_settings=ClipSettings(
                transform_x=float(card["jy_x"]),
                transform_y=float(card["jy_y"]),
            ),
        )
        iseg.add_animation(TextIntro.渐显, duration=fade_s)
        iseg.add_animation(TextOutro.渐隐, duration=fade_s)
        script.add_segment(iseg, "T2_人物出场介绍")

    script.save()
    return JY_DRAFT_ROOT / draft_name


def main() -> None:
    ap = argparse.ArgumentParser(description="EP01 v11 剪辑与四层音轨混音总装脚本")
    ap.add_argument("--no-jianying", action="store_true", help="跳过剪映 5.9 多轨草稿导出")
    ap.add_argument("--keep-work", action="store_true", help="保留 _work 中间文件")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    print(f"=== [1/5] 裁剪并标准化 {len(PACK_CONFIG)} 个短包视频与原生音轨 ===")
    timeline_packs: list[dict] = []
    t_cur = 0.0
    for idx, cfg in enumerate(PACK_CONFIG, start=1):
        info = process_pack_video_and_native_audio(cfg, idx)
        info["tl_start"] = round(t_cur, 4)
        t_cur += info["clip_dur"]
        info["tl_end"] = round(t_cur, 4)
        timeline_packs.append(info)
        gain_str = f"raw={info['raw_active_lufs']:.2f}LUFS gain={info['calibrated_gain_db']:+.2f}dB (jy_vol={info['jy_volume']:.3f})" if info["raw_active_lufs"] is not None else f"gain={info['calibrated_gain_db']:+.2f}dB (jy_vol={info['jy_volume']:.3f})"
        print(
            f"  {info['gid']}: {info['rel_mp4']} [{info['trim_start']:.2f}..{info['trim_end']:.2f}] "
            f"-> {info['tl_start']:.2f}..{info['tl_end']:.2f}s (dur={info['clip_dur']:.3f}s, role={info['native_role']}, {gain_str})"
        )

    total_dur = t_cur
    print(f"  => 视频拼接总时长: {total_dur:.3f}s ({int(total_dur//60)}m{total_dur%60:05.2f}s)")

    print("=== [2/5] 拼接主视频轨与 L1/L3 原生音轨 ===")
    v_concat = WORK_DIR / "EP01_video_concat.mp4"
    nat_concat = WORK_DIR / "EP01_L1_L3_native.wav"
    concat_media([p["v_path"] for p in timeline_packs], v_concat, is_video=True)
    concat_media([p["a_path"] for p in timeline_packs], nat_concat, is_video=False)

    print("=== [3/5] 合成 L2 心声整轨总线（18/18 干声总线 + 整轨统一脑内混响EQ）& L4 恒定 BGM 终混 (-14 LUFS) ===")
    vo_wet_bus, vo_dry_bus, vo_cues = build_inner_vo_track(timeline_packs, total_dur)
    bgm_bed_0db, master_wav, loudness = build_bgm_and_master_mix(nat_concat, vo_wet_bus, total_dur)

    # 叠加 3 处主要人物首次出场介绍花字（drawtext + 半透明底框 + 0.25s 淡入淡出）并封装成片母带 MP4
    intro_vf_script = build_intro_filter_script(CHAR_INTRO_CARDS, WORK_DIR / "intro_overlays.vf")
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(v_concat), "-i", str(master_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-filter_script:v", str(intro_vf_script),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", "-shortest",
        str(OUT_MP4),
    ])
    final_mp4_dur = probe_duration(OUT_MP4)
    fm = loudness["final_master"]
    print(
        f"  => 成片落盘: {OUT_MP4.name} | dur={final_mp4_dur:.3f}s | "
        f"I={fm['integrated_lufs']:.2f} LUFS | TP={fm['true_peak_dbtp']:.2f} dBTP | LRA={fm['lra_lu']:.2f} LU"
    )

    print("=== [4/5] 生成双轨语义 SRT 字幕与 cut_manifest_v11.json ===")
    subtitles = build_subtitles(timeline_packs, vo_cues)
    print(f"  => SRT 字幕落盘: {OUT_SRT.name} ({len(subtitles)} 条)")

    jy_path = None
    if not args.no_jianying:
        print("=== [5/5] 导出剪映 5.9 非破坏性多轨草稿 ===")
        jy_path = export_jianying_draft(timeline_packs, vo_dry_bus, bgm_bed_0db, subtitles, total_dur)
        if jy_path:
            print(f"  => 剪映 5.9 草稿已生成: {jy_path}")

    manifest = {
        "episode": "EP01",
        "version": "v11_cut_v3",
        "output_mp4": str(OUT_MP4),
        "output_srt": str(OUT_SRT),
        "jianying_draft_dir": str(jy_path) if jy_path else None,
        "bgm_path": str(BGM_PATH),
        "mix_notes": {
            "speech_target_pre_master_lufs": TARGET_SPEECH_LUFS,
            "l1_calibration_mode": "per_pack_active_speech_ebur128_linear_gain_and_jy_native_volume",
            "bgm_mode": "constant_bed_-22dB_eq_2200Hz_-3.5dB_no_ducking_jy_native_volume",
            "inner_vo_count": len(vo_cues),
            "inner_vo_mp4_bus_fx": "single_bus_pass_hp240+lp5600+eq900(-1.8dB)+eq2600(+2.5dB)+stereo_multitap_reverb(dry0.68/wet0.52)",
            "inner_vo_jianying_mode": "single_dry_bus_wav_plus_native_AudioSceneEffectType.回音(35,28)",
        },
        "total_duration_sec": round(final_mp4_dur, 3),
        "video_spec": "768x1344 @ 24fps H.264 CRF18 + AAC 192k 48kHz stereo",
        "loudness": fm,
        "packs": [
            {k: v for k, v in p.items() if k not in ("v_path", "a_path", "jy_a_path")}
            for p in timeline_packs
        ],
        "vo_cues": [
            {k: v for k, v in c.items() if k != "dry_wav"}
            for c in vo_cues
        ],
        "subtitle_count": len(subtitles),
        "char_intros": [
            {
                "char_key": c["char_key"],
                "gid": c["gid"],
                "name": c["name"],
                "tagline": c["tagline"],
                "start": c["start"],
                "end": c["end"],
                "duration": round(c["end"] - c["start"], 2),
                "accent_hex": c["accent_hex"],
            }
            for c in CHAR_INTRO_CARDS
        ],
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    if not args.keep_work and WORK_DIR.exists():
        shutil.rmtree(WORK_DIR, ignore_errors=True)
    print("=== 全部总装完成！ ===")


if __name__ == "__main__":
    main()
