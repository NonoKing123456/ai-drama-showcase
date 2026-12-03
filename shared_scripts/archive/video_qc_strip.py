#!/usr/bin/env python3
"""红果 AI 短剧 v9.0 Stage 6 视频 Gate 4.5 零Token自动质检与抽检胶片条工具。
功能：
1. evaluate_video_gate45()：供云端 4090 渲染脚本实时调用（~0.3s/条，仅依赖 ffmpeg + Pillow）：
   - 检测 Frame 0 相对输入首帧 KF 的 RGB 漂移（f0_mad / f0_dhash）；
   - 检测单镜内相邻采样帧之间的非法偷切/跳切（max_adj_dhash）；
   - 检测 h3_speak 开口镜音轨是否静音异常。
2. CLI：生成 `[KF | 0% | 25% | 50% | 75% | 94%]` 带红框/绿标告警的低 Token 审核大图与报告。
"""
import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONT_CANDS = [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"]


def load_font(sz: int):
    for fp in FONT_CANDS:
        if Path(fp).exists():
            return ImageFont.truetype(fp, sz)
    return ImageFont.load_default()


def _img_dhash64(im: Image.Image) -> int:
    g = im.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    px = list(g.get_flattened_data()) if hasattr(g, "get_flattened_data") else list(g.getdata())
    bits = 0
    for r in range(8):
        row = px[r * 9:(r + 1) * 9]
        for c in range(8):
            bits = (bits << 1) | (1 if row[c] > row[c + 1] else 0)
    return bits


def _img_mad(a: Image.Image, b: Image.Image, size: tuple[int, int] = (144, 256)) -> float:
    ra = a.convert("RGB").resize(size, Image.Resampling.BILINEAR)
    rb = b.convert("RGB").resize(size, Image.Resampling.BILINEAR)
    pa = ra.tobytes()
    pb = rb.tobytes()
    if not pa or len(pa) != len(pb):
        return 0.0
    total = sum(abs(x - y) for x, y in zip(pa, pb))
    return round(total / len(pa), 2)


def probe_video(mp4: Path, probe_audio: bool = True) -> dict:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,avg_frame_rate",
        "-of", "json", str(mp4),
    ], text=True, stdin=subprocess.DEVNULL, timeout=30)
    info = json.loads(raw)
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    has_audio = any(st.get("codec_type") == "audio" for st in info.get("streams", []))
    mean_db, max_db = -99.0, -99.0
    if has_audio and probe_audio:
        p = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "info", "-i", str(mp4), "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30,
        )
        if m := re.search(r"mean_volume:\s*([-\d.]+)\s*dB", p.stderr):
            mean_db = float(m.group(1))
        if m := re.search(r"max_volume:\s*([-\d.]+)\s*dB", p.stderr):
            max_db = float(m.group(1))
    return {"file": mp4.name, "dur": round(dur, 2), "has_audio": has_audio, "mean_db": mean_db, "max_db": max_db}


def _sample_frames_at(mp4: Path, dur: float, timestamps: list[float], out_w: int = 180, out_h: int = 320) -> list[Image.Image]:
    frames: list[Image.Image] = []
    with tempfile.TemporaryDirectory() as td:
        for i, raw_ts in enumerate(timestamps):
            ts = max(0.0, min(max(0.0, dur - 0.04), raw_ts))
            fp = Path(td) / f"f{i}.jpg"
            subprocess.run([
                "ffmpeg", "-nostdin", "-y", "-v", "error", "-ss", f"{ts:.3f}", "-i", str(mp4),
                "-frames:v", "1", "-vf", f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h}",
                str(fp),
            ], check=False, stdin=subprocess.DEVNULL, timeout=30)
            if fp.exists():
                with Image.open(fp) as im:
                    frames.append(im.convert("RGB"))
            else:
                frames.append(Image.new("RGB", (out_w, out_h), (20, 22, 28)))
    return frames


