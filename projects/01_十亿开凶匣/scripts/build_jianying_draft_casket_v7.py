#!/usr/bin/env python3
"""
一键生成《十亿开凶匣_EP01_v7红果终极精剪版》可编辑剪映专业版 7.6 多轨草稿
严格执行 v7.0 工业规范：
  1. 全部 4 处剪辑切点急救（V04->V05 闪电白闪+脆雷、V05 1.85s 截断留救场时间、
     V07B->V08 插入 S08A 1.35s 震惊呆滞软跪反应镜 Reaction Shot、V08 选用室内无穿帮且磕头后抬头的 V08_r2 无缝接 V09）
  2. 3 层补缺混音（保留原生人声/主撞击 + 全片 -25dB 统一暴雨底噪 + 闪电真闷雷 + V06 0.45s 静音心跳 + V07A 战鼓炸进）
  3. 不硬贴脚本死字幕（保留片尾暗金落版，对白请进剪映点「文本 -> 识别字幕」自动对齐真实人声！）
"""
import argparse, os, subprocess
from pathlib import Path
import pyJianYingDraft as draft
from pyJianYingDraft import (
    AudioSegment, ClipSettings, DraftFolder, TextBorder, TextSegment,
    TextStyle, Timerange, TrackSpec, TrackType, VideoSegment,
)

ROOT = Path(__file__).resolve().parent.parent
V4_DIR = ROOT / "outputs" / "planA_videos_r2v_v4"
V5_DIR = ROOT / "outputs" / "planA_videos_r2v_v5"
V7_DIR = ROOT / "outputs" / "planA_videos_r2v_v7"
AUDIO_DIR = ROOT / "assets" / "audio"
TMP_DIR = ROOT / "outputs" / "build_tmp_v7"
DEFAULT_JY_ROOT = Path(os.environ.get("LOCALAPPDATA", r"C:\Users\fangy\AppData\Local")) / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft"
SEC = 1_000_000


def tr(start_s: float, dur_s: float) -> Timerange:
    return Timerange(int(round(start_s * SEC)), int(round(dur_s * SEC)))


def ensure_lightning_flash() -> Path:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    fp = TMP_DIR / "lightning_flash_012s.mp4"
    if not fp.exists():
        # 0.12s cold blue-white lightning flash frame for V04->V05 cut masking
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0xDCEEFF:s=1080x1920:r=30:d=0.12",
            "-vf", "fade=t=out:st=0.04:d=0.08:color=black",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(fp),
        ], check=True, capture_output=True)
    return fp


