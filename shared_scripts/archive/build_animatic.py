#!/usr/bin/env python3
"""Gate 2 一键工具（v8.1）：
1. 生成全集首帧总览拼图 `contact_sheet.jpg` + 按主角独立拼图 `sheet_<char>.jpg`（一眼暴露大头贴雷同）；
2. 严格按 `edit_sec` 真实剪辑时长 + L-cut 跨镜音频铺轨生成带动态批注的 Animatic 粗剪 MP4（彻底告别假节奏）。
"""
import argparse
import json
import math
import shutil
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for fp in FONT_CANDIDATES:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def wrap_text(text: str, font: ImageFont.FreeTypeFont, max_w: int, draw: ImageDraw.ImageDraw) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if draw.textlength(cur + ch, font=font) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def load_cover_image(path: Path | None, size: tuple[int, int], shot_id: str) -> Image.Image:
    w, h = size
    if path and path.exists():
        im = Image.open(path).convert("RGB")
        scale = max(w / im.width, h / im.height)
        nw, nh = int(round(im.width * scale)), int(round(im.height * scale))
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        left, top = (nw - w) // 2, (nh - h) // 2
        return im.crop((left, top, left + w, top + h))
    im = Image.new("RGB", (w, h), (28, 32, 42))
    d = ImageDraw.Draw(im)
    f = load_font(max(24, w // 12))
    d.rectangle([12, 12, w - 12, h - 12], outline=(210, 75, 75), width=4)
    d.text((w // 6, h // 2 - 20), f"{shot_id} 待生首帧", fill=(235, 200, 120), font=f)
    return im


def shot_edit_sec(s: dict, fps: float) -> float:
    return float(s.get("edit_sec") or (int(s.get("length_frames", 73)) / fps))


def build_contact_sheet(scenes: list[dict], work_root: Path, fps: float, out_path: Path,
                        cols: int = 5, qc_shots: dict | None = None, suspects: set[str] | None = None,
                        tile_size: tuple[int, int] = (270, 480)):
    if not scenes:
        return
    tw, th = tile_size
    bar = 62
    rows = math.ceil(len(scenes) / cols)
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 12, rows * (th + bar) + (rows + 1) * 12), (18, 20, 26))
    draw = ImageDraw.Draw(sheet)
    f_top, f_sub = load_font(17), load_font(13)
    qc_shots = qc_shots or {}
    suspects = suspects or set()

    for idx, s in enumerate(scenes):
        r, c = divmod(idx, cols)
        x, y = 12 + c * (tw + 12), 12 + r * (th + bar + 12)
        sid = s.get("shot", f"S{idx+1:02d}")
        ref = s.get("ref_images", [])
        img_p = (work_root / ref[0]) if ref else None
        tile = load_cover_image(img_p, (tw, th), sid)
        sheet.paste(tile, (x, y + bar))
        is_sus = sid in suspects
        bar_bg = (135, 30, 35) if is_sus else (34, 38, 48)
        draw.rectangle([x, y, x + tw, y + bar], fill=bar_bg)
        if is_sus:
            draw.rectangle([x - 3, y - 3, x + tw + 3, y + bar + th + 3], outline=(255, 70, 70), width=5)
        sec = shot_edit_sec(s, fps)
        qinfo = qc_shots.get(sid, {})
        qtag = f" CV:{qinfo['score']:.0f}" if "score" in qinfo else ""
        h1 = f"{sid} | {s.get('shot_size','?')} | {s.get('camera_height_angle','?')}{qtag}"
        h2 = f"{sec:.1f}s | {s.get('composition_type','')} | eye:{s.get('eyeline_target','')}"
        draw.text((x + 6, y + 6), h1[:34], fill=(255, 224, 130), font=f_top)
        draw.text((x + 6, y + 32), h2[:38], fill=(255, 210, 210) if is_sus else (195, 205, 220), font=f_sub)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, quality=88)
    print(f"[OK] 拼图已生成：{out_path} ({len(scenes)} 镜)")


def make_hud_overlay(s: dict, dur: float, out_png: Path, w: int = 720, h: int = 1280):
    hud = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(hud)
    f_hdr, f_badge, f_act, f_sub = load_font(22), load_font(19), load_font(20), load_font(26)

    d.rectangle([0, 0, w, 96], fill=(12, 14, 20, 205))
    hdr = f"{s.get('shot')} | {s.get('shot_size','')} | {s.get('camera_height_angle','')} | {s.get('composition_type','')} | {dur:.1f}s"
    d.text((16, 14), hdr, fill=(255, 220, 120, 255), font=f_hdr)

    am = str(s.get("audio_mode", "sfx"))
    badge_map = {
        "h3_speak": ("对口型 SPEAK", (40, 120, 235, 235)),
        "inner_vo": ("心声 INNER_VO", (140, 70, 210, 235)),
        "lcut_cover": ("续声 L-CUT", (215, 125, 30, 235)),
        "sfx": ("纯音效 SFX", (95, 105, 120, 235)),
    }
    b_txt, b_col = badge_map.get(am, (am, (95, 105, 120, 235)))
    d.rectangle([16, 52, 206, 84], fill=b_col)
    d.text((24, 56), b_txt, fill=(255, 255, 255, 255), font=f_badge)

    subj, spk = str(s.get("subject", "")), str(s.get("speaker", ""))
    if am == "inner_vo":
        is_self = (subj == spk or not spk) and not subj.startswith("prop_")
        vo_tag = "画面: 说话人自拍" if is_self else ("画面: 道具特写" if subj.startswith("prop_") else f"画面: 听者反应({subj})")
        vo_col = (255, 175, 95, 255) if is_self else (120, 245, 165, 255)
        d.text((220, 56), vo_tag, fill=vo_col, font=f_badge)
    elif s.get("intent"):
        d.text((220, 56), f"动机: {str(s['intent'])[:22]}", fill=(185, 225, 255, 255), font=f_badge)

    act_txt = f"动作：{s.get('physical_action') or s.get('action_beat', '')}"
    act_lines = wrap_text(act_txt, f_act, w - 40, d)[:3]
    dlg = str(s.get("marked_dialogue") or s.get("dialogue") or "").strip()
    sub_lines = wrap_text(dlg, f_sub, w - 40, d)[:3] if dlg else []

    box_h = 24 + len(act_lines) * 28 + (len(sub_lines) * 34 + 12 if sub_lines else 0)
    y0 = h - box_h
    d.rectangle([0, y0, w, h], fill=(12, 14, 20, 205))
    cy = y0 + 12
    for ln in act_lines:
        d.text((20, cy), ln, fill=(140, 235, 255, 255), font=f_act)
        cy += 28
    if sub_lines:
        cy += 8
        for ln in sub_lines:
            d.text((20, cy), ln, fill=(255, 255, 255, 255), font=f_sub)
            cy += 34
    hud.save(out_png)


def render_video_clip(s: dict, work_root: Path, fps: int, dur: float, tmp_dir: Path, idx: int) -> Path:
    w, h = 720, 1280
    frames = max(12, int(round(dur * fps)))
    ref = s.get("ref_images", [])
    img_p = (work_root / ref[0]) if ref else None
    bg_png, hud_png, out_mp4 = tmp_dir / f"bg_{idx:03d}.png", tmp_dir / f"hud_{idx:03d}.png", tmp_dir / f"seg_{idx:03d}.mp4"

    load_cover_image(img_p, (w, h), s.get("shot", f"S{idx+1:02d}")).save(bg_png)
    make_hud_overlay(s, dur, hud_png, w, h)

    fx = str(s.get("animatic_fx", "none")).lower()
    if fx in ("", "none"):
        cm = str(s.get("camera_move", "")).lower()
        if cm in ("slow_push_in", "push_in", "fast_push_in"):
            fx = "zoom_in"
        elif cm in ("slow_pull_out", "pull_out", "fast_pull_out"):
            fx = "zoom_out"
    if fx == "zoom_in":
        motion = f"scale=1440:2560,zoompan=z='min(1.08,1+0.08*on/{frames})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        bg_in = ["-i", str(bg_png)]
    elif fx == "zoom_out":
        motion = f"scale=1440:2560,zoompan=z='max(1.0,1.08-0.08*on/{frames})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        bg_in = ["-i", str(bg_png)]
    elif fx == "shake_flash":
        hit = max(3, int(frames * 0.35))
        motion = (
            f"scale=760:1352,crop={w}:{h}:'20+if(between(n,{hit},{hit+5}),14*sin(n*12),0)':'36+if(between(n,{hit},{hit+5}),14*cos(n*12),0)',"
            f"eq=brightness='if(between(n,{hit},{hit+1}),0.55,0)'"
        )
        bg_in = ["-loop", "1", "-t", f"{dur:.3f}", "-i", str(bg_png)]
    else:
        motion = f"scale={w}:{h}"
        bg_in = ["-loop", "1", "-t", f"{dur:.3f}", "-i", str(bg_png)]

    vfilter = f"[0:v]{motion},fps={fps},format=rgba[bg];[bg][1:v]overlay=0:0:eof_action=repeat,format=yuv420p[v]"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", *bg_in, "-loop", "1", "-t", f"{dur:.3f}", "-i", str(hud_png),
        "-filter_complex", vfilter, "-map", "[v]", "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", str(fps), "-t", f"{dur:.3f}", str(out_mp4),
    ], check=True)
    return out_mp4


