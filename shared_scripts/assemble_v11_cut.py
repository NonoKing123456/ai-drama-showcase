#!/usr/bin/env python3
"""Stage 4/5 · v11.2 真片音画预检、精准裁切混音成片与 SRT 字幕导出工具。
核心职责：
  1. --prescan-only：渲染完成后 0 元快速扫描全集 MP4（分辨率/帧率/时长/平均响度/峰值削波/无声告警），输出 prescan_report_v11.json；
  2. 成片拼装：按 clean_windows.json（支持按段指定 r1/r2 轮次与起止秒数）精准裁切、每切口加 40ms 淡入淡出消爆音、
     统一 48kHz 立体声与 -14 LUFS 响度标准化、768×1344 @ 24fps H.264 CRF 18 拼接输出主母带；
  3. 同步导出 {episode}_subtitles.srt（区分口播台词与心声）及 cut_manifest_v11.json，供剪映一键拖入加 BGM 与动态字幕。
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

VOL_MEAN_RE = re.compile(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB")
VOL_MAX_RE = re.compile(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB")


def _require_bin(name: str) -> str:
    found = shutil.which(name)
    if not found:
        sys.exit(f"[FAIL] 未在 PATH 中找到 {name}，请先安装 FFmpeg")
    return found


def _parse_fps(rate_str: str) -> float:
    if not rate_str or rate_str == "0/0":
        return 0.0
    if "/" in rate_str:
        a, b = rate_str.split("/", 1)
        return round(float(a) / float(b), 3) if float(b) else 0.0
    return round(float(rate_str), 3)


def probe_media(mp4: Path) -> dict:
    cmd = ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(mp4)]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if res.returncode != 0 or not res.stdout.strip():
        return {"ok": False, "error": res.stderr.strip() or "ffprobe failed"}
    info = json.loads(res.stdout)
    vstream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    astream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not vstream:
        return {"ok": False, "error": "no video stream"}
    dur = float(info.get("format", {}).get("duration") or vstream.get("duration") or 0.0)
    return {
        "ok": True,
        "width": int(vstream.get("width") or 0),
        "height": int(vstream.get("height") or 0),
        "fps": _parse_fps(vstream.get("avg_frame_rate") or vstream.get("r_frame_rate") or "0/0"),
        "duration": round(dur, 3),
        "has_audio": astream is not None,
        "audio_sr": int(astream.get("sample_rate") or 0) if astream else 0,
        "audio_ch": int(astream.get("channels") or 0) if astream else 0,
    }


def detect_volume(mp4: Path) -> tuple[float | None, float | None]:
    cmd = ["ffmpeg", "-hide_banner", "-i", str(mp4), "-vn", "-af", "volumedetect", "-f", "null", "-"]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    text = res.stderr or ""
    m_mean = VOL_MEAN_RE.search(text)
    m_max = VOL_MAX_RE.search(text)
    return (float(m_mean.group(1)) if m_mean else None, float(m_max.group(1)) if m_max else None)


def prescan_clip(fid: str, mp4: Path, card: dict, exp_w: int, exp_h: int) -> dict:
    exp_dur = round(float(card.get("length_frames", 124)) / 24.0, 3)
    has_voice = bool(card.get("has_ref_audio"))
    if not mp4.exists():
        return {"seg_id": fid, "mp4": str(mp4), "exists": False, "flags": ["MISSING_MP4"]}
    meta = probe_media(mp4)
    if not meta.get("ok"):
        return {"seg_id": fid, "mp4": str(mp4), "exists": True, "flags": ["PROBE_ERROR"], "error": meta.get("error")}
    mean_db, max_db = detect_volume(mp4) if meta["has_audio"] else (None, None)
    flags: list[str] = []
    if meta["width"] != exp_w or meta["height"] != exp_h:
        flags.append(f"RES_MISMATCH({meta['width']}x{meta['height']})")
    if abs(meta["duration"] - exp_dur) > 0.35:
        flags.append(f"DUR_DIFF({meta['duration']:.2f}s vs {exp_dur:.2f}s)")
    if not meta["has_audio"]:
        flags.append("AUDIO_MISSING")
    else:
        if mean_db is not None and mean_db < -50.0:
            flags.append(f"TOO_QUIET({mean_db}dB)")
        if has_voice and max_db is not None and max_db < -32.0:
            flags.append(f"VOICE_SUSPECT_SILENT(max={max_db}dB)")
        if max_db is not None and max_db >= -0.2:
            flags.append(f"CLIPPING(max={max_db}dB)")
    return {
        "seg_id": fid, "mp4": str(mp4), "exists": True, "has_voice_card": has_voice,
        "width": meta["width"], "height": meta["height"], "fps": meta["fps"],
        "duration": meta["duration"], "expected_sec": exp_dur,
        "has_audio": meta["has_audio"], "audio_sr": meta["audio_sr"], "audio_ch": meta["audio_ch"],
        "mean_volume_db": mean_db, "max_volume_db": max_db, "flags": flags,
    }


def resolve_clip_spec(build_dir: Path, fid: str, sid: str, default_round: str, cw_map: dict) -> tuple[Path, float, float | None]:
    """解析段对应的 MP4 路径与裁切窗口 [start, end]。支持 clean_windows 值写 [s, e] 或 {start, end, round, mp4}。"""
    entry = cw_map.get(fid) or cw_map.get(sid) or {}
    if isinstance(entry, (list, tuple)) and len(entry) >= 2:
        start, end, rnd, custom_mp4 = float(entry[0]), float(entry[1]), default_round, ""
    elif isinstance(entry, dict):
        start = float(entry.get("start", 0.0))
        end = float(entry["end"]) if entry.get("end") is not None else None
        rnd = str(entry.get("round", default_round) or "")
        custom_mp4 = str(entry.get("mp4", "") or "")
    else:
        start, end, rnd, custom_mp4 = 0.0, None, default_round, ""

    if custom_mp4:
        p = Path(custom_mp4)
        mp4 = p if p.is_absolute() else (build_dir / p)
    else:
        vdir = (build_dir / "videos" / rnd) if rnd else (build_dir / "videos")
        mp4 = vdir / f"{fid}.mp4"
    return mp4, max(0.0, start), end


def fmt_srt_time(sec: float) -> str:
    ms = max(0, int(round(sec * 1000)))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def normalize_slice(
    src_mp4: Path, dst_mp4: Path, start: float, dur: float, has_audio: bool,
    width: int, height: int, fps: int, fade_ms: int, target_lufs: float,
) -> None:
    fade_s = max(0.0, min(fade_ms / 1000.0, dur / 4.0))
    fade_out_st = max(0.0, dur - fade_s)
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,fps={fps},format=yuv420p"
    )
    if has_audio:
        af = (
            f"aresample=48000,aformat=channel_layouts=stereo,"
            f"afade=t=in:st=0:d={fade_s:.3f},afade=t=out:st={fade_out_st:.3f}:d={fade_s:.3f},"
            f"loudnorm=I={target_lufs:.1f}:TP=-1.0:LRA=11"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(src_mp4),
            "-vf", vf, "-af", af,
            "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(dst_mp4),
        ]
    else:
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(src_mp4),
            "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo",
            "-map", "0:v:0", "-map", "1:a:0", "-vf", vf,
            "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-shortest", "-movflags", "+faststart", str(dst_mp4),
        ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg 裁切标准化失败 ({src_mp4.name}): {res.stderr.strip()}")


def build_srt_entries(card: dict, seg_t0: float, seg_dur: float) -> list[tuple[float, float, str]]:
    shots = card.get("shots", [])
    total_edit = sum(max(0.5, float(s.get("edit_sec", 2.0))) for s in shots) or seg_dur
    scale = seg_dur / total_edit
    cursor = seg_t0
    entries: list[tuple[float, float, str]] = []
    for sh in shots:
        s_dur = max(0.5, float(sh.get("edit_sec", 2.0))) * scale
        t0, t1 = cursor, min(seg_t0 + seg_dur, cursor + s_dur)
        cursor = t1
        dlg = (sh.get("dialogue") or "").strip()
        ivo = (sh.get("inner_vo") or "").strip()
        if dlg and dlg not in ("无", "N/A", "无台词"):
            entries.append((t0 + 0.08, max(t0 + 0.4, t1 - 0.08), dlg))
        elif ivo and ivo not in ("无", "N/A", "无心声"):
            entries.append((t0 + 0.08, max(t0 + 0.4, t1 - 0.08), f"（心声）{ivo}"))
    return entries


def main() -> None:
    ap = argparse.ArgumentParser(description="v11.2 Stage 4/5 音画预检、精准裁切混音与 SRT 字幕导出")
    ap.add_argument("build_dir", type=Path, help="v11 build 目录（含 segments.json / seg_cards / videos）")
    ap.add_argument("--out-dir", type=Path, default=None, help="输出目录（默认 build_dir/final）")
    ap.add_argument("--round", default="", help="默认读取的轮次子目录，如 r1 / r2")
    ap.add_argument("--clean-windows", type=Path, default=None, help="可选 clean_windows.json 路径")
    ap.add_argument("--segments", default="", help="仅处理指定段，如 G01,G02")
    ap.add_argument("--width", type=int, default=768)
    ap.add_argument("--height", type=int, default=1344)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--fade-ms", type=int, default=40, help="段首尾音频淡入淡出毫秒数（消切口爆音）")
    ap.add_argument("--target-lufs", type=float, default=-14.0, help="短剧成片响度目标 LUFS")
    ap.add_argument("--prescan-only", action="store_true", help="仅做 FFprobe/响度技术预检并输出报告，不合成")
    args = ap.parse_args()

    _require_bin("ffmpeg")
    _require_bin("ffprobe")
    bdir = args.build_dir.resolve()
    out_dir = (args.out_dir or (bdir / "final")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    seg_meta = json.loads((bdir / "segments.json").read_text(encoding="utf-8"))
    episode = seg_meta.get("episode", "EP01")
    seg_filter = {x.strip().upper() for x in args.segments.split(",") if x.strip()} if args.segments else None
    cw_map = json.loads(args.clean_windows.read_text(encoding="utf-8")) if args.clean_windows else {}

    prescan_rows: list[dict] = []
    plan_items: list[dict] = []
    for seg in seg_meta.get("segments", []):
        sid, fid = seg["seg_id"].upper(), seg["full_seg_id"].upper()
        if seg_filter and sid not in seg_filter and fid not in seg_filter:
            continue
        card = json.loads((bdir / "seg_cards" / f"{fid}.json").read_text(encoding="utf-8"))
        mp4, start, end = resolve_clip_spec(bdir, fid, sid, args.round, cw_map)
        row = prescan_clip(fid, mp4, card, args.width, args.height)
        prescan_rows.append(row)
        flag_s = ",".join(row["flags"]) if row["flags"] else "OK"
        vol_s = f"mean={row.get('mean_volume_db')}dB max={row.get('max_volume_db')}dB" if row.get("has_audio") else "NO_AUDIO"
        print(f"[PRESCAN] {fid} | {row.get('width',0)}x{row.get('height',0)} @{row.get('fps',0)} | {row.get('duration',0):.2f}s (exp {row.get('expected_sec',0):.2f}s) | {vol_s} | {flag_s}")
        plan_items.append({"fid": fid, "mp4": mp4, "start": start, "end": end, "card": card, "scan": row})

    prescan_path = out_dir / "prescan_report_v11.json"
    prescan_path.write_text(json.dumps(prescan_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.prescan_only:
        warn_n = sum(1 for r in prescan_rows if r["flags"])
        print(f"[PRESCAN DONE] 共 {len(prescan_rows)} 段，告警 {warn_n} 段 -> {prescan_path}")
        return

    missing = [p["fid"] for p in plan_items if not p["scan"].get("exists") or "PROBE_ERROR" in p["scan"].get("flags", [])]
    if missing:
        sys.exit(f"[FAIL] 以下段落缺失或损坏，无法合成: {missing}")

    tmp_dir = out_dir / "_slices"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    concat_lines: list[str] = []
    manifest: list[dict] = []
    srt_entries: list[tuple[float, float, str]] = []
    timeline_cursor = 0.0

    for idx, item in enumerate(plan_items, 1):
        fid, mp4, scan = item["fid"], item["mp4"], item["scan"]
        total_d = float(scan["duration"])
        st = min(max(0.0, item["start"]), max(0.0, total_d - 0.2))
        ed = total_d if item["end"] is None else min(total_d, float(item["end"]))
        dur = max(0.2, round(ed - st, 3))
        slice_p = tmp_dir / f"{idx:02d}_{fid}.mp4"
        normalize_slice(
            mp4, slice_p, st, dur, bool(scan["has_audio"]),
            args.width, args.height, args.fps, args.fade_ms, args.target_lufs,
        )
        concat_lines.append(f"file '{slice_p.as_posix()}'")
        srt_entries.extend(build_srt_entries(item["card"], timeline_cursor, dur))
        manifest.append({
            "order": idx, "seg_id": fid, "source_mp4": str(mp4),
            "trim": [round(st, 3), round(st + dur, 3)],
            "timeline": [round(timeline_cursor, 3), round(timeline_cursor + dur, 3)],
            "duration": dur, "flags": scan["flags"],
        })
        timeline_cursor = round(timeline_cursor + dur, 3)

    concat_txt = tmp_dir / "concat_list.txt"
    concat_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
    master_mp4 = out_dir / f"{episode}_v11_master.mp4"
    res = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(concat_txt), "-c", "copy", "-movflags", "+faststart", str(master_mp4)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if res.returncode != 0:
        sys.exit(f"[FAIL] FFmpeg 拼接主母带失败: {res.stderr.strip()}")

    srt_path = out_dir / f"{episode}_subtitles.srt"
    srt_blocks = [f"{i}\n{fmt_srt_time(a)} --> {fmt_srt_time(b)}\n{txt}\n" for i, (a, b, txt) in enumerate(srt_entries, 1)]
    srt_path.write_text("\n".join(srt_blocks), encoding="utf-8")
    (out_dir / "cut_manifest_v11.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[MASTER OK] {master_mp4.name} ({timeline_cursor:.2f}s / {len(plan_items)} 段) + {srt_path.name} ({len(srt_entries)} 条字幕)")


if __name__ == "__main__":
    main()
