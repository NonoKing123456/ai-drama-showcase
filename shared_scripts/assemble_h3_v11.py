#!/usr/bin/env python3
"""Stage 3 · v11.2 MiniMax H3 原生音画多镜短包提示词确定性拼装器。
严格对齐官方 ref-en.txt 与 standards/H3_音画多镜执行规范_v4.md：
  - 有台词/心声段自动注入 <Audio k> 音色绑定与 <d>[Chinese]...</d>；无台词段强制 0 <Audio>/<d> 且 >=10 词具象物理干声拟音；
  - 锁死 non_diegetic_music: N/A（零 BGM），严格遵守 ref-en:246（仅段首定义一次 traits，正文绝不复读）；
  - 精准注入 [Shot 1] 与 [Shot N] At MM:SS.mmm, the camera cuts to ...，校验未替换占位符与音画冲突。
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

BANNED_PATTERNS = [
    (r"\bholds?\s+the\s+opening\s+pose\s+briefly\b|\bholds?\s+the\s+pose\s+briefly\b", "无首帧残留发呆句 holds pose briefly"),
    (r"\b0\.\d+\s*seconds?\b", "伪微秒时间切片（H3 无法控 0.xs）"),
    (r"\bwet\s+crimson\s+smudge\b", "高危误触发词 wet crimson smudge（会演成流血）"),
    (r"\bcrumpled\s+paper\s+ball\b", "高危误触发词 crumpled paper ball（会熔成石头）"),
]


def count_words(text: str) -> int:
    clean = re.sub(r"<d>.*?</d>", " ", text, flags=re.DOTALL)
    clean = re.sub(r"<[^>]+>|\[[^\]]+\]", " ", clean)
    return len(re.findall(r"[A-Za-z0-9'-]+", clean))


def _article_for(phrase: str) -> str:
    return "an" if re.match(r"^[aeiouAEIOU]", phrase.strip()) else "a"


def format_line_clause(lv: dict, tone: str, is_first: bool) -> str:
    subj_raw = lv.get("subject_tag") or lv["voice_desc"]
    subj = subj_raw[0].upper() + subj_raw[1:] if (subj_raw and not subj_raw.startswith("<")) else subj_raw
    stag = lv["speaker_tag"]
    atag = lv["audio_tag"]
    vdesc = lv["voice_desc"]
    txt = lv["text"].strip()
    poss = "her" if lv.get("pronoun", "she") == "she" else "his"
    tone_s = (tone or "clear, natural").strip()
    art = _article_for(tone_s)
    pace_hint = str(lv.get("pace_hint_en", "")).strip()
    pace_tail = f" {pace_hint}" if (pace_hint and "pace" not in tone_s.lower()) else ""
    end_dot = "" if txt.endswith(("。", "！", "？", "，", "、", "…", ".", "!", "?")) else "."
    if lv["mode"] == "inner_vo":
        if is_first:
            lead_vo = f"An off-screen inner voiceover ({stag}), {vdesc} whose timbre follows {atag},"
            return f"{lead_vo} is heard in {art} {tone_s} tone{pace_tail}: <d>[Chinese] {txt}</d>{end_dot}"
        return f"The off-screen inner voiceover ({stag}) continues in {art} {tone_s} tone{pace_tail}: <d>[Chinese] {txt}</d>{end_dot}"
    if is_first:
        if lv.get("subject_tag"):
            lead = f"{subj} ({stag}), {vdesc} whose timbre follows {atag},"
        else:
            lead = f"{subj} ({stag}), whose timbre follows {atag},"
    else:
        lead = f"{subj} ({stag})"
    return f"{lead} says in {art} {tone_s} tone{pace_tail}, <d>[Chinese] {txt}</d>{end_dot}"


def assemble_one(card: dict, slot: dict) -> tuple[str, dict, list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    env_details = slot.get("env_details") or {}
    # 1. subject_definitions
    subj_lines: list[str] = []
    ret_lines: list[str] = []
    for s in card.get("subjects", []):
        tag = s["tag"]
        ptag = s["picture_tag"]
        shots_str = ", ".join(s.get("appears_in_shots", []))
        kind = s["kind"]
        if kind == "character":
            who = s.get("who_en", "the character")
            traits = s.get("traits", "").strip()
            desc = f"{tag} is {who}, as shown in {ptag}" + (f", with {traits}." if traits else ".")
            ret = f"{tag} (appears in {shots_str}): fully_preserved - identity, hair, and outfit retained."
        elif kind == "environment":
            ak = s.get("asset_key", "")
            det = (env_details.get(ak) or env_details.get(s.get("cam_view", "")) or "").strip()
            name_en = s.get("name_en", "scene")
            desc = f"{tag} is the {name_en} environment shown in {ptag}" + (f", featuring {det}." if det else ".")
            ret = f"{tag} (appears in {shots_str}): fully_preserved - environment architecture and lighting retained."
        elif kind == "prop":
            desc_en = s.get("desc_en", "the key prop")
            desc = f"{tag} is {desc_en}, as shown in {ptag}."
            ret = f"{tag} (appears in {shots_str}): fully_preserved - prop shape, color, and details retained."
        else:
            continue
        subj_lines.append(desc)
        ret_lines.append(ret)

    # 1b. 若本段含说话人参考音，追加 <Audio k> 定义与 retention
    # 凡在本段仅播 inner_vo（纯心声不开口）的角色，绝不把 <Audio k> 绑到画内 <Subject N>，防 H3 强触发对口型
    has_aud = bool(card.get("has_ref_audio")) and bool(card.get("ref_audios"))
    speaking_chars = {
        lv.get("speaker") for lv in (card.get("lines") or {}).values()
        if lv.get("mode") == "speak"
    }
    for a in (card.get("ref_audios", []) if has_aud else []):
        spk_key = a.get("char_key") or a.get("speaker")
        if spk_key in speaking_chars:
            owner = a.get("subject_tag") or a.get("voice_desc", "the speaker")
        else:
            owner = "an off-screen inner voiceover narrator"
        subj_lines.append(f"{a['audio_tag']} is the voice-timbre reference for {owner} ({a['speaker_tag']}).")
        ret_lines.append(f"{a['audio_tag']}: reference - speech follows {a['audio_tag']}'s voice timbre without copying the original signal.")

    # 2. summary（严格遵守 ref-en:319，不复读 Picture 映射表）
    summary_body = str(slot.get("summary", "")).strip()
    if not summary_body:
        errors.append("summary 为空")
    prefix = "[reference generation + audio reference]" if has_aud else "[reference generation]"
    summary_line = f"{prefix} {summary_body}"

    # 3. detailed_description
    style_lock = card.get("style_lock", "3D CG Chinese xianxia donghua animation")
    lighting = card.get("lighting_baseline", "").strip()
    desc_lines = [f"The target video is in {style_lock} style. {lighting}".strip()]

    slot_shots = {int(sh["shot_index"]): sh for sh in slot.get("shots", [])}
    card_shots = card.get("shots", [])
    card_lines = card.get("lines") or {}
    slot_tones = slot.get("line_tones") or {}
    seen_speakers: set[str] = set()
    if len(slot_shots) != len(card_shots):
        errors.append(f"镜头数不匹配：slot={len(slot_shots)} vs card={len(card_shots)}")

    for csh in card_shots:
        idx = int(csh["shot_index"])
        ssh = slot_shots.get(idx)
        if not ssh:
            errors.append(f"缺少 Shot {idx} 槽位")
            continue
        framing = str(ssh.get("framing", "")).strip()
        camera = str(ssh.get("camera", "")).strip()
        beats = str(ssh.get("beats", "")).strip()
        if not (framing and camera and beats):
            errors.append(f"Shot {idx} 存在空字段 (framing/camera/beats)")
        raw_beats = beats
        cap_mode = str(csh.get("caption_mode", "silent"))
        # B 类硬门禁：silent 与 inner_vo 镜头的槽位正文严禁手写 lips（画内 inner_vo 已由脚本自动注入唯一闭唇句）
        if cap_mode in ("silent", "inner_vo") and re.search(r"\blips?\b", raw_beats, re.IGNORECASE):
            errors.append(
                f"Shot {idx} ({cap_mode}) 槽位正文违规提及 lips（易致双重闭唇词或静默听者误张嘴），请删去 lips 改用眼神/神态词"
            )
        # C 类硬门禁：禁止括号简写 & <2.0s 短镜动作过载
        if re.search(r'\(\s*"[^"]+"\s*\)', framing + " " + raw_beats):
            errors.append(f"Shot {idx} 存在括号简写（如 (\"300\")），请改写为自然英文视觉描述")
        if float(csh.get("gen_sec", 9.0)) <= 2.0:
            beats_no_ph = re.sub(r"\{\{L\d+\}\}", "", raw_beats).strip()
            sent_cnt = len([x for x in re.split(r"[.;]+", beats_no_ph) if x.strip()])
            bw = count_words(beats_no_ph)
            if bw > 48 or sent_cnt >= 4:
                errors.append(
                    f"Shot {idx} 仅 {csh.get('gen_sec')}s 却塞入 {bw} 词 / {sent_cnt} 动作句（<=2.0s 单镜限 <=2-3 句且 <=48 词，防物理鬼畜）"
                )
        # D 类硬门禁：景别-身体部位冲突 & 正面镜拍不到的背手动作
        sz = str(csh.get("shot_size", "")).upper()
        if sz in ("ECU", "CU", "MCU"):
            oob = re.findall(
                r"\b(waist|hips?|thighs?|knees?|ankles?|hanging\s+(?:left|right)\s+arm|waist\s+to\s+shoulders)\b",
                framing + " " + raw_beats, re.IGNORECASE,
            )
            if oob:
                errors.append(
                    f"Shot {idx} 景别 {sz} 装不下画外部位 ({', '.join(oob[:3])})，请退景别为 MS/MLS 或改写可见部位动作"
                )
        if str(csh.get("facing", "")).lower() != "back" and re.search(r"\bbehind\s+(?:his|her)\s+back\b", raw_beats, re.IGNORECASE):
            errors.append(f"Shot {idx} 正面/侧正面机位写了拍不到的 behind his/her back，请改为画面可见的正面微动作")
        # F 类硬门禁：fast 节奏镜头禁止出现催眠慢词
        if str(csh.get("pace", "normal")).lower() == "fast":
            fast_slow = re.findall(
                r"\b(slowly|softly|gently|gracefully|calmly|serene|serenely|motionless|smoothly|poised|delicately|leisurely|unhurried|measured\s+pace)\b",
                camera + " " + raw_beats, re.IGNORECASE,
            )
            if fast_slow:
                errors.append(f"Shot {idx} 为 fast 急迫节奏镜却出现慢动作词 ({', '.join(fast_slow[:3])})，请改为利落动词")

        if not framing.endswith("."):
            framing += "."
        if not camera.endswith("."):
            camera += "."
        if not beats.endswith("."):
            beats += "."
        # 注入本镜 H3 原生台词/心声（若为画内心声 post_dub=True，自动清除 {{Ln}} 纯干声出片，100% 闭嘴）
        for lid in csh.get("line_ids", []):
            lv = card_lines.get(lid)
            if not lv:
                continue
            ph = "{{" + lid + "}}"
            if lv.get("post_dub"):
                beats = re.sub(r"\s*" + re.escape(ph) + r"\s*", " ", beats).strip()
                beats = re.sub(r"\s{2,}", " ", beats)
                continue
            is_first = lv["speaker"] not in seen_speakers
            seen_speakers.add(lv["speaker"])
            clause = format_line_clause(lv, slot_tones.get(lid, ""), is_first)
            if ph in beats:
                beats = beats.replace(ph, clause)
            else:
                warnings.append(f"Shot {idx} 槽位未显式放置 {ph}，已自动前插")
                beats = f"{clause} {beats}"
        if idx == 1:
            line = f"[Shot 1] {framing} {camera} {beats}"
        else:
            fr_low = framing[0].lower() + framing[1:] if framing and not framing.startswith("<") else framing
            line = f"[Shot {idx}] At {csh['cut_ts']}, the camera cuts to {fr_low} {camera} {beats}"
        desc_lines.append(line)

        # 检查是否遗漏挂载的道具标签
        for ptag in csh.get("prop_subjects", []):
            if ptag not in line:
                warnings.append(f"Shot {idx} 挂载了道具 {ptag} 但正文未显式引用")

    soundscape = str(slot.get("soundscape", "Quiet natural scene ambience.")).strip()
    if not soundscape.endswith("."):
        soundscape += "."

    full_prompt = "\n".join([
        "subject_definitions:",
        *subj_lines,
        "",
        "summary:",
        summary_line,
        "",
        "retention_analysis:",
        *ret_lines,
        "",
        "detailed_description:",
        *desc_lines,
        "",
        "overall_soundscape:",
        soundscape,
        "",
        "non_diegetic_music:",
        "N/A",
        "",
    ])

    # 硬校验与字数检查
    for pat, msg in BANNED_PATTERNS:
        if re.search(pat, full_prompt, re.IGNORECASE):
            errors.append(msg)
    if re.search(r"\{\{L\d+\}\}", full_prompt):
        errors.append("正文残留未替换的 {{Ln}} 台词占位符")
    detail_joined = "\n".join(desc_lines)
    if has_aud:
        for a in card.get("ref_audios", []):
            if a["audio_tag"] not in detail_joined:
                errors.append(f"正文缺失 {a['audio_tag']} 音色绑定（whose timbre follows {a['audio_tag']}）")
        if re.search(r"\b(icy|stern|menacing|cold)\b[^.\n]{0,40}\bat a brisk pace\b", detail_joined, re.IGNORECASE):
            warnings.append("检测到冷冽/威压情绪词与 at a brisk pace 同句冲突，建议核对语速档位")
    else:
        if re.search(r"<Audio\s*\d+>|</?d>", full_prompt):
            errors.append("无人声段禁止出现 <Audio> 或 <d> 标签")
        sc_words = count_words(soundscape)
        if sc_words < 10:
            errors.append(
                f"无人声纯动作段 overall_soundscape 仅 {sc_words} 词 (<10 词)，"
                "必须写满具体物理干声拟音（脚步/衣料/碰撞/纸页+空气底噪）防 H3 自配 BGM"
            )

    total_words = count_words(full_prompt)
    detail_words = count_words(detail_joined)
    if total_words > 540:
        errors.append(f"全文超载：{total_words} 词 > 540 上限（请砍掉废话与外貌复读）")
    elif total_words < 160:
        warnings.append(f"全文偏短：{total_words} 词（建议 260–460 词）")

    # 检查是否过度刷屏 lips（画内心声每镜允许脚本注入 1 次 while lips remain closed，仅拦截 >=4 次异常叠写）
    lips_cnt = len(re.findall(r"\blips\b", detail_joined, re.IGNORECASE))
    if lips_cnt >= 4:
        warnings.append(f"正文高频提及 lips ({lips_cnt} 次)，请避免写词员在脚本自动闭唇句外重复叠写")

    # E 类硬门禁：室内场景自动拦截寒霜/白雾/冰雪幻觉词
    is_indoor = bool(card.get(
        "indoor",
        any(k in str(card.get("env_zone", "")).lower() for k in ("interior", "corridor", "room", "hall", "chamber", "study")),
    ))
    if is_indoor:
        frost_hits = re.findall(
            r"\b(chill\s+mist|frost|snowflakes?|snow\s+drifts?|icy\s+fog|mist\s+glides|cold\s+mist|ice-blue\s+(?:gaze|eyes|mist|light|glow))\b",
            detail_joined + "\n" + summary_line, re.IGNORECASE,
        )
        if frost_hits:
            errors.append(
                f"室内场景 ({card.get('env_zone')}) 严禁出现寒霜/白雾/冰蓝幻觉词 ({', '.join(frost_hits[:4])})，极易诱发地板积雪/白雾"
            )

    # F 类硬门禁：慢动作催眠副词堆积（收紧至 >=3 报错，并补齐 unhurried / measured pace）
    slow_hits = re.findall(
        r"\b(slowly|softly|gently|gracefully|calmly|serene|serenely|motionless|smoothly|poised|delicately|leisurely|unhurried|measured\s+pace)\b",
        detail_joined, re.IGNORECASE,
    )
    if len(slow_hits) >= 3:
        errors.append(
            f"慢动作催眠副词堆积 {len(slow_hits)} 次 ({', '.join(slow_hits[:6])})，"
            "必致 H3 演成慢吞吞无张力，请改用干脆利落的电影物理动词（crisply / briskly / cleanly / decisively）"
        )
    elif len(slow_hits) == 2:
        warnings.append(f"正文出现 {len(slow_hits)} 次舒缓副词 ({', '.join(slow_hits)})，注意检查动作张力是否偏松")

    meta = {
        "seg_id": card["seg_id"],
        "length_frames": card["length_frames"],
        "shot_count": card["shot_count"],
        "total_words": total_words,
        "detail_words": detail_words,
        "ref_image_count": len(card["assets"]["pictures"]),
        "prompt_sha256": hashlib.sha256(full_prompt.encode("utf-8")).hexdigest()[:16],
        "status": "FAIL" if errors else ("WARN" if warnings else "PASS"),
        "errors": errors,
        "warnings": warnings,
    }
    return full_prompt, meta, errors, warnings


def main() -> None:
    ap = argparse.ArgumentParser(description="v11.0 H3 纯视觉提示词拼装器")
    ap.add_argument("build_dir", type=Path, help="v11_build 目录（含 seg_cards/ 与 h3_slots/）")
    ap.add_argument("--segments", default="", help="可选：只拼装指定短包，如 G01,G02")
    args = ap.parse_args()

    bdir = args.build_dir.resolve()
    cards_dir = bdir / "seg_cards"
    slots_dir = bdir / "h3_slots"
    out_dir = bdir / "h3_assembled"
    out_dir.mkdir(parents=True, exist_ok=True)

    filt = {x.strip().upper() for x in args.segments.split(",") if x.strip()} if args.segments else None
    results = []
    fail_cnt = 0

    for card_path in sorted(cards_dir.glob("*.json")):
        card = json.loads(card_path.read_text(encoding="utf-8"))
        sid, fid = card["short_seg_id"].upper(), card["seg_id"].upper()
        if filt and sid not in filt and fid not in filt:
            continue
        slot_path = slots_dir / f"{fid}.json"
        if not slot_path.exists():
            results.append({"seg_id": fid, "status": "MISSING_SLOT", "errors": [f"缺少 {slot_path.name}"], "warnings": []})
            fail_cnt += 1
            continue
        slot = json.loads(slot_path.read_text(encoding="utf-8"))
        prompt, meta, errs, _ = assemble_one(card, slot)
        (out_dir / f"{fid}_prompt.txt").write_text(prompt, encoding="utf-8")
        (out_dir / f"{fid}_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        results.append(meta)
        if errs:
            fail_cnt += 1

    report = {
        "total": len(results),
        "pass": sum(1 for r in results if r["status"] == "PASS"),
        "warn": sum(1 for r in results if r["status"] == "WARN"),
        "fail": fail_cnt,
        "segments": results,
    }
    (out_dir / "h3_assemble_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[ASSEMBLE v11] total={report['total']} pass={report['pass']} warn={report['warn']} fail={report['fail']}")
    for r in results:
        if r["errors"] or r["warnings"]:
            print(f"  - {r['seg_id']} [{r['status']}]: err={r['errors']} warn={r['warnings']}")
    if fail_cnt:
        sys.exit(1)


if __name__ == "__main__":
    main()