def _sample_frames(mp4: Path, dur: float, fracs: list[float], out_w: int = 180, out_h: int = 320) -> list[Image.Image]:
    return _sample_frames_at(mp4, dur, [dur * fr for fr in fracs], out_w=out_w, out_h=out_h)


def _optional_asr_check(mp4: Path, expected_dialogue: str) -> tuple[str | None, str]:
    """可选轻量 ASR 对照（仅在本地/云端安装了 faster_whisper 时激活，缺包静默跳过）。"""
    if not expected_dialogue.strip():
        return None, ""
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except Exception:
        return None, ""
    try:
        with tempfile.TemporaryDirectory() as td:
            wav = Path(td) / "asr.wav"
            subprocess.run(
                ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(mp4), "-vn", "-ac", "1", "-ar", "16000", str(wav)],
                check=False, stdin=subprocess.DEVNULL, timeout=30,
            )
            if not wav.exists():
                return None, ""
            model = WhisperModel("tiny", device="cpu", compute_type="int8")
            segs, _ = model.transcribe(str(wav), language="zh", beam_size=1)
            hyp = "".join(s.text for s in segs).strip()
        exp_cjk = [c for c in expected_dialogue if "\u4e00" <= c <= "\u9fff"]
        hyp_cjk = [c for c in hyp if "\u4e00" <= c <= "\u9fff"]
        if not exp_cjk:
            return None, hyp
        hits = sum(1 for c in set(exp_cjk) if c in set(hyp_cjk))
        ratio = hits / max(1, len(set(exp_cjk)))
        if ratio < 0.30 or (len(hyp_cjk) > len(exp_cjk) * 1.8 and len(hyp_cjk) >= 10):
            return f"ASR疑似外星语/错字(覆盖率={ratio:.0%}, 识别='{hyp[:24]}')", hyp
        return None, hyp
    except Exception:
        return None, ""