def build_lcut_audio_track(scenes: list[dict], durs: list[float], work_root: Path, out_wav: Path, vo_blocks: list[dict] | None = None):
    """按 edit_sec 时间轴真实铺设 h3_speak（自然跨镜覆盖 lcut_cover）与整段连贯 inner_vo (vo_blocks) 音轨。"""
    total_dur = sum(durs)
    shot_onset: dict[str, float] = {}
    t = 0.0
    for s, dur in zip(scenes, durs):
        shot_onset[s.get("shot", "")] = t
        t += dur

    events: list[tuple[float, Path]] = []
    block_shots: set[str] = set()
    for blk in (vo_blocks or []):
        b_shots = blk.get("shots") or []
        ap_rel = blk.get("audio_path", "")
        ap = (work_root / ap_rel) if ap_rel else None
        if b_shots and ap and ap.exists() and b_shots[0] in shot_onset:
            events.append((shot_onset[b_shots[0]], ap))
            block_shots.update(b_shots)

    for s in scenes:
        sid = s.get("shot", "")
        if sid in block_shots:
            continue
        aud_rel = s.get("scratch_audio", "")
        if aud_rel:
            ap = work_root / aud_rel
            if ap.exists():
                events.append((shot_onset[sid], ap))
    events.sort(key=lambda x: x[0])

    if not events:
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-t", f"{total_dur:.3f}",
            "-i", "anullsrc=r=48000:cl=stereo", str(out_wav),
        ], check=True)
        return

    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-t", f"{total_dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    filters, mix_in = [], ["[0:a]"]
    for i, (onset, ap) in enumerate(events, start=1):
        cmd += ["-i", str(ap)]
        ms = int(round(onset * 1000))
        filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[a{i}]")
        mix_in.append(f"[a{i}]")
    filters.append(f"{''.join(mix_in)}amix=inputs={len(mix_in)}:duration=first:normalize=0,alimiter=limit=0.95[out]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "[out]", "-t", f"{total_dur:.3f}", str(out_wav)]
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser(description="Gate 2 一键生成总览+分角色拼图 + 真实 edit_sec/L-cut Animatic MP4")
    ap.add_argument("config", type=Path, help="项目 storyboard.json")
    ap.add_argument("--work-root", type=Path, default=None, help="项目根目录")
    ap.add_argument("--cols", type=int, default=5, help="总览拼图列数")
    ap.add_argument("--sheets-only", action="store_true", help="仅生成总览与分角色拼图，不渲染视频")
    ap.add_argument("--board-only", action="store_true", help="Stage 3 临时配音后快速生成带声白板 Animatic（跳过拼图）")
    args = ap.parse_args()

    wroot = args.work_root or args.config.resolve().parent
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    scenes = cfg.get("scenes", [])
    fps = int(cfg.get("fps", 24))
    out_dir = wroot / "animatic"
    out_dir.mkdir(parents=True, exist_ok=True)

    qc_p = out_dir / "qc_report.json"
    qc_data = json.loads(qc_p.read_text(encoding="utf-8")) if qc_p.exists() else {}
    qc_shots = qc_data.get("shots", {})
    suspects = set(qc_data.get("suspect_shots", []))

    if not args.board_only:
        build_contact_sheet(scenes, wroot, fps, out_dir / "contact_sheet.jpg", cols=args.cols, qc_shots=qc_shots, suspects=suspects)
        # 两阶段漏斗冷审专用分页拼图（每页 ≤25 镜 5x5，红框标出 CV 可疑镜，砍掉 80%+ 视觉冷审 Token）
        page_sz = 25
        for p_idx in range(0, len(scenes), page_sz):
            chunk = scenes[p_idx:p_idx + page_sz]
            build_contact_sheet(
                chunk, wroot, fps, out_dir / f"triage_grid_{p_idx // page_sz + 1}.jpg",
                cols=5, qc_shots=qc_shots, suspects=suspects, tile_size=(240, 426),
            )
        by_char: dict[str, list[dict]] = defaultdict(list)
        for s in scenes:
            subj = str(s.get("subject", ""))
            if subj and not subj.startswith("prop_"):
                by_char[subj].append(s)
        for subj, lst in by_char.items():
            if len(lst) >= 3:
                build_contact_sheet(lst, wroot, fps, out_dir / f"sheet_{subj}.jpg", cols=min(5, len(lst)), qc_shots=qc_shots, suspects=suspects)

    if args.sheets_only:
        return

    durs = [shot_edit_sec(s, fps) for s in scenes]
    tmp_dir = Path(tempfile.mkdtemp(prefix="animatic_"))
    try:
        clips = [render_video_clip(s, wroot, fps, d, tmp_dir, i) for i, (s, d) in enumerate(zip(scenes, durs))]
        list_txt = tmp_dir / "concat.txt"
        list_txt.write_text("\n".join(f"file '{c.as_posix()}'" for c in clips), encoding="utf-8")
        vid_only = tmp_dir / "video_only.mp4"
        aud_wav = tmp_dir / "timeline_lcut.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(list_txt), "-c", "copy", str(vid_only)], check=True)
        build_lcut_audio_track(scenes, durs, wroot, aud_wav, vo_blocks=cfg.get("vo_blocks"))
        out_mp4 = out_dir / "animatic_preview.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-i", str(vid_only), "-i", str(aud_wav),
            "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", str(out_mp4),
        ], check=True)
        real_dur = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(out_mp4)], text=True
        ).strip())
        if abs(real_dur - sum(durs)) > 2.5:
            raise RuntimeError(f"Animatic 时长异常！期望 {sum(durs):.1f}s，实测仅 {real_dur:.1f}s")
        print(f"[OK] 实剪 Animatic 已生成：{out_mp4}（{len(scenes)} 镜 · 实测 {real_dur:.1f}s / 期望 {sum(durs):.1f}s）")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
