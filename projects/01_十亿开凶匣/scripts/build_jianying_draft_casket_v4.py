#!/usr/bin/env python3
"""
一键生成《十亿开凶匣_EP01_v4红果快节奏》可编辑剪映专业版多轨草稿工程
输出至：C:/Users/fangy/AppData/Local/JianyingPro/User Data/Projects/com.lveditor.draft/十亿开凶匣_EP01_v4红果快节奏
"""
import argparse
import os
from pathlib import Path
import pyJianYingDraft as draft
from pyJianYingDraft import (
    AudioSegment,
    ClipSettings,
    DraftFolder,
    TextBorder,
    TextSegment,
    TextStyle,
    Timerange,
    TrackSpec,
    TrackType,
    VideoSegment,
)

ROOT = Path(__file__).resolve().parent.parent
V4_DIR = ROOT / "outputs" / "planA_videos_r2v_v4"
AUDIO_DIR = ROOT / "assets" / "audio"
DEFAULT_JY_ROOT = Path(os.environ.get("LOCALAPPDATA", r"C:\Users\fangy\AppData\Local")) / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft"

SEC = 1_000_000  # 1s in microseconds


def tr(start_s: float, dur_s: float) -> Timerange:
    return Timerange(int(round(start_s * SEC)), int(round(dur_s * SEC)))


def add_sfx(script, track_name: str, rel_path: str, target_start: float, max_dur: float, vol: float = 0.6, fade_in: float = 0.0, fade_out: float = 0.2):
    fp = AUDIO_DIR / rel_path
    if not fp.exists():
        print(f"  [WARN] 缺少音效跳过: {fp}")
        return
    mat = draft.AudioMaterial(str(fp))
    mat_dur_s = mat.duration / SEC
    use_dur = min(max_dur, mat_dur_s)
    if use_dur <= 0.05:
        return
    seg = AudioSegment(mat, tr(target_start, use_dur), source_timerange=tr(0.0, use_dur), volume=vol)
    if fade_in > 0 or fade_out > 0:
        fi = min(fade_in, use_dur * 0.4)
        fo = min(fade_out, use_dur * 0.4)
        seg.add_fade(int(fi * SEC), int(fo * SEC))
    script.add_segment(seg, track_name)


def add_bgm_slice(script, track_name: str, rel_path: str, src_start: float, target_start: float, dur: float, vol: float, fade_in: float = 0.3, fade_out: float = 0.4):
    fp = AUDIO_DIR / rel_path
    if not fp.exists():
        print(f"  [WARN] 缺少 BGM 跳过: {fp}")
        return
    mat = draft.AudioMaterial(str(fp))
    mat_dur_s = mat.duration / SEC
    src_s = min(src_start, max(0.0, mat_dur_s - 0.5))
    use_dur = min(dur, mat_dur_s - src_s)
    seg = AudioSegment(mat, tr(target_start, use_dur), source_timerange=tr(src_s, use_dur), volume=vol)
    seg.add_fade(int(min(fade_in, use_dur * 0.4) * SEC), int(min(fade_out, use_dur * 0.4) * SEC))
    script.add_segment(seg, track_name)


