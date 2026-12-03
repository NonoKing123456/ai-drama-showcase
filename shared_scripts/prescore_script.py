#!/usr/bin/env python3
"""模式 C · Stage 1.5 预配音节奏锁核心确定性 CLI（shared_scripts/prescore_script.py）：
  1) extract <ep_dir>         : 从 01_文学剧本.md 抽取全部台词/心声（兼容加粗与非加粗）生成 epXX_voice_script.json
  2) synth <ep_dir>           : 调 MiniMax speech-2.8-hd 整段合配 + word 级时间戳 -> voice_master/Lxx.wav + 01b_voice_timing.json/.md + epXX_radio_preview.wav
  3) attach-existing <ep_dir> : 将 01b_voice_timing.json 的 Lxx 自动匹配回写至已有 epXX_shots.json 的 voice_line_id
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from minimax_tts import PRESET_CAST, count_cn_chars, synth_minimax

FRAME_GRID = (73, 90, 107, 124, 141, 161)
H3_PAD_MIN = 0.75
H3_PAD_REC = 0.95

# 兼容 **姜离（心声）**：xxx 与 姜离（心声）：xxx 及 姜离：xxx（排除 markdown 标题与元信息行）
LINE_RE = re.compile(
    r"^(?:\*\*)?([\u4e00-\u9fff]{1,6})(?:\*\*)?"
    r"(?:\s*[（(]([^）)]{1,24})[）)])?"
    r"(?:\*\*)?\s*[：:]\s*(.+)$"
)
NON_SPEAKER_PREFIXES = {
    "场次", "场景", "地点", "时间", "人物", "道具", "备注", "画外", "旁白注",
    "集数", "标题", "梗概", "钩子", "节拍", "音乐", "音效", "转场", "镜头",
    "核心", "主线", "伏笔", "提示", "字数", "台词", "动作", "画面", "风格",
}
CLAUSE_PUNCT = set("，。！？；…!?,;—")


def strip_cn(text: str) -> str:
    return "".join(re.findall(r"[\u4e00-\u9fff]", str(text)))


def sha1_text(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def resolve_bible(ep_dir: Path, bible_override: Path | None = None) -> tuple[Path, dict]:
    cands = [bible_override] if bible_override else [ep_dir / "series_bible.json", ep_dir.parent / "series_bible.json"]
    for c in cands:
        if c and c.is_file():
            return c.resolve(), json.loads(c.read_text(encoding="utf-8"))
    sys.exit(f"[FAIL] 未找到 series_bible.json（检查目录：{ep_dir}）")


def probe_dur(p: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(p)], text=True
    )
    return float(out.strip())


def trim_and_normalize_48k(wav_path: Path, mode: str = "h3_speak") -> float:
    """温和去头尾死静音（-50dB，头保留 0.08s 防切轻辅音，尾保留 0.12s 防咬尾），统一 48kHz mono PCM。
    对 inner_vo 额外叠加近场清亮 EQ + 极轻 28ms 脑内微空间包络，与实境 h3_speak 形成一耳朵清晰的双轨声场隔离。
    """
    tmp = wav_path.with_suffix(".norm.wav")
    base_af = (
        "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.08,"
        "areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.12,areverse"
    )
    if mode == "inner_vo":
        af = (
            f"{base_af},"
            "highpass=f=130,"
            "equalizer=f=3200:t=q:w=1.2:g=3.0,"
            "equalizer=f=8500:t=q:w=1.0:g=2.5,"
            "aecho=0.82:0.88:28:0.14,"
            "aresample=48000"
        )
    else:
        af = f"{base_af},highpass=f=80,aresample=48000"
    subprocess.run(
        ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(wav_path),
         "-af", af, "-ac", "1", "-c:a", "pcm_s16le", str(tmp)],
        check=True, stdin=subprocess.DEVNULL,
    )
    if tmp.exists() and tmp.stat().st_size > 1000:
        tmp.replace(wav_path)
    return probe_dur(wav_path)


def split_clauses_text(dialogue: str) -> list[str]:
    out, buf = [], ""
    s = dialogue.strip()
    i = 0
    while i < len(s):
        ch = s[i]
        buf += ch
        if ch in CLAUSE_PUNCT:
            while i + 1 < len(s) and s[i + 1] in CLAUSE_PUNCT:
                i += 1
                buf += s[i]
            if buf.strip():
                out.append(buf.strip())
            buf = ""
        i += 1
    if buf.strip():
        out.append(buf.strip())
    return out or [s]


def parse_sub_clauses(dialogue: str, sub_path: Path | None, total_dur: float) -> tuple[list[dict], str]:
    """基于 MiniMax subtitle_file (word/sentence JSON) 按子句标点提取毫秒切点，缺失时按字数比例优雅回退。"""
    raw_clauses = split_clauses_text(dialogue)
    if sub_path and sub_path.is_file():
        try:
            sub_data = json.loads(sub_path.read_text(encoding="utf-8"))
            tokens: list[tuple[str, float, float]] = []
            items = sub_data if isinstance(sub_data, list) else sub_data.get("subtitles", [])
            for seg in items:
                if not isinstance(seg, dict):
                    continue
                tw = seg.get("timestamped_words") or seg.get("words") or []
                if tw:
                    for w in tw:
                        txt = str(w.get("word") or w.get("text") or "")
                        tb = float(w.get("time_begin", 0)) / 1000.0
                        te = float(w.get("time_end", 0)) / 1000.0
                        for ch in strip_cn(txt):
                            tokens.append((ch, tb, te))
                else:
                    txt = strip_cn(str(seg.get("text", "")))
                    tb = float(seg.get("time_begin", 0)) / 1000.0
                    te = float(seg.get("time_end", 0)) / 1000.0
                    if txt:
                        step = (te - tb) / len(txt)
                        for k, ch in enumerate(txt):
                            tokens.append((ch, tb + k * step, tb + (k + 1) * step))
            if tokens:
                clauses_out = []
                cur = 0
                prev_end = 0.0
                for idx_c, c_txt in enumerate(raw_clauses):
                    c_cn = strip_cn(c_txt)
                    n = len(c_cn)
                    if n == 0 or cur >= len(tokens):
                        st = prev_end
                        ed = total_dur if idx_c == len(raw_clauses) - 1 else st
                    else:
                        end_i = min(len(tokens) - 1, cur + n - 1)
                        st = tokens[cur][1] if idx_c > 0 else 0.0
                        ed = tokens[end_i][2]
                        cur = end_i + 1
                    st = round(max(0.0, min(st, total_dur)), 2)
                    ed = round(max(st, min(ed, total_dur)), 2)
                    if idx_c == len(raw_clauses) - 1:
                        ed = round(total_dur, 2)
                    clauses_out.append({"text": c_txt, "start": st, "end": ed, "dur": round(ed - st, 2)})
                    prev_end = ed
                return clauses_out, "minimax_word_sub"
        except Exception:
            pass

    # Fallback: 按汉字数比例分配
    weights = [max(1, len(strip_cn(c))) for c in raw_clauses]
    tot_w = sum(weights) or 1
    clauses_out, cur_t = [], 0.0
    for idx_c, (c_txt, w) in enumerate(zip(raw_clauses, weights)):
        ed = total_dur if idx_c == len(raw_clauses) - 1 else round(cur_t + total_dur * (w / tot_w), 2)
        clauses_out.append({"text": c_txt, "start": round(cur_t, 2), "end": round(ed, 2), "dur": round(ed - cur_t, 2)})
        cur_t = ed
    return clauses_out, "char_ratio_fallback"


def detect_episode_tag(ep_dir: Path) -> str:
    for p in sorted(ep_dir.glob("ep*_shots.json")):
        m = re.match(r"(ep\d+)_shots\.json$", p.name, re.I)
        if m:
            return m.group(1).lower()
    m = re.search(r"(ep\d+)", ep_dir.name, re.I)
    return m.group(1).lower() if m else "ep01"


def cmd_extract(args: argparse.Namespace) -> None:
    ep_dir = args.ep_dir.resolve()
    bible_path, bible = resolve_bible(ep_dir, args.bible)
    script_p = ep_dir / args.script
    if not script_p.is_file():
        sys.exit(f"[FAIL] 剧本文件不存在：{script_p}")

    ep_tag = args.episode.lower().replace(".", "") if args.episode else detect_episode_tag(ep_dir)
    out_p = ep_dir / f"{ep_tag}_voice_script.json"

    name_to_char: dict[str, tuple[str, dict]] = {}
    for cid, cinfo in bible.get("characters", {}).items():
        nc = str(cinfo.get("name_cn", "")).strip()
        if nc:
            name_to_char[nc] = (cid, cinfo)

    existing_by_dlg: dict[str, dict] = {}
    if out_p.exists() and not args.overwrite:
        try:
            old = json.loads(out_p.read_text(encoding="utf-8"))
            for ln in old.get("lines", []):
                existing_by_dlg[strip_cn(ln.get("dialogue", ""))] = ln
        except Exception:
            pass

    lines_out = []
    idx = 0
    for ln_no, raw in enumerate(script_p.read_text(encoding="utf-8").splitlines(), start=1):
        s = raw.strip()
        if not s or s.startswith("#") or s.startswith(">") or s.startswith("---"):
            continue
        m = LINE_RE.match(s)
        if not m:
            continue
        who = m.group(1).strip()
        cue = (m.group(2) or "").strip()
        body = m.group(3).strip().strip("“”\"'")
        if who in NON_SPEAKER_PREFIXES or len(strip_cn(body)) < 1:
            continue
        # 若角色不在圣经里且不含引号/非中文人名常见后缀，做一层保护：仅收录已知角色或原文带引号的对白
        if who not in name_to_char and not any(q in m.group(3) for q in ("“", "\"", "「")):
            continue

        idx += 1
        lid = f"L{idx:02d}"
        is_vo = ("心声" in cue) or ("内心" in cue) or ("OS" in cue.upper())
        mode = "inner_vo" if is_vo else "h3_speak"
        cid, cinfo = name_to_char.get(who, (who, {}))
        vcfg = cinfo.get("voice", {})
        preset_key = vcfg.get("minimax_preset", "lively_heroine")
        base = PRESET_CAST.get(preset_key, PRESET_CAST["lively_heroine"])

        # 保留既有已标定参数（若文本未变）
        prev = existing_by_dlg.get(strip_cn(body), {})
        def_emo = "auto" if is_vo else base["default_emotion"]
        def_timbre = 12 if is_vo else base.get("default_timbre", 0)
        entry = {
            "line_id": lid,
            "script_line": ln_no,
            "speaker": cid,
            "speaker_cn": who,
            "cue": cue,
            "mode": mode,
            "dialogue": body,
            "tts_text": prev.get("tts_text") or body,
            "emotion": prev.get("emotion") or def_emo,
            "speed": float(prev.get("speed", base["default_speed"])),
            "intensity": int(prev.get("intensity", base["default_intensity"])),
            "timbre": int(prev.get("timbre", def_timbre)),
            "model": prev.get("model") or "speech-2.8-hd",
            "seed": int(prev.get("seed", 1000 + idx)),
        }
        lines_out.append(entry)

    payload = {
        "schema_version": "v10.3",
        "episode": ep_tag.upper(),
        "script_file": args.script,
        "series_bible": str(bible_path),
        "lines": lines_out,
    }
    out_p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    n_vo = sum(1 for x in lines_out if x["mode"] == "inner_vo")
    n_sp = len(lines_out) - n_vo
    print(f"[OK] extract -> {out_p} (共 {len(lines_out)} 条：h3_speak={n_sp}, inner_vo={n_vo})")


def build_radio_preview(wavs: list[Path], out_wav: Path, gap_sec: float = 0.45) -> float:
    """按剧本顺序拼接所有 Lxx.wav，每条间插 0.45s 轻停顿，统一 -16 LUFS 响度输出广播剧盲听母带。"""
    if not wavs:
        return 0.0
    tmp_dir = Path(tempfile.mkdtemp(prefix="radio_prev_"))
    try:
        gap_wav = tmp_dir / "gap.wav"
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "lavfi", "-t", f"{gap_sec:.3f}",
             "-i", "anullsrc=r=48000:cl=mono", "-c:a", "pcm_s16le", str(gap_wav)],
            check=True, stdin=subprocess.DEVNULL,
        )
        lst = tmp_dir / "concat.txt"
        lines = []
        for i, wp in enumerate(wavs):
            lines.append(f"file '{wp.as_posix()}'")
            if i + 1 < len(wavs):
                lines.append(f"file '{gap_wav.as_posix()}'")
        lst.write_text("\n".join(lines), encoding="utf-8")
        raw_cat = tmp_dir / "raw_cat.wav"
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "concat", "-safe", "0",
             "-i", str(lst), "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(raw_cat)],
            check=True, stdin=subprocess.DEVNULL,
        )
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(raw_cat),
             "-af", "highpass=f=80,loudnorm=I=-16.0:TP=-1.5:LRA=9,aresample=48000",
             "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
            check=True, stdin=subprocess.DEVNULL,
        )
        return probe_dur(out_wav)
    finally:
        for f in tmp_dir.glob("*"):
            f.unlink(missing_ok=True)
        tmp_dir.rmdir()


def render_timing_md(timing: dict, out_md: Path) -> None:
    lines_md = [
        f"# {timing['episode']} 预配音精准时长锚点表（Stage 1.5 · 模式 C）",
        "",
        f"> 总计 **{len(timing['lines'])} 条**（实测干声总长 **{timing['total_voice_sec']:.2f}s**；广播剧盲听小样：`{timing.get('radio_preview', '')}`）。",
        "> **导演排镜用法**：带台词/心声镜请标注对应 `voice_line_id`；`inner_vo` 跨镜直接按「子句毫秒切点」分配各镜 `edit_sec`（成片整条连贯铺轨，不切碎音频）；`h3_speak` 按推荐 H3 桶排镜（已含 `+0.75s~+0.95s` 安全垫）；纯无声动作/反应镜 100% 自由掌控时长。",
        "",
        "| ID | 角色 | 模式 | 实测时长 | 建议 H3 桶 / 打包 | 原文与子句毫秒切点 |",
        "| :--- | :--- | :--- | :---: | :--- | :--- |",
    ]
    for it in timing["lines"]:
        mode = it["mode"]
        dur = it["tts_dur"]
        if mode == "h3_speak":
            min_f, rec_f = it["h3_min_frames"], it["h3_rec_frames"]
            pack = "可配L-cut双镜打包" if dur <= 4.2 else "单镜独占"
            h3_col = f"{min_f}f(推{rec_f}f) · {pack}"
        else:
            h3_col = "整段VO_block铺轨"
        clause_str = " / ".join(f"`{c['start']:.2f}-{c['end']:.2f}s` {c['text']}" for c in it.get("clauses", []))
        lines_md.append(f"| `{it['line_id']}` | {it['speaker_cn']} | `{mode}` | **{dur:.2f}s** | {h3_col} | {clause_str} |")
    out_md.write_text("\n".join(lines_md) + "\n", encoding="utf-8")


def cmd_synth(args: argparse.Namespace) -> None:
    ep_dir = args.ep_dir.resolve()
    ep_tag = args.episode.lower().replace(".", "") if args.episode else detect_episode_tag(ep_dir)
    vs_path = ep_dir / f"{ep_tag}_voice_script.json"
    if not vs_path.is_file():
        sys.exit(f"[FAIL] 请先运行 extract 生成 {vs_path}")

    vs = json.loads(vs_path.read_text(encoding="utf-8"))
    bible_path, bible = resolve_bible(ep_dir, args.bible)
    pron_dict = bible.get("pronunciation_dict")
    fps = float(bible.get("fps", 24))

    target_ids = set(x.strip() for x in args.lines.split(",") if x.strip()) if args.lines else None
    out_dir = ep_dir / "voice_master"
    out_dir.mkdir(parents=True, exist_ok=True)

    timing_json_p = ep_dir / "01b_voice_timing.json"
    old_timing = {}
    if timing_json_p.is_file():
        try:
            for it in json.loads(timing_json_p.read_text(encoding="utf-8")).get("lines", []):
                old_timing[it["line_id"]] = it
        except Exception:
            pass

    results = []
    wav_list = []
    for idx_i, ln in enumerate(vs.get("lines", []), start=1):
        lid = ln["line_id"]
        spk = ln["speaker"]
        cinfo = bible.get("characters", {}).get(spk, {})
        vcfg = cinfo.get("voice", {})
        preset_key = vcfg.get("minimax_preset", "lively_heroine")
        base = PRESET_CAST.get(preset_key, PRESET_CAST["lively_heroine"])

        voice_id = str(vcfg.get("voice_id", "") or "").strip()
        tw = None if voice_id else (vcfg.get("timbre_weights") or base["timbre_weights"])
        pitch = int(vcfg.get("pitch", base["pitch"]))
        tts_text = str(ln.get("tts_text") or ln["dialogue"]).strip()
        dlg = str(ln["dialogue"]).strip()
        emo = str(ln.get("emotion", "auto"))
        spd = float(ln.get("speed", base["default_speed"]))
        inten = int(ln.get("intensity", base["default_intensity"]))
        timbre = int(ln.get("timbre", 12 if ln["mode"] == "inner_vo" else base.get("default_timbre", 0)))
        model = str(ln.get("model", "speech-2.8-hd"))
        seed = ln.get("seed")

        sig_payload = json.dumps(
            {"tts_text": tts_text, "spk": spk, "voice_id": voice_id, "tw": tw, "emo": emo,
             "spd": spd, "inten": inten, "timbre": timbre, "model": model, "seed": seed, "pron": pron_dict},
            sort_keys=True, ensure_ascii=False,
        )
        p_sha1 = sha1_text(sig_payload)
        d_sha1 = sha1_text(strip_cn(dlg))

        wav_p = out_dir / f"{lid}.wav"
        sub_p = out_dir / f"{lid}.sub.json"
        prev_it = old_timing.get(lid, {})
        need_synth = (
            args.force
            or (target_ids is not None and lid in target_ids)
            or (not wav_p.exists())
            or wav_p.stat().st_size < 2000
            or (target_ids is None and prev_it.get("params_sha1") != p_sha1)
        )
        if target_ids is not None and lid not in target_ids and wav_p.exists() and wav_p.stat().st_size >= 2000:
            need_synth = False

        if need_synth:
            for attempt in range(1, 6):
                try:
                    synth_minimax(
                        tts_text, wav_p,
                        voice_id=voice_id, timbre_weights=tw, pitch=pitch,
                        emotion=emo, speed=spd, intensity=inten,
                        voice_modify_timbre=timbre, model=model,
                        subtitle_enable=True, subtitle_type="word",
                        language_boost="Chinese", pronunciation_dict=pron_dict,
                        sample_rate=44100, seed=seed,
                    )
                    break
                except Exception as e:
                    if "1002" in str(e) or "rate limit" in str(e).lower():
                        wait_s = 10 * attempt
                        print(f"  [RATE-LIMIT] {lid} 等待 {wait_s}s 重试 ({attempt}/5)...", flush=True)
                        time.sleep(wait_s)
                    else:
                        raise
            dur = trim_and_normalize_48k(wav_p, mode=ln["mode"])
            print(f"  [SYNTH {idx_i:02d}/{len(vs['lines'])}] {lid} ({ln['mode']}) {ln['speaker_cn']} | {dur:.2f}s | {tts_text[:34]}", flush=True)
            time.sleep(args.interval)
        else:
            dur = probe_dur(wav_p)
            print(f"  [CACHE {idx_i:02d}/{len(vs['lines'])}] {lid} ({ln['mode']}) {ln['speaker_cn']} | {dur:.2f}s", flush=True)

        clauses, t_src = parse_sub_clauses(dlg, sub_p if sub_p.exists() else None, dur)
        min_f, rec_f = recommend_h3_frames(dur, fps)
        rec = {
            "line_id": lid,
            "speaker": spk,
            "speaker_cn": ln["speaker_cn"],
            "mode": ln["mode"],
            "emotion": emo,
            "dialogue": dlg,
            "tts_text": tts_text,
            "dialogue_sha1": d_sha1,
            "params_sha1": p_sha1,
            "tts_dur": round(dur, 2),
            "cn_chars": count_cn_chars(dlg),
            "wav_path": f"voice_master/{lid}.wav",
            "sub_path": f"voice_master/{lid}.sub.json" if sub_p.exists() else "",
            "timing_source": t_src,
            "h3_min_frames": min_f if ln["mode"] == "h3_speak" else 73,
            "h3_rec_frames": rec_f if ln["mode"] == "h3_speak" else 73,
            "clauses": clauses,
        }
        results.append(rec)
        wav_list.append(wav_p)

    radio_rel = ""
    radio_dur = 0.0
    if not args.no_preview and wav_list:
        radio_p = ep_dir / f"{ep_tag}_radio_preview.wav"
        radio_dur = build_radio_preview(wav_list, radio_p)
        radio_rel = radio_p.name
        print(f"[OK] 广播剧盲听母带已生成：{radio_p} ({radio_dur:.2f}s, -16 LUFS)", flush=True)

    timing_payload = {
        "schema_version": "v10.3",
        "episode": ep_tag.upper(),
        "total_voice_sec": round(sum(x["tts_dur"] for x in results), 2),
        "radio_preview": radio_rel,
        "radio_preview_sec": round(radio_dur, 2),
        "lines": results,
    }
    timing_json_p.write_text(json.dumps(timing_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    timing_md_p = ep_dir / "01b_voice_timing.md"
    render_timing_md(timing_payload, timing_md_p)
    print(f"[OK] 精准时长锚点表已生成：{timing_json_p.name} & {timing_md_p.name} ({len(results)} 条)")


def cmd_attach_existing(args: argparse.Namespace) -> None:
    ep_dir = args.ep_dir.resolve()
    ep_tag = args.episode.lower().replace(".", "") if args.episode else detect_episode_tag(ep_dir)
    timing_p = ep_dir / "01b_voice_timing.json"
    shots_p = ep_dir / f"{ep_tag}_shots.json"
    if not timing_p.is_file() or not shots_p.is_file():
        sys.exit(f"[FAIL] 需要 {timing_p} 与 {shots_p}")

    timing = json.loads(timing_p.read_text(encoding="utf-8"))
    ep_cfg = json.loads(shots_p.read_text(encoding="utf-8"))
    lines = timing.get("lines", [])
    line_cn = [(ln["line_id"], strip_cn(ln["dialogue"]), ln["mode"]) for ln in lines]

    cursor = 0
    matched = 0
    unmatched = []
    for s in ep_cfg.get("shots", []):
        am = s.get("audio_mode", "")
        dlg_cn = strip_cn(s.get("dialogue", ""))
        if am not in ("h3_speak", "inner_vo") or not dlg_cn:
            continue
        found = ""
        # 优先从 cursor 附近匹配，支持跨多镜共用同一 inner_vo Lxx
        for idx_l in range(max(0, cursor - 1), len(line_cn)):
            lid, l_cn, l_mode = line_cn[idx_l]
            if dlg_cn in l_cn or l_cn in dlg_cn:
                found = lid
                cursor = idx_l
                break
        if not found:
            for idx_l, (lid, l_cn, _) in enumerate(line_cn):
                if dlg_cn in l_cn or l_cn in dlg_cn:
                    found = lid
                    cursor = idx_l
                    break
        if found:
            s["voice_line_id"] = found
            matched += 1
        else:
            unmatched.append((s["shot"], s.get("dialogue", "")[:24]))

    shots_p.write_text(json.dumps(ep_cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] attach-existing -> {shots_p.name} (成功挂载 {matched} 镜 voice_line_id，未匹配 {len(unmatched)})")
    for sid, txt in unmatched:
        print(f"  [WARN] 未匹配 {sid}: {txt}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Stage 1.5 模式 C 预配音节奏锁 CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("extract", help="从 01_文学剧本.md 抽取台词/心声生成 epXX_voice_script.json")
    p1.add_argument("ep_dir", type=Path)
    p1.add_argument("--script", default="01_文学剧本.md")
    p1.add_argument("--bible", type=Path, default=None)
    p1.add_argument("--episode", default="")
    p1.add_argument("--overwrite", action="store_true")

    p2 = sub.add_parser("synth", help="调用 MiniMax speech-2.8-hd 整段合配 + 生成词级时间戳表与广播剧小样")
    p2.add_argument("ep_dir", type=Path)
    p2.add_argument("--bible", type=Path, default=None)
    p2.add_argument("--episode", default="")
    p2.add_argument("--lines", default="", help="仅热重录指定条目，逗号分隔如 L04,L09")
    p2.add_argument("--force", action="store_true")
    p2.add_argument("--interval", type=float, default=1.5)
    p2.add_argument("--no-preview", action="store_true")

    p3 = sub.add_parser("attach-existing", help="把 01b_voice_timing.json 的 Lxx 自动挂载到已有 epXX_shots.json")
    p3.add_argument("ep_dir", type=Path)
    p3.add_argument("--episode", default="")

    args = ap.parse_args()
    if args.cmd == "extract":
        cmd_extract(args)
    elif args.cmd == "synth":
        cmd_synth(args)
    elif args.cmd == "attach-existing":
        cmd_attach_existing(args)


if __name__ == "__main__":
    main()