def add_audio_clip(script, track: str, fp: Path, src_s: float, dst_s: float, dur: float, vol: float, fi: float = 0.08, fo: float = 0.18):
    if not fp.exists():
        print(f"  [WARN] 跳过缺失音频: {fp}")
        return
    mat = draft.AudioMaterial(str(fp))
    avail = max(0.0, mat.duration / SEC - src_s)
    use_dur = min(dur, avail)
    if use_dur <= 0.05:
        return
    seg = AudioSegment(mat, tr(dst_s, use_dur), source_timerange=tr(src_s, use_dur), volume=vol)
    if fi > 0 or fo > 0:
        seg.add_fade(int(min(fi, use_dur * 0.4) * SEC), int(min(fo, use_dur * 0.4) * SEC))
    script.add_segment(seg, track)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft-root", type=Path, default=DEFAULT_JY_ROOT)
    ap.add_argument("--draft-name", default="十亿开凶匣_EP01_v7红果终极精剪版")
    args = ap.parse_args()

    flash_mp4 = ensure_lightning_flash()

    # 11 镜主线（含 V04->V05 闪电白闪过渡 + V07C 震惊呆滞软跪反应镜 Reaction Shot！）
    # (镜号, 绝对路径, 素材入点s, 截取时长s, 原声音量, 音频淡入出s)
    SHOT_PLAN = [
        ("V01_绕室",    V5_DIR / "M01_侧绕_90度弧线环绕_r1_s202701.mp4",     0.05, 3.55, 1.00, 0.10),
        ("V02_激将",    V7_DIR / "V02_动作嵌套激将_r2_s83251442.mp4",       0.05, 3.60, 1.00, 0.10),
        ("V03_反打撕封", V5_DIR / "M03_反打_180度门向撕封_r1_s202801.mp4",    0.05, 2.85, 1.00, 0.08),
        ("V04_接力击飞", V7_DIR / "V04_尾帧接力破匣击飞_r1_s202801.mp4",     0.05, 3.45, 1.00, 0.08),
        ("FLASH",       flash_mp4,                                         0.00, 0.12, 0.00, 0.00),
        ("V05_绝境POV", V7_DIR / "V05_绝境俯冲POV_r1_s202901.mp4",          0.05, 1.85, 1.00, 0.08),
        ("V06_疾冲拔剑", V5_DIR / "M06_新_疾冲拔簪化剑_r1_s202701.mp4",      0.05, 1.65, 0.85, 0.06),
        ("V07A_蓄力斩龙", V7_DIR / "V07A_蓄力横斩龙头_r1_s203001.mp4",       0.05, 2.15, 0.95, 0.06),
        ("V07B_踏裂封匣", V7_DIR / "V07B_腾空踏裂镇匣_r1_s203101.mp4",       0.05, 2.85, 0.95, 0.08),
        ("V07C_震惊反应", V4_DIR / "S08A_v4快节奏瘫跪反应_r1_s203901.mp4",    0.15, 1.45, 0.25, 0.12),
        ("V08_高跟求饶", V7_DIR / "V08_高跟压手剧烈求饶_r2_s27911049.mp4",   0.05, 3.60, 1.00, 0.10),
        ("V09_逼问劈屏", V7_DIR / "V09_过肩逼问横剑劈屏_r1_s203301.mp4",     0.05, 5.00, 1.00, 0.10),
    ]

    args.draft_root.mkdir(parents=True, exist_ok=True)
    df = DraftFolder(str(args.draft_root))
    script = df.create_draft(args.draft_name, 1080, 1920, fps=30, maintrack_adsorb=True, allow_replace=True)

    script.append_track(TrackSpec(TrackType.video, "主画面_v7精剪"))
    script.append_track(TrackSpec(TrackType.video, "备选镜头_静音备用", mute=True))
    script.append_track(TrackSpec(TrackType.audio, "Layer2_暴雨环境底噪"))
    script.append_track(TrackSpec(TrackType.audio, "Layer3_精准雷声心跳点缀"))
    script.append_track(TrackSpec(TrackType.audio, "Layer3_节奏BGM"))
    script.append_track(TrackSpec(TrackType.text,  "片尾主标题"))
    script.append_track(TrackSpec(TrackType.text,  "片尾副标题"))

    spans: dict[str, tuple[float, float]] = {}
    cur_t = 0.0
    print("=== 写入 v7.0 主画面时间线 ===")
    for sid, vp, src_in, dur, vol, afade in SHOT_PLAN:
        assert vp.exists(), f"缺少素材: {vp}"
        vmat = draft.VideoMaterial(str(vp))
        use_dur = min(dur, max(0.05, vmat.duration / SEC - src_in))
        vseg = VideoSegment(vmat, tr(cur_t, use_dur), source_timerange=tr(src_in, use_dur), volume=vol)
        if afade > 0 and vol > 0:
            vseg.add_fade(int(afade * SEC), int(afade * SEC))
        script.add_segment(vseg, "主画面_v7精剪")
        spans[sid] = (cur_t, cur_t + use_dur)
        print(f"  {sid:12s} | {cur_t:5.2f}s -> {cur_t+use_dur:5.2f}s ({use_dur:.2f}s) | {vp.name}")
        cur_t += use_dur

    film_end = cur_t
    title_dur = 2.6

    # 片尾暗金断章落版（对白字幕不硬写，请进剪映点「文本 -> 识别字幕」精准匹配语音！）
    script.add_segment(TextSegment(
        "十 亿 开 凶 匣", tr(film_end + 0.12, title_dur - 0.15),
        style=TextStyle(size=14.0, bold=True, color=(0.90, 0.74, 0.38), align=1, letter_spacing=8),
        border=TextBorder(alpha=0.9, color=(0.0, 0.0, 0.0), width=20.0),
        clip_settings=ClipSettings(transform_y=0.06),
    ), "片尾主标题")
    script.add_segment(TextSegment(
        "EP.01 · 血 印 之 始", tr(film_end + 0.42, title_dur - 0.45),
        style=TextStyle(size=6.5, bold=False, color=(0.78, 0.74, 0.68), align=1, letter_spacing=5),
        clip_settings=ClipSettings(transform_y=-0.10),
    ), "片尾副标题")

    # === Layer 2：统一室内暴雨环境底噪（-25 dB 轻铺，在 V06 静音心跳处一刀切断！） ===
    rain_fp = AUDIO_DIR / "03_环境底噪_Ambience" / "rain_long_ambience_持续阴雨底噪.mp3"
    v06_s, v06_e = spans["V06_疾冲拔剑"]
    v07a_s, _ = spans["V07A_蓄力斩龙"]
    v07c_s, v07c_e = spans["V07C_震惊反应"]
    add_audio_clip(script, "Layer2_暴雨环境底噪", rain_fp, 0.0, 0.0, v06_s - 0.05, vol=0.14, fi=0.25, fo=0.12)
    add_audio_clip(script, "Layer2_暴雨环境底噪", rain_fp, 8.0, v07c_s, film_end - v07c_s + 0.3, vol=0.14, fi=0.20, fo=0.35)

    # === Layer 3A：精准补缺雷声 & 纯剪辑情绪重音（绝不叠假爆炸！） ===
    add_audio_clip(script, "Layer3_精准雷声心跳点缀", AUDIO_DIR / "03_环境底噪_Ambience" / "thunder_rumble_远雷低沉滚动.mp3", 0.0, 0.35, 3.2, vol=0.32, fi=0.15, fo=0.4)
    add_audio_clip(script, "Layer3_精准雷声心跳点缀", AUDIO_DIR / "02_刀剑与法术_SFX_Xianxia" / "thunder_crack_massive_天劫惊雷炸响.wav", 0.0, spans["FLASH"][0] - 0.05, 1.8, vol=0.40, fi=0.02, fo=0.5)
    add_audio_clip(script, "Layer3_精准雷声心跳点缀", AUDIO_DIR / "01_转场与重音_SFX_Transitions" / "heartbeat_suspense_静音段压迫心跳.mp3", 0.0, v06_s, 0.9, vol=0.55, fi=0.02, fo=0.2)
    add_audio_clip(script, "Layer3_精准雷声心跳点缀", AUDIO_DIR / "01_转场与重音_SFX_Transitions" / "drum_massive_震撼巨鼓单敲_反派震惊.wav", 0.0, v07c_s, 1.4, vol=0.38, fi=0.02, fo=0.4)
    add_audio_clip(script, "Layer3_精准雷声心跳点缀", AUDIO_DIR / "01_转场与重音_SFX_Transitions" / "boom_drop_结局黑屏低音炮.wav", 0.0, film_end - 0.05, 2.4, vol=0.72, fi=0.02, fo=0.6)

    # === Layer 3B：节奏 BGM（前半暗涌压低 -> V06 一刀静音 -> V07A 挥剑炸进战鼓 -> V07C 骤收 -> 结尾低暗铺底） ===
    bgm_dark = AUDIO_DIR / "04_常用配乐_BGM" / "BGM_04_暗黑压抑铺垫_Silent_Descent.mp3"
    bgm_drum = AUDIO_DIR / "04_常用配乐_BGM" / "BGM_01_高燃战鼓爆发_Epical_Drums_01.mp3"
    add_audio_clip(script, "Layer3_节奏BGM", bgm_dark, 2.0, 0.0, v06_s - 0.08, vol=0.16, fi=0.3, fo=0.15)
    add_audio_clip(script, "Layer3_节奏BGM", bgm_drum, 0.0, v07a_s + 0.25, v07c_s - (v07a_s + 0.25), vol=0.32, fi=0.08, fo=0.25)
    add_audio_clip(script, "Layer3_节奏BGM", bgm_dark, 18.0, v07c_e, film_end - v07c_e, vol=0.15, fi=0.25, fo=0.20)

    # === 备用轨（片尾 4 秒后摆好全部 r2 候选卡，随时拖拽替换） ===
    alt_t = film_end + title_dur + 4.0
    for apath in [
        V5_DIR / "M01_侧绕_90度弧线环绕_r2_s44121943.mp4",
        V7_DIR / "V02_动作嵌套激将_r1_s202701.mp4",
        V5_DIR / "M03_反打_180度门向撕封_r2_s25999381.mp4",
        V7_DIR / "V04_尾帧接力破匣击飞_r2_s20386997.mp4",
        V7_DIR / "V07A_蓄力横斩龙头_r2_s55303103.mp4",
        V7_DIR / "V07B_腾空踏裂镇匣_r2_s9482285.mp4",
        V7_DIR / "V09_过肩逼问横剑劈屏_r2_s92492825.mp4",
    ]:
        if apath.exists():
            amat = draft.VideoMaterial(str(apath))
            adur = amat.duration / SEC
            script.add_segment(VideoSegment(amat, tr(alt_t, adur), volume=1.0), "备选镜头_静音备用")
            alt_t += adur + 0.8

    script.save()
    print(f"\n[DONE] 剪映专业版 7.6 草稿已生成: {args.draft_root / args.draft_name}")
    print(f"       正片总长: {film_end:.2f}s | 含片尾落版: {film_end + title_dur:.2f}s")


if __name__ == "__main__":
    main()
