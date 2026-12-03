#!/usr/bin/env python3
"""红果 AI 短剧 v9.1 跨集通用剪映 5.9 多轨草稿生成器（shared_scripts/build_jianying_draft.py）。
功能：
1. 自动从 storyboard.json + series_bible.json + videos/ 生成原生可编辑剪映 5.9 专业版多轨草稿；
2. 音画专业分轨：主视频轨（静音）+ H3 原生对白轨（完整 L-cut 延展）+ 心声配音母带轨 + 原生动作 SFX 轨（不加 BGM，留给导演自选）；
3. 自动为每位主角首次清晰出场叠印经典国风竖排名字介绍花字（Aa剑豪体大字 + 思源中宋身份称号 + 水墨晕开/渐隐动效）；
4. 自动铺设底部安全区对白/心声区分色字幕轨，并生成高清封面图 draft_cover.jpg。
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from PIL import Image
import pyJianYingDraft as draft
from pyJianYingDraft import (
    AudioMaterial, AudioSegment, ClipSettings, DraftFolder, FontType,
    TextBackground, TextBorder, TextIntro, TextOutro, TextSegment,
    TextShadow, TextStyle, Timerange, TrackSpec, TrackType, VideoMaterial, VideoSegment,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble_final_cut as afc

SEC = 1_000_000
DEFAULT_JY_ROOT = (
    Path(os.environ.get("LOCALAPPDATA", r"C:\Users\fangy\AppData\Local"))
    / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft"
)

# 通用国风出场花字默认回退色板（优先读取 series_bible.json 的 characters[cid].card_palette，严禁硬编码单剧角色称号）
DEFAULT_CHAR_PALETTES = [
    {"name_color": (1.00, 0.92, 0.90), "sub_color": (0.95, 0.82, 0.62), "side": "right"},
    {"name_color": (0.88, 0.96, 1.00), "sub_color": (0.84, 0.78, 0.58), "side": "left"},
    {"name_color": (1.00, 0.86, 0.52), "sub_color": (0.98, 0.95, 0.88), "side": "right"},
    {"name_color": (0.92, 0.96, 0.88), "sub_color": (0.86, 0.82, 0.68), "side": "left"},
]


def tr(start_s: float, dur_s: float) -> Timerange:
    return Timerange(int(round(max(0.0, start_s) * SEC)), int(round(max(0.05, dur_s) * SEC)))


def load_bible(cfg: dict, work_root: Path) -> dict:
    rel = cfg.get("series_bible", "series_bible.json")
    for p in (work_root / rel, work_root.parent / rel, work_root / "series_bible.json"):
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return {}


def extract_wav(src: Path, dst: Path, start_s: float, dur_s: float) -> float:
    if not src.exists():
        return 0.0
    if src.suffix.lower() == ".mp4" and not afc.has_audio_stream(src):
        return 0.0
    src_dur = afc.probe_dur(src)
    st = min(start_s, max(0.0, src_dur - 0.1))
    use_d = min(dur_s, max(0.05, src_dur - st))
    if use_d < 0.06:
        return 0.0
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{st:.3f}", "-i", str(src),
        "-t", f"{use_d:.3f}", "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(dst),
    ], check=True)
    return afc.probe_dur(dst) if dst.exists() else 0.0


def add_audio_safe(script, track: str, wav_p: Path, dst_s: float, max_dur: float, vol: float, fi: float = 0.04, fo: float = 0.08) -> None:
    if not wav_p.exists() or max_dur < 0.06:
        return
    mat = AudioMaterial(str(wav_p))
    use_d = min(max_dur, mat.duration / SEC)
    if use_d < 0.06:
        return
    seg = AudioSegment(mat, tr(dst_s, use_d), source_timerange=tr(0.0, use_d), volume=vol)
    seg.add_fade(int(min(fi, use_d * 0.35) * SEC), int(min(fo, use_d * 0.35) * SEC))
    script.add_segment(seg, track)


def detect_character_intros(scenes: list[dict], spans: dict[str, tuple[float, float]], bible: dict) -> list[dict]:
    """自动寻找每位主角的首次清晰中近景/特写镜头（避开远景 WS），生成经典竖排国风出场介绍配置。"""
    chars = bible.get("characters", {})
    seen, intros = set(), []
    for idx, s in enumerate(scenes):
        subj = str(s.get("subject", ""))
        if not subj or subj.startswith("prop_") or subj in seen or subj not in chars:
            continue
        # 优先在清晰中近景/近景/特写（MS/MCU/CU）出场，若后面 3 镜内有更清晰近景则跳过远景 WS
        if s.get("shot_size") in ("WS", "MLS"):
            has_close_soon = any(
                scenes[j].get("subject") == subj and scenes[j].get("shot_size") in ("MS", "MCU", "CU")
                for j in range(idx + 1, min(len(scenes), idx + 5))
            )
            if has_close_soon:
                continue
        # 若该角色首次中景极短（<2.0s）且紧接着下一镜就是她的近景特写（如 S06 -> S07），落在下一镜更大气
        sid = s["shot"]
        st, ed = spans[sid]
        if (ed - st) < 2.0 and idx + 1 < len(scenes):
            nxt = scenes[idx + 1]
            if nxt.get("subject") == subj and nxt.get("shot_size") in ("MCU", "CU"):
                sid = nxt["shot"]
                st, ed = spans[sid]
        seen.add(subj)
        c_meta = chars[subj]
        fallback_pal = DEFAULT_CHAR_PALETTES[len(intros) % len(DEFAULT_CHAR_PALETTES)]
        raw_pal = c_meta.get("card_palette") if isinstance(c_meta.get("card_palette"), dict) else {}

        def _rgb(val, default_rgb):
            if isinstance(val, (list, tuple)) and len(val) == 3:
                return tuple(float(x) for x in val)
            return default_rgb

        title_fallback = str(c_meta.get("title") or c_meta.get("short", "")).split("，")[0][:10] or "主要角色"
        pal = {
            "title": str(raw_pal.get("title") or title_fallback),
            "name_color": _rgb(raw_pal.get("name_color"), fallback_pal["name_color"]),
            "sub_color": _rgb(raw_pal.get("sub_color"), fallback_pal["sub_color"]),
            "side": str(raw_pal.get("side") or fallback_pal["side"]),
        }
        name_cn = c_meta.get("name_cn", subj)
        dur = max(1.45, min(2.35, (ed - st) - 0.16))
        intros.append({
            "subject": subj, "shot": sid, "name": name_cn, "title": pal["title"],
            "start": st + 0.08, "dur": dur, "side": pal["side"],
            "name_color": pal["name_color"], "sub_color": pal["sub_color"],
        })
    return intros


def add_char_intro_cards(script, intros: list[dict]) -> None:
    """在独立文本轨叠加经典国风竖排人物出场介绍（大号书法名 + 侧边暗墨身份签 + 水墨晕开/渐隐）。"""
    for item in intros:
        is_right = (item["side"] == "right")
        nx = 0.62 if is_right else -0.62
        sx = 0.42 if is_right else -0.42
        ny, sy = 0.34, 0.24
        t_rg = tr(item["start"], item["dur"])
        t_sub = tr(item["start"] + 0.12, max(1.2, item["dur"] - 0.12))

        name_seg = TextSegment(
            item["name"], t_rg,
            font=FontType.Aa剑豪体,
            style=TextStyle(size=15.5, bold=True, color=item["name_color"], align=1, vertical=True, letter_spacing=6),
            border=TextBorder(alpha=0.92, color=(0.06, 0.06, 0.08), width=26.0),
            shadow=TextShadow(alpha=0.75, color=(0.0, 0.0, 0.0), diffuse=22.0, distance=6.0, angle=-45.0),
            clip_settings=ClipSettings(transform_x=nx, transform_y=ny),
        )
        name_seg.add_animation(TextIntro.水墨晕开, "0.45s")
        name_seg.add_animation(TextOutro.渐隐, "0.35s")
        script.add_segment(name_seg, "人物出场_名字大字")

        sub_seg = TextSegment(
            f"「{item['title']}」", t_sub,
            font=FontType.思源中宋,
            style=TextStyle(size=5.4, bold=False, color=item["sub_color"], align=1, vertical=True, letter_spacing=3),
            border=TextBorder(alpha=0.85, color=(0.05, 0.05, 0.07), width=14.0),
            background=TextBackground(color="#12141C", style=1, alpha=0.58, round_radius=0.18, height=0.12, width=0.16),
            clip_settings=ClipSettings(transform_x=sx, transform_y=sy),
        )
        sub_seg.add_animation(TextIntro.水墨晕开, "0.40s")
        sub_seg.add_animation(TextOutro.渐隐, "0.35s")
        script.add_segment(sub_seg, "人物出场_身份称号")


def main() -> None:
    ap = argparse.ArgumentParser(description="红果 AI 短剧 v9.4 剪映 5.9 原生多轨草稿生成器（音频卫生版 · 不含 BGM）")
    ap.add_argument("config", type=Path, help="项目 storyboard.json 路径")
    ap.add_argument("--video-dir", type=Path, default=None, help="视频目录（默认 <config同级>/videos）")
    ap.add_argument("--audio-rules", type=Path, default=None, help="逐镜音频卫生规则 JSON（默认自动读取 <video-dir>/audio_clean_rules.json）")
    ap.add_argument("--vo-blocks", type=Path, default=None, help="连续心声母带清单 JSON（如 seed_audio_v1/manifest.json）")
    ap.add_argument("--draft-root", type=Path, default=DEFAULT_JY_ROOT, help="剪映 5.9 草稿根目录")
    ap.add_argument("--draft-name", default="", help="草稿名称（默认 <剧名>_<集数>_精剪无BGM）")
    ap.add_argument("--no-subtitles", action="store_true", help="不生成台词字幕轨")
    args = ap.parse_args()

    cfg_path = args.config.resolve()
    work_root = cfg_path.parent
    video_dir = args.video_dir or (work_root / "videos")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    bible = load_bible(cfg, work_root)
    scenes = cfg.get("scenes", [])
    fps = int(cfg.get("fps", 24))
    ep = cfg.get("episode", "EP01")
    proj = cfg.get("project", work_root.name)
    draft_name = args.draft_name or f"{proj}_{ep}_v9精剪无BGM"

    rules = afc.load_audio_rules(video_dir, args.audio_rules)
    shot_rules = rules.get("shots", {})
    default_fl2va_mute = bool(rules.get("default_fl2va_mute", True if rules else False))
    h3_lufs = float(rules.get("h3_target_lufs", -16.0))
    h3_tp = float(rules.get("h3_true_peak", -2.0))
    vo_lufs = float(rules.get("vo_target_lufs", -16.0))
    sfx_tp = float(rules.get("sfx_true_peak", -6.0))
    vo_blocks, vo_covered = afc.resolve_vo_blocks(scenes, args.vo_blocks, rules)

    cache_tag = video_dir.name if video_dir.name != "videos" else "audio"
    aud_cache = work_root / "jianying_assets" / f"audio_{cache_tag}"
    aud_cache.mkdir(parents=True, exist_ok=True)

    args.draft_root.mkdir(parents=True, exist_ok=True)
    df = DraftFolder(str(args.draft_root))
    script = df.create_draft(draft_name, 1080, 1920, fps=fps, maintrack_adsorb=True, allow_replace=True)

    script.append_track(TrackSpec(TrackType.video, "主画面_精剪"))
    script.append_track(TrackSpec(TrackType.audio, "Layer1_H3原生对白"))
    script.append_track(TrackSpec(TrackType.audio, "Layer1_心声配音母带"))
    script.append_track(TrackSpec(TrackType.audio, "Layer2_原生动作拟音"))
    script.append_track(TrackSpec(TrackType.text,  "人物出场_名字大字"))
    script.append_track(TrackSpec(TrackType.text,  "人物出场_身份称号"))
    if not args.no_subtitles:
        script.append_track(TrackSpec(TrackType.text, "台词与心声字幕"))

    spans: dict[str, tuple[float, float]] = {}
    t_cur = 0.0
    h3_events, vo_events, sfx_events, sub_events = [], [], [], []

    print(f"=== 正在构建剪映 5.9 多轨草稿：{draft_name} ({len(scenes)} 镜 · {fps}fps · 零 BGM · rules={'ON' if rules else 'OFF'} · vo_blocks={len(vo_blocks)}) ===")
    for idx, s in enumerate(scenes):
        sid = s["shot"]
        amode = str(s.get("audio_mode", "sfx"))
        sr = shot_rules.get(sid, {})
        edit_sec = float(sr.get("edit_sec") or s.get("edit_sec") or (int(s.get("length_frames", 73)) / fps))
        mp4 = afc.find_shot_mp4(video_dir, sid)
        if mp4 is None:
            raise FileNotFoundError(f"缺失镜头视频：{sid}（目录：{video_dir}）")

        vmat = VideoMaterial(str(mp4))
        v_total = vmat.duration / SEC
        default_head = 0.05 if amode in ("h3_speak", "sfx") else 0.12
        head_in = float(sr.get("head_trim_sec", default_head))
        if head_in >= v_total - 0.1:
            head_in = 0.0
        use_d = min(edit_sec, max(0.1, v_total - head_in))
        # 主视频静音，全部人声/心声/拟音精准分轨，确保 L-cut 尾字零腰斩
        vseg = VideoSegment(vmat, tr(t_cur, use_d), source_timerange=tr(head_in, use_d), volume=0.0)
        script.add_segment(vseg, "主画面_精剪")
        spans[sid] = (t_cur, t_cur + use_d)

        if amode == "h3_speak" and not sr.get("mute", False):
            aud_off = float(sr.get("aud_offset_sec", 0.0))
            aud_seek = head_in + aud_off
            avail_aud = max(0.2, v_total - aud_seek - 0.05)
            if sr.get("max_aud_sec") is not None:
                want_d = min(avail_aud, float(sr["max_aud_sec"]))
            else:
                tts_d = float(s.get("tts_dur") or 0)
                want_d = min(avail_aud, max(use_d, tts_d + 0.85)) if tts_d > 0 else avail_aud
            w_p = aud_cache / f"{idx:03d}_{sid}_h3.wav"
            ok_w = afc.extract_hygiene_audio(
                mp4, w_p, aud_seek, want_d,
                gain_db=float(sr.get("gain_db", 0.0)),
                head_mute_sec=float(sr.get("head_mute_sec", 0.0)),
                highpass_hz=int(sr.get("highpass_hz", 85)),
                lowpass_hz=int(sr.get("lowpass_hz", 0)),
                loudnorm_lufs=h3_lufs, true_peak_db=h3_tp,
                fade_in_s=float(sr.get("fade_in_s", 0.04)),
                fade_out_s=float(sr.get("fade_out_s", 0.10)),
                extra_af=str(sr.get("extra_af", "")),
            )
            if ok_w:
                h3_events.append((t_cur + aud_off, afc.probe_dur(w_p), w_p))
        else:
            if amode == "inner_vo" and sid not in vo_covered:
                vo_rel = s.get("scratch_audio", "")
                vo_p = (work_root / vo_rel) if vo_rel else None
                if vo_p and vo_p.exists():
                    w_vo = aud_cache / f"{idx:03d}_{sid}_vo.wav"
                    if afc.extract_hygiene_audio(
                        vo_p, w_vo, 0.0, afc.probe_dur(vo_p),
                        highpass_hz=85, loudnorm_lufs=vo_lufs, true_peak_db=h3_tp,
                    ):
                        vo_events.append((t_cur, afc.probe_dur(w_vo), w_vo))
            keep_sfx = (not sr.get("mute", False)) and (
                bool(sr.get("keep_sfx", False)) if default_fl2va_mute else True
            )
            if keep_sfx:
                def_gain = -14.0 if amode in ("inner_vo", "lcut_cover") else -6.0
                w_p = aud_cache / f"{idx:03d}_{sid}_sfx.wav"
                ok_s = afc.extract_hygiene_audio(
                    mp4, w_p, head_in, float(sr.get("max_aud_sec", use_d)),
                    gain_db=float(sr.get("gain_db", def_gain)),
                    head_mute_sec=float(sr.get("head_mute_sec", 0.0)),
                    highpass_hz=int(sr.get("highpass_hz", 60)),
                    lowpass_hz=int(sr.get("lowpass_hz", 0)),
                    loudnorm_lufs=None, true_peak_db=float(sr.get("true_peak_db", sfx_tp)),
                    fade_in_s=0.03, fade_out_s=0.08,
                )
                if ok_s:
                    # 增益已在 WAV 内精确做好，剪映轨上统一 1.00 便于导演直观微调
                    sfx_events.append((t_cur, afc.probe_dur(w_p), w_p, 1.00))

        dlg = str(s.get("dialogue", "")).strip()
        if dlg and not args.no_subtitles:
            tts_d = float(s.get("tts_dur") or 0)
            sub_d = tts_d if tts_d > 0.2 else use_d
            sub_events.append((t_cur, sub_d, dlg, amode == "inner_vo"))

        t_cur += use_d

    # 注入连续心声母带块（如 Seed Audio 1.0 VO1..VO5），统一 -16 LUFS 后直插 Layer1_心声配音母带
    for b_idx, blk in enumerate(vo_blocks):
        st_t = spans[blk["start_shot"]][0] + blk["delay_sec"]
        ed_t = spans[blk["end_shot"]][1]
        max_span = max(0.5, ed_t - st_t - 0.05)
        w_vo = aud_cache / f"vo_blk_{b_idx:02d}_{blk['key']}.wav"
        if afc.extract_hygiene_audio(
            blk["file"], w_vo, 0.0, min(afc.probe_dur(blk["file"]), max_span),
            gain_db=blk["gain_db"], highpass_hz=85,
            loudnorm_lufs=vo_lufs, true_peak_db=h3_tp,
            fade_in_s=0.03, fade_out_s=0.08,
            extra_af=blk.get("extra_af", ""),
        ):
            vo_events.append((st_t, afc.probe_dur(w_vo), w_vo))
    vo_events.sort(key=lambda x: x[0])

    # 防同轨重叠：每条音频/字幕自动截断至下一条前 0.04s
    for i, (st, dur, wp) in enumerate(h3_events):
        lim = (h3_events[i + 1][0] - st - 0.04) if i + 1 < len(h3_events) else (t_cur - st)
        add_audio_safe(script, "Layer1_H3原生对白", wp, st, min(dur, max(0.06, lim)), vol=1.00)

    for i, (st, dur, wp) in enumerate(vo_events):
        lim = (vo_events[i + 1][0] - st - 0.04) if i + 1 < len(vo_events) else (t_cur - st)
        add_audio_safe(script, "Layer1_心声配音母带", wp, st, min(dur, max(0.06, lim)), vol=0.95)

    for i, (st, dur, wp, vol) in enumerate(sfx_events):
        lim = (sfx_events[i + 1][0] - st - 0.03) if i + 1 < len(sfx_events) else (t_cur - st)
        add_audio_safe(script, "Layer2_原生动作拟音", wp, st, min(dur, max(0.06, lim)), vol=vol)

    # 人物首次出场经典国风介绍花字
    intros = detect_character_intros(scenes, spans, bible)
    add_char_intro_cards(script, intros)
    print("=== 人物首次出场名字介绍 ===")
    for it in intros:
        print(f"  [{it['shot']:4s}] {it['start']:5.2f}s~{it['start']+it['dur']:5.2f}s | {it['name']}「{it['title']}」({it['side']})")

    # 底部台词与心声字幕（白色对白 / 淡青色「心声」）
    for i, (st, dur, txt, is_vo) in enumerate(sub_events):
        lim = (sub_events[i + 1][0] - st - 0.04) if i + 1 < len(sub_events) else (t_cur - st)
        use_d = min(dur, max(0.25, lim))
        disp = f"「{txt}」" if is_vo else txt
        col = (0.76, 0.94, 1.00) if is_vo else (1.00, 1.00, 1.00)
        seg = TextSegment(
            disp, tr(st, use_d),
            font=FontType.抖音美好体,
            style=TextStyle(size=6.2, bold=True, italic=is_vo, color=col, align=1, auto_wrapping=True, max_line_width=0.80),
            border=TextBorder(alpha=0.95, color=(0.04, 0.05, 0.08), width=22.0),
            shadow=TextShadow(alpha=0.65, color=(0.0, 0.0, 0.0), diffuse=14.0, distance=4.0, angle=-45.0),
            clip_settings=ClipSettings(transform_x=0.0, transform_y=-0.66),
        )
        script.add_segment(seg, "台词与心声字幕")

    script.save()

    # 写入封面图 draft_cover.jpg 并更新 draft_meta_info.json 里的草稿名
    draft_dir = args.draft_root / draft_name
    cover_src = work_root / "keyframes" / "S07.png"
    if not cover_src.exists() and scenes:
        cover_src = work_root / scenes[0]["ref_images"][0]
    if cover_src.exists():
        with Image.open(cover_src) as im:
            im.convert("RGB").resize((1080, 1920), Image.Resampling.LANCZOS).save(draft_dir / "draft_cover.jpg", quality=90)
    meta_p = draft_dir / "draft_meta_info.json"
    if meta_p.exists():
        try:
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            meta["draft_name"] = draft_name
            meta["tm_duration"] = int(round(t_cur * SEC))
            meta_p.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    print(f"\n[DONE] 剪映 5.9 草稿已生成：{draft_dir}")
    print(f"       总长：{t_cur:.2f}s | 视频={len(scenes)}镜 | 对白={len(h3_events)} | 心声={len(vo_events)} | SFX={len(sfx_events)} | 出场字={len(intros)} | 字幕={len(sub_events)} | BGM=0")


if __name__ == "__main__":
    main()
