#!/usr/bin/env python3
"""红果 AI 短剧 v8.3 Stage 7 自动化精剪与双源三层混音成片引擎（shared_scripts/assemble_final_cut.py）。
核心特性：
1. 严格遵循 SOP v8.3 声音分流：
   - `h3_speak`：采用 H3 原生人声（并自然 L-cut 溢出至紧随其后的 `lcut_cover` 垫镜）；
   - `inner_vo`：保留 Stage 2 的 MiniMax `speech-2.8-hd` 心声母带（严禁丢弃），视频伴音压低为环境底噪；
   - `sfx` / `lcut_cover`：保留 H3 轻物理拟音并柔和控音量，防抢人声；
2. 自动掐头去尾微僵硬帧（`h3_speak` 完整保护台词时长不腰斩，非开口镜精准贴合 `edit_sec`）；
3. 三层混音 + 连续隐形环境底噪层 + 广播级 `-14 LUFS` 响度标准化 + 可选硬字幕烧录。
"""
import argparse
import json
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path


def probe_dur(p: Path) -> float:
    if p.suffix.lower() == ".wav":
        try:
            with wave.open(str(p), "rb") as w:
                return w.getnframes() / float(w.getframerate())
        except Exception:
            pass
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(p),
    ], text=True)
    return float(out.strip())


def has_audio_stream(mp4: Path) -> bool:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type",
        "-of", "default=noprint_wrappers=1:nokey=1", str(mp4),
    ], text=True)
    return "audio" in out


def find_shot_mp4(video_dir: Path, sid: str) -> Path | None:
    cands = sorted(video_dir.glob(f"{sid}_*.mp4")) + ([video_dir / f"{sid}.mp4"] if (video_dir / f"{sid}.mp4").exists() else [])
    if not cands:
        return None
    # 优先选最新修改的定稿版本（便于重抽覆盖）
    cands.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return cands[0]


def make_still_fallback(img_p: Path, dur: float, out_mp4: Path, fps: int = 24, w: int = 704, h: int = 1248) -> None:
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-loop", "1", "-t", f"{dur:.3f}", "-i", str(img_p),
        "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo",
        "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
        "-shortest", str(out_mp4),
    ], check=True)


def trim_video_clip(src_mp4: Path, dst_mp4: Path, start_s: float, dur_s: float, fps: int = 24, w: int = 704, h: int = 1248) -> None:
    src_dur = probe_dur(src_mp4)
    st = min(start_s, max(0.0, src_dur - 0.5))
    avail = max(0.2, src_dur - st)
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=yuv420p"
    if avail < dur_s - 0.04:
        pad = dur_s - avail
        vf += f",tpad=stop_mode=clone:stop_duration={pad:.3f}"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{st:.3f}", "-i", str(src_mp4),
        "-t", f"{dur_s:.3f}", "-vf", vf, "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-r", str(fps), str(dst_mp4),
    ], check=True)


def load_audio_rules(video_dir: Path, rules_path: Path | None = None) -> dict:
    cand = rules_path if rules_path is not None else (video_dir / "audio_clean_rules.json")
    if cand and cand.exists():
        return json.loads(cand.read_text(encoding="utf-8"))
    return {}