def evaluate_video_gate45(
    mp4: Path,
    kf_path: Path | None = None,
    engine: str = "ref2va",
    max_f0_mad: float | None = None,
    max_jump_dh: int = 26,
    expect_audio: bool = False,
    expect_sfx: bool = False,
    silent_ok: bool = False,
    cuts: list[dict] | None = None,
    expected_dialogue: str = "",
    expect_motion: bool = False,
    same_frame_lock: bool = False,
) -> dict:
    """Gate 4.5 零Token硬质检（v9.5）：
    - 0.25s 密集采样防正常转身误报（同时精准捕捉 1 帧偷切）；
    - 新增 motion_mad 相邻帧平均像素差检测：凡 expect_motion=True 且非 same_frame_lock 时 motion_mad < 1.5 直接判 FAIL 反死片；
    - 支持 silent_ok=True 豁免静音氛围镜；
    - 支持 cuts 单节点多镜分段校验（确认计划切点存在且各子段内无非法跳切）；
    - 非开口镜突发异常人声/笑声能量检测（auto_mute_suggested）；
    - 可选 faster_whisper 轻量 ASR 乱码告警。
    """
    meta = probe_video(mp4, probe_audio=True)
    dur = meta["dur"]
    step = max(0.25, dur / 24.0) if dur > 0.5 else 0.25
    timestamps: list[float] = [0.02]
    t = step
    while t < max(0.05, dur - 0.08) and len(timestamps) < 23:
        timestamps.append(round(t, 3))
        t += step
    if dur > 0.2 and (not timestamps or abs(timestamps[-1] - (dur - 0.08)) > 0.08):
        timestamps.append(round(max(0.05, dur - 0.08), 3))

    frames = _sample_frames_at(mp4, dur, timestamps, out_w=180, out_h=320)
    hashes = [_img_dhash64(im) for im in frames]
    adj_pairs = [
        (timestamps[i], timestamps[i + 1], (hashes[i] ^ hashes[i + 1]).bit_count())
        for i in range(len(hashes) - 1)
    ]
    adj_mads = [_img_mad(frames[i], frames[i + 1]) for i in range(len(frames) - 1)]
    motion_mad = round(sum(adj_mads) / len(adj_mads), 2) if adj_mads else 0.0

    fails, warns = [], []
    cut_report = []
    if cuts:
        planned_ats = [float(c.get("at_sec", 0.0)) for c in cuts if isinstance(c, dict) and c.get("at_sec") is not None]
        internal_dhs = []
        for t0, t1, dh in adj_pairs:
            mid = (t0 + t1) * 0.5
            if any(abs(mid - cat) <= 0.55 for cat in planned_ats):
                continue
            internal_dhs.append(dh)
        max_adj_dh = max(internal_dhs) if internal_dhs else 0
        for cat in planned_ats:
            win = [dh for t0, t1, dh in adj_pairs if abs(((t0 + t1) * 0.5) - cat) <= 0.55]
            peak_dh = max(win) if win else 0
            cut_report.append({"at_sec": cat, "peak_dh": peak_dh})
            if peak_dh < 14:
                warns.append(f"单节点多镜计划切点({cat:.2f}s)画面跳变偏弱(peak_dH={peak_dh}<14，疑似未切开)")
    else:
        max_adj_dh = max((dh for _, _, dh in adj_pairs), default=0)

    f0_mad, f0_dh = -1.0, -1
    if kf_path and kf_path.exists() and frames:
        with Image.open(kf_path) as kf_im:
            kf_rgb = kf_im.convert("RGB")
            f0_mad = _img_mad(frames[0], kf_rgb)
            f0_dh = (hashes[0] ^ _img_dhash64(kf_rgb)).bit_count()

    f0_thresh = max_f0_mad if max_f0_mad is not None else (16.0 if engine == "fl2va" else 32.0)
    if dur < 0.8:
        fails.append(f"视频时长异常过短({dur:.2f}s)")
    if f0_mad >= 0 and f0_mad > f0_thresh:
        fails.append(f"首帧漂移超限(f0_MAD={f0_mad:.1f}>{f0_thresh:.0f})")
    if max_adj_dh > max_jump_dh:
        fails.append(f"单镜内疑似非法偷切/跳切(jump_dH={max_adj_dh}>{max_jump_dh})")
    if expect_audio and (not meta["has_audio"] or meta["max_db"] < -35.0):
        fails.append(f"原生语音/心声镜音频疑似静音(max_db={meta['max_db']})")
    elif expect_sfx and not silent_ok and (not meta["has_audio"] or meta["max_db"] < -48.0):
        fails.append(f"sfx拟音镜音频疑似静音(max_db={meta['max_db']})")
    elif expect_sfx and not silent_ok and meta["max_db"] < -28.0:
        warns.append(f"sfx拟音偏弱(max_db={meta['max_db']}dB，建议后期补Foley)")
    if meta["has_audio"] and meta["max_db"] >= -0.5:
        warns.append(f"音频峰值接近削顶/爆音(max_db={meta['max_db']}dB，混音需限幅或静音)")
    if expect_motion and (not same_frame_lock) and motion_mad < 1.5:
        fails.append(f"画面近乎静止疑似死片(motion_mad={motion_mad:.2f}<1.5)")
    elif max_adj_dh <= 2 and not cuts and not same_frame_lock:
        warns.append(f"画面微动极小疑似静态PPT(jump_dH={max_adj_dh}, motion_mad={motion_mad:.2f})")
    if f0_mad >= 0 and engine == "ref2va" and f0_mad > 12.0:
        warns.append(f"Ref2VA首帧明暗/构图跳变偏大(f0_MAD={f0_mad:.1f})")

    # 非开口/非拟音 FL2VA 镜的野生怪声/偷笑能量检测（供后期自动 Mute 决策）
    auto_mute_suggested = False
    if (not expect_audio) and (not expect_sfx) and meta["has_audio"]:
        dyn = meta["max_db"] - meta["mean_db"]
        if meta["max_db"] > -26.0 or (meta["max_db"] > -34.0 and dyn > 15.0):
            auto_mute_suggested = True
            warns.append(
                f"非开口FL2VA镜检出突发声浪(max={meta['max_db']}dB/mean={meta['mean_db']}dB)，疑似野生偷笑/怪声，建议后期自动Mute"
            )

    asr_text = ""
    if expect_audio and expected_dialogue:
        asr_warn, asr_text = _optional_asr_check(mp4, expected_dialogue)
        if asr_warn:
            warns.append(asr_warn)

    meta.update({
        "engine": engine,
        "f0_mad": f0_mad,
        "f0_dhash": f0_dh,
        "max_adj_dhash": max_adj_dh,
        "motion_mad": motion_mad,
        "expect_motion": expect_motion,
        "same_frame_lock": same_frame_lock,
        "sample_count": len(timestamps),
        "silent_ok": silent_ok,
        "cuts_qc": cut_report,
        "auto_mute_suggested": auto_mute_suggested,
        "asr_text": asr_text,
        "gate45_passed": len(fails) == 0,
        "fails": fails,
        "warns": warns,
    })
    return meta