def main():
    ap = argparse.ArgumentParser(description="生成《十亿开凶匣》剪映专业版可编辑多轨草稿")
    ap.add_argument("--draft-root", type=Path, default=DEFAULT_JY_ROOT)
    ap.add_argument("--draft-name", default="十亿开凶匣_EP01_v4红果快节奏")
    args = ap.parse_args()

    # 13 镜主线排布：(镜号, 文件名, 素材入点s, 截取时长s, 原声音量, 字幕文本)
    SHOT_PLAN = [
        ("S01A", "S01A_v4开篇全景挑衅_r1_s203101.mp4", 0.05, 2.95, 1.00, "十个亿！这只古匣我林少包了！"),
        ("S01B", "S01B_v4快节奏挑衅_r1_s202701.mp4", 0.15, 3.45, 1.00, "怎么，一个穷酸修复师，也想截胡？"),
        ("S02A", "S02A_v4快节奏冷警告_r1_s202801.mp4", 0.05, 2.95, 1.00, "林少，匣里镇着江城百年前的怨煞！"),
        ("S02B", "S02B_v4凶匣渗雾警告_r1_s203201.mp4", 0.05, 2.95, 1.00, "钱可以花，封条一撕，神仙也救不了你！"),
        ("S03",  "S03_v4快节奏撕封开匣_r1_s203301.mp4", 0.05, 3.65, 1.00, "装神弄鬼吓唬谁呢？给我开！"),
        ("S04",  "S04_v4快节奏金瞳觉醒_r1_s203601.mp4", 0.05, 2.55, 0.70, ""),
        ("S05",  "S05_v4快节奏煞气反噬_r1_s203401.mp4", 0.05, 4.30, 1.00, "啊——什么鬼东西！滚开！救命啊！"),
        ("S06",  "S06_v4快节奏拔簪出鞘_r1_s203701.mp4", 0.10, 3.45, 0.85, ""),
        ("S07",  "S07_v4快节奏法阵镇压_r1_s203801.mp4", 0.05, 4.20, 0.85, ""),
        ("S08A", "S08A_v4快节奏瘫跪反应_r1_s203901.mp4", 0.10, 2.25, 0.80, ""),
        ("S08B", "S08B_v4快节奏崩溃求饶_r1_s202901.mp4", 0.05, 3.60, 1.00, "大师饶命！二十亿我都给，求您收手！"),
        ("S09",  "S09_v4快节奏高跟逼近_r1_s203501.mp4", 0.05, 2.90, 1.00, "林家的臭钱，我一分不要。"),
        ("S10",  "S10_v4快节奏血印绝杀_r1_s203001.mp4", 0.05, 5.75, 1.00, "我要的，是你们林家十年前偷走的那半块——血印！"),
    ]

    args.draft_root.mkdir(parents=True, exist_ok=True)
    df = DraftFolder(str(args.draft_root))
    script = df.create_draft(args.draft_name, 1080, 1920, fps=30, maintrack_adsorb=True, allow_replace=True)

    # 创建清晰可读的多轨结构
    script.append_track(TrackSpec(TrackType.video, "主画面_13镜"))
    script.append_track(TrackSpec(TrackType.video, "备选镜头_r2", mute=True))
    script.append_track(TrackSpec(TrackType.audio, "BGM_配乐"))
    script.append_track(TrackSpec(TrackType.audio, "Ambience_暴雨底噪"))
    script.append_track(TrackSpec(TrackType.audio, "SFX_转场重音A"))
    script.append_track(TrackSpec(TrackType.audio, "SFX_法术打击B"))
    script.append_track(TrackSpec(TrackType.text, "字幕_对白"))
    script.append_track(TrackSpec(TrackType.text, "片尾落版"))

    sub_style = TextStyle(size=7.2, bold=True, color=(1.0, 0.98, 0.92), align=1, auto_wrapping=True, max_line_width=0.86)
    sub_border = TextBorder(alpha=0.95, color=(0.05, 0.03, 0.03), width=35.0)
    sub_clip = ClipSettings(transform_y=-0.72)

    shot_spans: dict[str, tuple[float, float]] = {}
    cur_t = 0.0
    print("=== 写入 13 镜主画面与字幕 ===")
    for sid, fname, src_in, dur, vol, sub_txt in SHOT_PLAN:
        vp = V4_DIR / fname
        if not vp.exists():
            raise FileNotFoundError(f"缺少镜头素材: {vp}")
        vmat = draft.VideoMaterial(str(vp))
        max_avail = (vmat.duration / SEC) - src_in
        use_dur = min(dur, max_avail)
        vseg = VideoSegment(vmat, tr(cur_t, use_dur), source_timerange=tr(src_in, use_dur), volume=vol)
        script.add_segment(vseg, "主画面_13镜")
        shot_spans[sid] = (cur_t, cur_t + use_dur)
        print(f"  {sid:4s} | {cur_t:5.2f}s -> {cur_t+use_dur:5.2f}s ({use_dur:.2f}s) | {fname}")

        if sub_txt:
            sub_start = cur_t + 0.08
            sub_dur = max(0.8, use_dur - 0.18)
            tseg = TextSegment(sub_txt, tr(sub_start, sub_dur), style=sub_style, border=sub_border, clip_settings=sub_clip)
            script.add_segment(tseg, "字幕_对白")
        cur_t += use_dur

    film_end = cur_t
    title_dur = 3.2
    total_end = film_end + title_dur

    # 片尾暗金断章标题（黑场自带，无需额外黑底视频）
    t_main = TextSegment(
        "十 亿 开 凶 匣",
        tr(film_end + 0.15, title_dur - 0.2),
        style=TextStyle(size=14.0, bold=True, color=(0.88, 0.72, 0.36), align=1, letter_spacing=8),
        border=TextBorder(alpha=0.9, color=(0.0, 0.0, 0.0), width=20.0),
        clip_settings=ClipSettings(transform_y=0.06),
    )
    t_sub = TextSegment(
        "EP.01 · 血 印 之 始",
        tr(film_end + 0.45, title_dur - 0.5),
        style=TextStyle(size=6.5, bold=False, color=(0.78, 0.74, 0.68), align=1, letter_spacing=5),
        clip_settings=ClipSettings(transform_y=-0.10),
    )
    script.add_segment(t_main, "片尾落版")
    script.add_segment(t_sub, "字幕_对白")

    # 在备选轨（52s 以后）摆上 r2 备选卡，方便导演随时拖去替换
    alt_t = total_end + 4.0
    for alt_name in ("S01B_v4快节奏挑衅_r2_s84411922.mp4", "S02A_v4快节奏冷警告_r2_s65822217.mp4"):
        ap_path = V4_DIR / alt_name
        if ap_path.exists():
            amat = draft.VideoMaterial(str(ap_path))
            adur = amat.duration / SEC
            aseg = VideoSegment(amat, tr(alt_t, adur), volume=1.0)
            script.add_segment(aseg, "备选镜头_r2")
            alt_t += adur + 1.0

    # --- 音轨 1：BGM 配乐（S04 精准静音断拍！）---
    s04_in, s04_out = shot_spans["S04"]
    s05_in, _ = shot_spans["S05"]
    s07_in, _ = shot_spans["S07"]
    s09_in, _ = shot_spans["S09"]
    add_bgm_slice(script, "BGM_配乐", "04_常用配乐_BGM/BGM_06_悬疑暗流涌动_Echoes.mp3", 2.0, 0.0, s04_in - 0.05, vol=0.22, fade_in=0.4, fade_out=0.15)
    add_bgm_slice(script, "BGM_配乐", "04_常用配乐_BGM/BGM_01_高燃战鼓爆发_Epical_Drums_01.mp3", 0.0, s05_in, s07_in - s05_in, vol=0.22, fade_in=0.15, fade_out=0.05)
    add_bgm_slice(script, "BGM_配乐", "04_常用配乐_BGM/BGM_01_高燃战鼓爆发_Epical_Drums_01.mp3", s07_in - s05_in, s07_in, s09_in - s07_in, vol=0.34, fade_in=0.05, fade_out=0.5)
    add_bgm_slice(script, "BGM_配乐", "04_常用配乐_BGM/BGM_04_暗黑压抑铺垫_Silent_Descent.mp3", 5.0, s09_in, total_end - s09_in, vol=0.18, fade_in=0.3, fade_out=1.2)

    # --- 音轨 2：暴雨环境底噪（S04 同步断音）---
    add_bgm_slice(script, "Ambience_暴雨底噪", "03_环境底噪_Ambience/rain_thunder_storm_暴雨雷鸣底噪.mp3", 0.0, 0.0, s04_in - 0.05, vol=0.10, fade_in=0.3, fade_out=0.1)
    add_bgm_slice(script, "Ambience_暴雨底噪", "03_环境底噪_Ambience/rain_long_ambience_持续阴雨底噪.mp3", 10.0, s05_in, film_end - s05_in, vol=0.08, fade_in=0.2, fade_out=0.4)

    # --- 音轨 3 & 4：电影级转场与高光重音卡点 ---
    s03_in, s03_out = shot_spans["S03"]
    s06_in, s06_out = shot_spans["S06"]
    s08a_in, _ = shot_spans["S08A"]
    s10_in, s10_out = shot_spans["S10"]

    add_sfx(script, "SFX_转场重音A", "01_转场与重音_SFX_Transitions/reverse_whoosh_long_长倒吸气卡静音.wav", max(0.0, s03_out - 1.15), 1.2, vol=0.50, fade_out=0.05)
    add_sfx(script, "SFX_转场重音A", "01_转场与重音_SFX_Transitions/heartbeat_suspense_静音段压迫心跳.mp3", s04_in + 0.05, s04_out - s04_in - 0.05, vol=0.68, fade_in=0.05, fade_out=0.15)
    add_sfx(script, "SFX_法术打击B", "02_刀剑与法术_SFX_Xianxia/explosion_epic_大招爆破轰鸣.mp3", s05_in, 2.8, vol=0.52, fade_out=0.4)
    add_sfx(script, "SFX_法术打击B", "02_刀剑与法术_SFX_Xianxia/metal_hit_massive_重剑金鸣回响.wav", s06_in + 0.35, 2.2, vol=0.48, fade_out=0.3)
    add_sfx(script, "SFX_转场重音A", "01_转场与重音_SFX_Transitions/riser_2s_strong_觉醒前强蓄力.wav", max(s06_in, s06_out - 2.0), 2.05, vol=0.52, fade_out=0.05)
    add_sfx(script, "SFX_法术打击B", "02_刀剑与法术_SFX_Xianxia/magic_materialise_法阵凝聚成形.wav", s07_in, 1.2, vol=0.58, fade_out=0.1)
    add_sfx(script, "SFX_转场重音A", "02_刀剑与法术_SFX_Xianxia/ground_rumble_大地剧震低鸣.wav", s07_in + 0.3, 3.6, vol=0.40, fade_out=0.5)
    add_sfx(script, "SFX_法术打击B", "01_转场与重音_SFX_Transitions/drum_massive_震撼巨鼓单敲_反派震惊.wav", s08a_in, 2.1, vol=0.62, fade_out=0.3)
    add_sfx(script, "SFX_法术打击B", "02_刀剑与法术_SFX_Xianxia/sword_slash_swoosh_剑气挥斩破空.mp3", s10_out - 0.95, 1.3, vol=0.72, fade_out=0.15)
    add_sfx(script, "SFX_转场重音A", "01_转场与重音_SFX_Transitions/boom_drop_结局黑屏低音炮.wav", film_end, 3.1, vol=0.68, fade_out=0.6)

    script.save()
    out_dir = args.draft_root / args.draft_name
    print(f"\n[OK] 剪映多轨草稿已生成: {out_dir}")
    print(f"     正片时长: {film_end:.2f}s + 落版 {title_dur:.2f}s = {total_end:.2f}s（52s 后附带 2 条 r2 备选卡）")


if __name__ == "__main__":
    main()