def resolve_vo_blocks(scenes: list[dict], vo_manifest_path: Path | None, rules: dict) -> tuple[list[dict], set[str]]:
    """解析连续心声母带块（如 Seed Audio 1.0 VO1_S09_S13.wav），返回 (blocks, covered_shot_ids)。"""
    if not vo_manifest_path or not vo_manifest_path.exists():
        return [], set()
    man = json.loads(vo_manifest_path.read_text(encoding="utf-8"))
    shot_order = [s["shot"] for s in scenes]
    idx_map = {sid: i for i, sid in enumerate(shot_order)}
    raw_blocks = rules.get("vo_blocks") or []
    if not raw_blocks:
        for k in sorted(man.keys()):
            m = re.match(r"^VO\d+_(S\d+[A-Z]?)_(S\d+[A-Z]?)$", k, re.I)
            if m:
                raw_blocks.append({"key": k, "start_shot": m.group(1).upper(), "end_shot": m.group(2).upper()})

    blocks, covered = [], set()
    for b in raw_blocks:
        k = b["key"]
        if b.get("file"):
            wav_p = Path(b["file"])
            if not wav_p.is_absolute():
                wav_p = vo_manifest_path.resolve().parent / wav_p
        else:
            entry = man.get(k)
            if not entry:
                continue
            wav_p = Path(entry["file"]) if isinstance(entry, dict) else Path(entry)
            if not wav_p.is_absolute():
                wav_p = vo_manifest_path.resolve().parent / wav_p
        if not wav_p.exists():
            continue
        s0, s1 = b["start_shot"].upper(), b["end_shot"].upper()
        if s0 not in idx_map or s1 not in idx_map:
            continue
        i0, i1 = idx_map[s0], idx_map[s1]
        for j in range(min(i0, i1), max(i0, i1) + 1):
            covered.add(shot_order[j])
        blocks.append({
            "key": k,
            "file": wav_p,
            "start_shot": s0,
            "end_shot": s1,
            "delay_sec": float(b.get("delay_sec", 0.0)),
            "gain_db": float(b.get("gain_db", 0.0)),
            "extra_af": str(b.get("extra_af", "")),
        })
    return blocks, covered


def extract_hygiene_audio(
    src: Path,
    dst_wav: Path,
    start_s: float,
    dur_s: float,
    gain_db: float = 0.0,
    head_mute_sec: float = 0.0,
    highpass_hz: int = 0,
    lowpass_hz: int = 0,
    loudnorm_lufs: float | None = None,
    true_peak_db: float = -2.0,
    fade_in_s: float = 0.04,
    fade_out_s: float = 0.08,
    extra_af: str = "",
) -> bool:
    """v9.4 音频卫生提取：支持切头静音、高/低通、可选额外滤镜(EQ/降噪)、防咬尾 apad + LUFS 归一、真峰值硬限幅。"""
    if not src.exists() or (src.suffix.lower() == ".mp4" and not has_audio_stream(src)):
        return False
    src_dur = probe_dur(src)
    st = min(max(0.0, start_s), max(0.0, src_dur - 0.10))
    use_d = min(dur_s, max(0.05, src_dur - st))
    if use_d < 0.06:
        return False
    chain = ["aresample=48000", "aformat=channel_layouts=stereo"]
    if head_mute_sec > 0.005:
        chain.append(f"volume=enable='between(t,0,{head_mute_sec:.3f})':volume=0")
    if highpass_hz > 0:
        chain.append(f"highpass=f={int(highpass_hz)}")
    if lowpass_hz > 0:
        chain.append(f"lowpass=f={int(lowpass_hz)}")
    if extra_af.strip():
        chain.append(extra_af.strip())
    fi = min(fade_in_s, use_d * 0.30)
    fo = min(fade_out_s, use_d * 0.30)
    fade_start = max(0.0, use_d - fo)
    if head_mute_sec > 0.005 and head_mute_sec + fi < use_d:
        chain.append(f"afade=t=in:st={head_mute_sec:.3f}:d={fi:.3f}")
    else:
        chain.append(f"afade=t=in:st=0:d={fi:.3f}")
    chain.append(f"afade=t=out:st={fade_start:.3f}:d={fo:.3f}")
    out_t = use_d
    if loudnorm_lufs is not None:
        # 尾部补 0.18s 静音防 loudnorm 前瞻缓冲咬掉最后一个音节
        chain.append("apad=pad_dur=0.18")
        chain.append(f"loudnorm=I={loudnorm_lufs:.1f}:TP={true_peak_db:.1f}:LRA=9")
        chain.append("aresample=48000")
        out_t = use_d + 0.18
    if abs(gain_db) > 0.01:
        chain.append(f"volume={gain_db:.2f}dB")
    lim_lin = min(0.99, max(0.06, 10.0 ** (true_peak_db / 20.0)))
    chain.append(f"alimiter=limit={lim_lin:.3f}:attack=5:release=50")

    subprocess.run([
        "ffmpeg", "-nostdin", "-y", "-v", "error", "-ss", f"{st:.3f}", "-t", f"{use_d:.3f}", "-i", str(src),
        "-t", f"{out_t:.3f}", "-vn", "-af", ",".join(chain), "-c:a", "pcm_s16le", str(dst_wav),
    ], check=True, stdin=subprocess.DEVNULL)
    return dst_wav.exists() and dst_wav.stat().st_size > 100