qc_single_video = evaluate_video_gate45


def extract_strip(mp4: Path, dur: float, kf_path: Path | None = None, out_w: int = 180, out_h: int = 320) -> Image.Image:
    fracs = [0.02, 0.25, 0.50, 0.75, 0.94]
    frames = _sample_frames(mp4, dur, fracs, out_w=out_w, out_h=out_h)
    cols = (1 if (kf_path and kf_path.exists()) else 0) + len(frames)
    strip = Image.new("RGB", (out_w * cols, out_h), (20, 22, 28))
    x_off = 0
    if kf_path and kf_path.exists():
        with Image.open(kf_path) as kf:
            kf_c = kf.convert("RGB").resize((out_w, out_h), Image.Resampling.LANCZOS)
            strip.paste(kf_c, (0, 0))
            d = ImageDraw.Draw(strip)
            d.rectangle([0, 0, 44, 24], fill=(16, 110, 210))
            d.text((6, 3), "KF", fill=(255, 255, 255), font=load_font(16))
        x_off = out_w
    for i, im in enumerate(frames):
        strip.paste(im, (x_off + i * out_w, 0))
    return strip


def main() -> None:
    ap = argparse.ArgumentParser(description="v9.0 Stage 6 视频 Gate 4.5 自动质检与 [KF|5帧] 抽检拼图")
    ap.add_argument("video_dir", type=Path, help="包含 SXX_*.mp4 的目录")
    ap.add_argument("--config", type=Path, default=None, help="可选 storyboard.json（启用 KF 对比与 Gate 4.5 硬质检）")
    ap.add_argument("--out-prefix", default="qc_strip", help="输出文件前缀（保存在 video_dir 内）")
    ap.add_argument("--per-page", type=int, default=8, help="每页拼图最多包含几条视频（默认 8）")
    ap.add_argument("--max-f0-mad", type=float, default=None, help="覆盖 Gate 4.5 首帧漂移阈值")
    ap.add_argument("--max-jump-dh", type=int, default=26, help="单镜相邻帧跳切 dHash 阈值（默认 26）")
    ap.add_argument("--extract-wav", action="store_true", help="同时导出每条视频的伴音 WAV 供盲听冷审")
    args = ap.parse_args()

    mp4s = sorted(args.video_dir.glob("*.mp4"))
    if not mp4s:
        raise SystemExit(f"[ERR] {args.video_dir} 下未找到 mp4 文件")

    scene_map, work_root = {}, None
    if args.config and args.config.exists():
        work_root = args.config.resolve().parent
        cfg = json.loads(args.config.read_text(encoding="utf-8"))
        scene_map = {s["shot"]: s for s in cfg.get("scenes", [])}

    report, strips = [], []
    wav_dir = args.video_dir / "extracted_audio"
    if args.extract_wav:
        wav_dir.mkdir(exist_ok=True)

    for mp4 in mp4s:
        m_shot = re.match(r"^(S\d+[A-Z]?)", mp4.stem, re.I)
        sid = m_shot.group(1).upper() if m_shot else ""
        sc = scene_map.get(sid, {})
        kf_p = None if str(sc.get("frame_role", "first")).lower() == "last" else ((work_root / sc["ref_images"][0]) if (work_root and sc.get("ref_images")) else None)
        eng = str(sc.get("video_engine", "ref2va" if sc.get("audio_mode") in ("h3_speak", "inner_vo") else "fl2va"))
        meta = evaluate_video_gate45(
            mp4, kf_path=kf_p, engine=eng, max_f0_mad=args.max_f0_mad,
            max_jump_dh=args.max_jump_dh, expect_audio=(sc.get("audio_mode") in ("h3_speak", "inner_vo")),
            expect_sfx=(sc.get("audio_mode") == "sfx"),
            silent_ok=bool(sc.get("silent_ok", False)),
            cuts=sc.get("cuts") if isinstance(sc.get("cuts"), list) else None,
            expected_dialogue=str(sc.get("dialogue", "") or ""),
            expect_motion=(str(sc.get("camera_move", "static")).lower().strip() != "static"),
            same_frame_lock=bool(sc.get("same_frame_lock", False)),
        )
        meta["shot"] = sid
        report.append(meta)
        strips.append((meta, extract_strip(mp4, meta["dur"], kf_path=kf_p)))
        if args.extract_wav and meta["has_audio"]:
            subprocess.run([
                "ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(mp4), "-vn",
                "-ac", "1", "-ar", "48000", str(wav_dir / f"{mp4.stem}.wav"),
            ], check=False, stdin=subprocess.DEVNULL, timeout=30)

    f_hdr = load_font(18)
    bar_h = 34
    for p_idx in range(0, len(strips), args.per_page):
        chunk = strips[p_idx:p_idx + args.per_page]
        sw, sh = chunk[0][1].size
        canvas = Image.new("RGB", (sw + 24, len(chunk) * (sh + bar_h + 12) + 12), (16, 18, 24))
        draw = ImageDraw.Draw(canvas)
        for r_idx, (meta, st_im) in enumerate(chunk):
            y = 12 + r_idx * (sh + bar_h + 12)
            ok = meta["gate45_passed"]
            bg = (30, 52, 42) if ok else (130, 26, 26)
            draw.rectangle([12, y, 12 + sw, y + bar_h], fill=bg)
            tag = "PASS" if ok else "FAIL"
            f0_s = f"f0={meta['f0_mad']:.1f}" if meta["f0_mad"] >= 0 else "f0=N/A"
            err_s = (" | " + "; ".join(meta["fails"])) if meta["fails"] else ""
            lbl = (
                f"[{tag}] {meta['file']} | {meta['dur']:.2f}s | {f0_s} | "
                f"mot={meta.get('motion_mad', -1):.2f} | jump={meta['max_adj_dhash']} | peak={meta['max_db']}dB{err_s}"
            )
            draw.text((20, y + 6), lbl, fill=(255, 240, 180) if ok else (255, 225, 225), font=f_hdr)
            canvas.paste(st_im, (12, y + bar_h))
        out_jpg = args.video_dir / f"{args.out_prefix}_{p_idx // args.per_page + 1}.jpg"
        canvas.save(out_jpg, quality=88)
        print(f"[OK] Gate 4.5 视频抽检胶片条：{out_jpg} ({len(chunk)} 条)")

    n_fail = sum(1 for r in report if not r["gate45_passed"])
    low_mot = [r.get("shot") or r["file"] for r in report if r.get("motion_mad", 99.0) < 1.5]
    rep_p = args.video_dir / f"{args.out_prefix}_report.json"
    rep_p.write_text(json.dumps({
        "total": len(report), "failed": n_fail,
        "low_motion_count": len(low_mot), "low_motion_shots": low_mot,
        "videos": report,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[OK] Gate 4.5 质检报告：{rep_p}（共 {len(report)} 条，通过 {len(report)-n_fail} 条，"
        f"拦截 {n_fail} 条 | 低运动镜 motion_mad<1.5 共 {len(low_mot)} 条：{low_mot[:12]}）"
    )


if __name__ == "__main__":
    main()