def extract_clean_audio(src: Path, dst_wav: Path, start_s: float, dur_s: float, gain_db: float = 0.0) -> bool:
    return extract_hygiene_audio(src, dst_wav, start_s, dur_s, gain_db=gain_db, true_peak_db=-1.5)


def fmt_srt_ts(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_timeline(cfg: dict, work_root: Path, video_dir: Path, out_mp4: Path,
                   fps: int = 24, w: int = 704, h: int = 1248, allow_still_fallback: bool = False,
                   audio_rules_path: Path | None = None, vo_blocks_path: Path | None = None) -> dict:
    scenes = cfg.get("scenes", [])
    rules = load_audio_rules(video_dir, audio_rules_path)
    shot_rules = rules.get("shots", {})
    default_fl2va_mute = bool(rules.get("default_fl2va_mute", True if rules else False))
    h3_lufs = float(rules.get("h3_target_lufs", -16.0))
    h3_tp = float(rules.get("h3_true_peak", -2.0))
    vo_lufs = float(rules.get("vo_target_lufs", -16.0))
    sfx_tp = float(rules.get("sfx_true_peak", -6.0))
    vo_blocks, vo_covered = resolve_vo_blocks(scenes, vo_blocks_path, rules)

    tmp = Path(tempfile.mkdtemp(prefix="final_cut_"))
    try:
        v_clips: list[Path] = []
        audio_events: list[tuple[float, Path]] = []
        srt_entries: list[str] = []
        spans: dict[str, tuple[float, float]] = {}
        t_cur = 0.0
        missing = []

        # 预计算每镜起止时间，方便防重叠截断与连续 VO 块对齐
        pre_t = 0.0
        pre_spans: list[tuple[str, float, float, str]] = []
        for s in scenes:
            sid = s["shot"]
            sr = shot_rules.get(sid, {})
            es = float(sr.get("edit_sec") or s.get("edit_sec") or (int(s.get("length_frames", 73)) / fps))
            pre_spans.append((sid, pre_t, pre_t + es, str(s.get("audio_mode", "sfx"))))
            pre_t += es

        for idx, s in enumerate(scenes):
            sid = s["shot"]
            amode = str(s.get("audio_mode", "sfx"))
            sr = shot_rules.get(sid, {})
            edit_sec = float(sr.get("edit_sec") or s.get("edit_sec") or (int(s.get("length_frames", 73)) / fps))
            mp4 = find_shot_mp4(video_dir, sid)
            seg_v = tmp / f"v_{idx:03d}_{sid}.mp4"

            default_head = 0.05 if amode in ("h3_speak", "sfx") else 0.12
            head_trim = float(sr.get("head_trim_sec", default_head))
            if mp4 is None:
                missing.append(sid)
                if not allow_still_fallback:
                    raise FileNotFoundError(f"缺失视频素材：{sid}（检索目录：{video_dir}）")
                img_p = work_root / s["ref_images"][0]
                make_still_fallback(img_p, edit_sec, seg_v, fps, w, h)
                mp4 = seg_v
            else:
                trim_video_clip(mp4, seg_v, head_trim, edit_sec, fps, w, h)
            v_clips.append(seg_v)
            spans[sid] = (t_cur, t_cur + edit_sec)

            # 声音分流（v10.5：h3_speak 与无外挂配音的 Ref2VA inner_vo 均直提 H3 原声；历史项目若有 scratch_audio/vo_blocks 则无损沿用）
            has_ext_vo = False
            if amode == "inner_vo":
                vo_rel = s.get("scratch_audio", "")
                vo_p = (work_root / vo_rel) if vo_rel else None
                has_ext_vo = (sid in vo_covered) or bool(vo_p and vo_p.exists())
            native_h3_voice = (amode == "h3_speak") or (amode == "inner_vo" and not has_ext_vo)
            if native_h3_voice and not sr.get("mute", False):
                full_dur = probe_dur(mp4)
                aud_off = float(sr.get("aud_offset_sec", 0.0))
                aud_seek = head_trim + aud_off
                avail_after_trim = max(0.2, full_dur - aud_seek - 0.05)
                if sr.get("max_aud_sec") is not None:
                    use_aud = min(avail_after_trim, float(sr["max_aud_sec"]))
                else:
                    tts_d = float(s.get("tts_dur") or 0)
                    use_aud = min(avail_after_trim, max(edit_sec, tts_d + 0.85)) if tts_d > 0 else avail_after_trim
                    # 仅在未手工精调 max_aud_sec 时，自动防止盖到下一条语音/心声
                    for j in range(idx + 1, len(pre_spans)):
                        if pre_spans[j][3] in ("h3_speak", "inner_vo"):
                            lim = pre_spans[j][1] - (t_cur + aud_off) - 0.05
                            if lim > 0.3:
                                use_aud = min(use_aud, lim)
                            break
                a_wav = tmp / f"a_{idx:03d}_{sid}_h3.wav"
                tgt_lufs = vo_lufs if amode == "inner_vo" else h3_lufs
                if extract_hygiene_audio(
                    mp4, a_wav, aud_seek, use_aud,
                    gain_db=float(sr.get("gain_db", 0.0)),
                    head_mute_sec=float(sr.get("head_mute_sec", 0.0)),
                    highpass_hz=int(sr.get("highpass_hz", 85)),
                    lowpass_hz=int(sr.get("lowpass_hz", 0)),
                    loudnorm_lufs=tgt_lufs,
                    true_peak_db=h3_tp,
                    fade_in_s=float(sr.get("fade_in_s", 0.04)),
                    fade_out_s=float(sr.get("fade_out_s", 0.10)),
                    extra_af=str(sr.get("extra_af", "")),
                ):
                    audio_events.append((t_cur + aud_off, a_wav))
            else:
                # 若属于 inner_vo 且未被连续 VO 块接管，则使用单镜 scratch_audio
                if amode == "inner_vo" and sid not in vo_covered:
                    vo_rel = s.get("scratch_audio", "")
                    vo_p = (work_root / vo_rel) if vo_rel else None
                    if vo_p and vo_p.exists():
                        vo_wav = tmp / f"a_{idx:03d}_{sid}_vo.wav"
                        if extract_hygiene_audio(
                            vo_p, vo_wav, 0.0, probe_dur(vo_p),
                            highpass_hz=85, loudnorm_lufs=vo_lufs, true_peak_db=h3_tp,
                        ):
                            audio_events.append((t_cur, vo_wav))
                # FL2VA 原生拟音：启用规则时默认静音，仅对 keep_sfx=true 白名单放行并强制 -6 dBTP 限幅
                keep_sfx = (not sr.get("mute", False)) and (
                    bool(sr.get("keep_sfx", False)) if default_fl2va_mute else True
                )
                if keep_sfx:
                    def_gain = -14.0 if amode in ("inner_vo", "lcut_cover") else -6.0
                    fx_wav = tmp / f"a_{idx:03d}_{sid}_fx.wav"
                    if extract_hygiene_audio(
                        mp4, fx_wav, head_trim, float(sr.get("max_aud_sec", edit_sec)),
                        gain_db=float(sr.get("gain_db", def_gain)),
                        head_mute_sec=float(sr.get("head_mute_sec", 0.0)),
                        highpass_hz=int(sr.get("highpass_hz", 60)),
                        lowpass_hz=int(sr.get("lowpass_hz", 0)),
                        loudnorm_lufs=None,
                        true_peak_db=float(sr.get("true_peak_db", sfx_tp)),
                        fade_in_s=0.03, fade_out_s=0.08,
                    ):
                        audio_events.append((t_cur, fx_wav))

            dlg = str(s.get("dialogue", "")).strip()
            if dlg:
                sub_dur = float(s.get("tts_dur") or edit_sec)
                prefix = "（心声）" if amode == "inner_vo" else ""
                srt_entries.append(
                    f"{len(srt_entries)+1}\n{fmt_srt_ts(t_cur)} --> {fmt_srt_ts(t_cur + max(0.8, sub_dur))}\n{prefix}{dlg}\n"
                )
            t_cur += edit_sec

        # 注入连续心声母带块（如 Seed Audio 1.0 VO1..VO5），统一 -16 LUFS
        for b_idx, blk in enumerate(vo_blocks):
            st_t = spans[blk["start_shot"]][0] + blk["delay_sec"]
            ed_t = spans[blk["end_shot"]][1]
            max_span = max(0.5, ed_t - st_t - 0.05)
            wav_d = probe_dur(blk["file"])
            out_vo = tmp / f"vo_blk_{b_idx:02d}_{blk['key']}.wav"
            if extract_hygiene_audio(
                blk["file"], out_vo, 0.0, min(wav_d, max_span),
                gain_db=blk["gain_db"], highpass_hz=85,
                loudnorm_lufs=vo_lufs, true_peak_db=h3_tp,
                fade_in_s=0.03, fade_out_s=0.08,
                extra_af=blk.get("extra_af", ""),
            ):
                audio_events.append((st_t, out_vo))

        # 拼接纯视频轨
        concat_txt = tmp / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in v_clips), encoding="utf-8")
        vid_only = tmp / "master_video.mp4"
        subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(vid_only)], check=True, stdin=subprocess.DEVNULL)

        # 合成 3 层混音：微弱粉红噪声环境底噪(-46dB) + 全集对白/心声/拟音 + -14 LUFS 标准化
        mix_wav = tmp / "master_audio.wav"
        cmd = [
            "ffmpeg", "-nostdin", "-y", "-v", "error",
            "-f", "lavfi", "-t", f"{t_cur:.3f}", "-i", "anoisesrc=c=pink:r=48000:a=0.004",
        ]
        filters = ["[0:a]lowpass=f=800,aformat=channel_layouts=stereo[bed]"]
        mix_labels = ["[bed]"]
        for i, (onset, ap) in enumerate(audio_events, start=1):
            cmd += ["-i", str(ap)]
            ms = int(round(onset * 1000))
            filters.append(f"[{i}:a]adelay={ms}|{ms}[a{i}]")
            mix_labels.append(f"[a{i}]")
        filters.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
            f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,alimiter=limit=0.89[out]"
        )
        cmd += ["-filter_complex", ";".join(filters), "-map", "[out]", "-ar", "48000", "-t", f"{t_cur:.3f}", str(mix_wav)]
        subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)

        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([
            "ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(vid_only), "-i", str(mix_wav),
            "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-shortest", str(out_mp4),
        ], check=True, stdin=subprocess.DEVNULL)
        srt_p = out_mp4.with_suffix(".srt")
        srt_p.write_text("\n".join(srt_entries), encoding="utf-8")
        return {
            "out_mp4": str(out_mp4), "srt": str(srt_p), "dur": round(probe_dur(out_mp4), 2),
            "shots": len(scenes), "audio_clips": len(audio_events), "vo_blocks": len(vo_blocks), "missing": missing,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="红果 AI 短剧 v9.4 Stage 7 自动精剪与音频卫生混音成片")
    ap.add_argument("config", type=Path, help="storyboard.json 路径")
    ap.add_argument("--video-dir", type=Path, default=None, help="视频片段目录（默认 <root>/videos）")
    ap.add_argument("--audio-rules", type=Path, default=None, help="逐镜音频卫生规则 JSON（默认自动读取 <video-dir>/audio_clean_rules.json）")
    ap.add_argument("--vo-blocks", type=Path, default=None, help="连续心声母带清单 JSON（如 seed_audio_v1/manifest.json）")
    ap.add_argument("--out", type=Path, default=None, help="输出成片路径（默认 <root>/final/<ep>_master.mp4）")
    ap.add_argument("--allow-still-fallback", action="store_true", help="缺失镜暂时用首帧兜底（调试用）")
    args = ap.parse_args()

    wroot = args.config.resolve().parent
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    vdir = args.video_dir or (wroot / "videos")
    ep_tag = str(cfg.get("episode", "EP01")).replace(".", "")
    out_mp4 = args.out or (wroot / "final" / f"{ep_tag}_master.mp4")
    res = build_timeline(
        cfg, wroot, vdir, out_mp4, fps=int(cfg.get("fps", 24)),
        allow_still_fallback=args.allow_still_fallback,
        audio_rules_path=args.audio_rules, vo_blocks_path=args.vo_blocks,
    )
    print(f"[OK] 成片合成完成：{res['out_mp4']} ({res['shots']} 镜 · {res['dur']}s · 音轨素材 {res['audio_clips']} 条 · VO块 {res['vo_blocks']} · 字幕 {res['srt']} · 缺失 {len(res['missing'])})")


if __name__ == "__main__":
    main()
