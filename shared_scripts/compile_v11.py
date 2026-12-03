#!/usr/bin/env python3
"""Stage 2/3 · v11.2 H3 原生音画 2–3 镜短包确定性编译器（0 音频预演 / 0 首帧抽图 / 零 BGM）。
核心规则（对齐 standards/H3_音画多镜执行规范_v4.md）：
  - 每段 1–3 镜（目标 2–3 镜），打包前即按三档情绪语速算净时长，严守 124–192f（5.17s–8.00s，17k+5 网格）；
  - 同段人物 <= 3 人，开口说话人（含画外）<= 3 人，总参考图 <= 9 张；
  - 自动挂载段内涉及的全部 cam_view（0/180/90）空镜、分景别角色图（特写优先半身/中全景优先全身）、道具 PROP_*.png 与固定参考音；
  - 输出：segments.json、seg_cards/EPXX_Gxx.json、02_导演分镜表.md。
"""
import argparse
import json
from pathlib import Path

FPS = 24
MIN_FRAMES = 124       # 5.17s (H3 最低训练网格)
MAX_PACK_FRAMES = 192  # 8.00s (2–3 镜黄金短包硬上限，防 4 镜 10s 崩坏)
MAX_SHOTS_PER_SEG = 3
MAX_CHARS_PER_SEG = 3
MAX_REF_IMAGES = 9

ENV_ZONE_ALIASES = {
    "wenxin_steps_180": ("wenxin_steps", "180"),
    "corridor_interior_180": ("corridor_interior", "180"),
    "corridor_interior_90": ("corridor_interior", "90"),
    "plaza_S": ("plaza_N", "180"),
    "plaza_side": ("plaza_N", "90"),
}

DEFAULT_ENV_LIGHT = {
    "wenxin_steps": "Crisp morning sunlight falls at a 45-degree angle from a clear sapphire sky across the pale jade stone stairway and drifting mountain mist, creating clean specular highlights.",
    "corridor_interior": "Warm golden afternoon sunlight slants through the carved side lattice windows of the dark wooden palace corridor, illuminating faces and silk folds with crisp rim highlights.",
    "plaza_N": "Bright golden morning sunlight falls across the pale jade stone courtyard under a clear sapphire sky with clean shadows.",
}

DEFAULT_ENV_NAME_EN = {
    "wenxin_steps": "jade stone stairway",
    "corridor_interior": "wooden palace corridor",
    "plaza_N": "jade mountain courtyard",
}


def align_h3_frames(n: int) -> int:
    n = max(MIN_FRAMES, int(n))
    while n % 17 != 5:
        n += 1
    return n


def fmt_ts(frame: int) -> str:
    sec = frame / FPS
    return f"{int(sec // 60):02d}:{sec % 60:06.3f}"


def normalize_env(env_zone: str, cam_view: str | None) -> tuple[str, str]:
    z = (env_zone or "").strip()
    if z in ENV_ZONE_ALIASES:
        base, v = ENV_ZONE_ALIASES[z]
        return base, str(cam_view or v)
    return z or "corridor_interior", str(cam_view or "0")


def resolve_env_asset(bible: dict, base_zone: str, view: str) -> tuple[str, str]:
    """返回 (env_asset_key, filename)。"""
    zones = bible.get("env_zones", {})
    assets = bible.get("assets", {})
    z_obj = zones.get(base_zone, {})
    views_map = z_obj.get("views", {})
    if view in views_map:
        fn = views_map[view]
        return f"{base_zone}_{view}", fn
    cand_zones = [f"{base_zone}_{view}"] if view != "0" else [base_zone]
    if base_zone == "plaza_N":
        cand_zones = [{"0": "plaza_N", "180": "plaza_S", "90": "plaza_side"}.get(view, "plaza_N")]
    for cz in cand_zones:
        ak = zones.get(cz, {}).get("asset_key")
        if ak and ak in assets:
            return ak, assets[ak]
    ak = z_obj.get("asset_key", "")
    return (ak or f"{base_zone}_{view}"), assets.get(ak, "")


def resolve_char_asset(
    bible: dict, char_key: str, assets_dir: Path, costume_state: str = "base", prefer_half: bool = False
) -> str:
    """含 CU/ECU 特写段优先半身脸部图，中全景段优先全身立姿图（缺失自动回退）。"""
    c = bible.get("characters", {}).get(char_key, {})
    suffix = "" if costume_state in ("", "base") else f"_{costume_state}"
    full_cands = (c.get("full_body_asset") if not suffix else None, f"char_{char_key}_full{suffix}.png")
    half_cands = (c.get("half_body_asset") if not suffix else None, f"char_{char_key}_half{suffix}.png", f"char_{char_key}_half.png")
    order = (*half_cands, *full_cands) if prefer_half else (*full_cands, *half_cands)
    for cand in order:
        if cand and (assets_dir / cand).exists():
            return cand
    return f"char_{char_key}_half{suffix}.png"


def extract_shot_props(shot: dict, bible: dict) -> list[str]:
    """优先读分镜显式 props[]；兼容旧分镜自动匹配 subject / 文本关键词（每镜最多取 2 件防过载）。"""
    props_cfg = bible.get("props", {})
    if isinstance(shot.get("props"), list):
        return [p for p in shot["props"] if p in props_cfg]
    found: list[str] = []
    subj = str(shot.get("subject", "")).strip()
    for pk, pv in props_cfg.items():
        if subj and (subj == pk or subj == pv.get("subject_key") or subj in pv.get("subject_aliases", [])):
            found.append(pk)
    blob = " ".join(str(shot.get(k, "")) for k in ("start_state", "action_beat", "physical_action"))
    for pk, pv in props_cfg.items():
        if pk in found:
            continue
        kws = [pv.get("keyword", ""), *pv.get("aliases", [])]
        if any(kw and kw in blob for kw in kws):
            found.append(pk)
    return found[:2]


def active_costume(shot_id: str, char_key: str, ledger: list | dict, shot_order: dict[str, int]) -> str:
    cur = "base"
    if not isinstance(ledger, list):
        return cur
    idx = shot_order.get(shot_id, 0)
    for st in ledger:
        if isinstance(st, dict) and st.get("subject") == char_key and st.get("costume_state"):
            f_i = shot_order.get(st.get("from_shot", ""), 0)
            t_i = shot_order.get(st.get("to_shot", ""), 10**9)
            if f_i <= idx <= t_i:
                cur = str(st["costume_state"])
    return cur


DEFAULT_WHO_EN = {
    "jiang_li": "the young female disciple",
    "shen_qinghan": "the tall young immortal master",
    "su_waner": "the gentle senior female disciple",
}

DEFAULT_PROP_DESC_EN = {
    "DUCK_PAPER": "the oil paper sheet with a plump roast duck sketch and bold red \"300\" stamp",
    "IRON_TOKEN": "the dark matte cold iron token with fine ash and a dry square vermilion stamp mark",
    "OLD_LEDGER": "the worn blue-cloth bound sect ledger",
    "EXIT_CONTRACT": "the folded sect-withdrawal contract paper",
    "SPIRIT_BOX": "the vermilion lacquer spirit-stone box",
    "WHITE_JADE": "the warm white jade waist pendant",
    "ABACUS": "the worn dark wooden abacus",
    "SILK_KERCHIEF": "the plain white silk handkerchief",
}


def load_bible(shots_path: Path, bible_ref: str) -> tuple[dict, Path]:
    for cand in (shots_path.parent / bible_ref, shots_path.parent.parent / bible_ref):
        if cand.exists():
            bible = json.loads(cand.read_text(encoding="utf-8"))
            assets_dir = cand.parent / "assets"
            if not assets_dir.exists():
                assets_dir = cand.parent.parent / "assets"
            return bible, assets_dir
    raise FileNotFoundError(f"series_bible not found: {bible_ref}")


PACE_CHARS_PER_SEC = {"fast": 5.2, "normal": 4.2, "slow": 3.2}
PACE_HINT_EN = {
    "fast": "at a brisk pace",
    "normal": "at a natural pace",
    "slow": "at a slow, deliberate pace",
}


def infer_pace(shot: dict) -> str:
    p = str(shot.get("pace", "")).strip().lower()
    if p in PACE_CHARS_PER_SEC:
        return p
    emo = str(shot.get("emotion", "")).lower()
    if any(k in emo for k in ("冷", "慢", "威压", "沉", "cold", "slow")):
        return "slow"
    if shot.get("caption_mode") == "inner_vo" or any(k in emo for k in ("急", "快", "吃瓜", "吐槽", "甜", "quick", "fast", "sly")):
        return "fast"
    return "normal"


def estimate_speech_frames(text: str, pace: str = "normal") -> int:
    """按情绪三档语速动态估时（fast 5.2 / normal 4.2 / slow 3.2 字/s）+ 0.50s 气口缓冲防截字。"""
    if not text:
        return 0
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff" or ch.isdigit())
    cps = PACE_CHARS_PER_SEC.get(pace, 4.2)
    return round((cjk / cps + 0.50) * FPS)


def pack_shots(shots: list[dict], bible: dict, ledger: list[dict]) -> list[list[dict]]:
    """确定性 1D 动态规划（DP）全局最优短包切块：
    打包前即按三档情绪语速算净帧长；在严守同场景、无跨 pack_break、无换装冲突、<=3 镜、<=192f、<=3 角色、<=3 说话人、<=9 参考图的前提下，
    全局最小化总填充浪费并重罚孤立单镜与 8–9 图超载，彻底杜绝贪心打包产生的 5.17s 孤立冷场单镜。
    """
    if not shots:
        return []
    shot_order = {s["shot"]: i for i, s in enumerate(shots)}
    enriched: list[dict] = []
    last_zone = ""
    for s in shots:
        base_z, view = normalize_env(s.get("env_zone", ""), s.get("cam_view"))
        if base_z == "macro_clean" and last_zone:
            base_z = last_zone
        elif base_z != "macro_clean":
            last_zone = base_z
        dur_f = max(24, round(float(s.get("edit_sec", 2.2)) * FPS))
        dlg = str(s.get("dialogue", "")).strip()
        sp = str(s.get("speaker", "")).strip() if dlg else ""
        eff_f = max(dur_f, estimate_speech_frames(dlg, infer_pace(s)))
        chars = [c for c in (s.get("characters") or []) if c in bible.get("characters", {})]
        if not chars and s.get("subject") in bible.get("characters", {}):
            chars = [s["subject"]]
        props = extract_shot_props(s, bible)
        costumes = {c: active_costume(s["shot"], c, ledger, shot_order) for c in chars}
        se = dict(s)
        se["_base_zone"] = base_z
        se["_cam_view"] = view
        se["_dur_frames"] = eff_f
        se["_chars"] = chars
        se["_props"] = props
        se["_costumes"] = costumes
        se["_speaker"] = sp
        enriched.append(se)

    # 若首镜就是 macro_clean，回填后一镜真实场景
    for idx in range(len(enriched) - 2, -1, -1):
        if enriched[idx]["_base_zone"] == "macro_clean" and enriched[idx + 1]["_base_zone"] != "macro_clean":
            enriched[idx]["_base_zone"] = enriched[idx + 1]["_base_zone"]

    n = len(enriched)
    INF = 10**9
    dp_cost = [INF] * (n + 1)
    dp_next = [n] * (n + 1)
    dp_cost[n] = 0

    for i in range(n - 1, -1, -1):
        base_z = enriched[i]["_base_zone"]
        for k in range(1, MAX_SHOTS_PER_SEG + 1):
            j = i + k
            if j > n:
                break
            sl = enriched[i:j]
            if k > 1:
                if any(x["_base_zone"] != base_z for x in sl[1:]):
                    break
            soft_breaks = sum(1 for x in sl[1:] if x.get("pack_break"))
            sum_f = sum(x["_dur_frames"] for x in sl)
            aligned_f = align_h3_frames(sum_f)
            if k > 1 and aligned_f > MAX_PACK_FRAMES:
                break
            chars_set: set[str] = set()
            sp_set: set[str] = set()
            views_set: set[str] = set()
            props_set: set[str] = set()
            costume_seen: dict[str, str] = {}
            costume_conflict = False
            for x in sl:
                chars_set.update(x["_chars"])
                if x["_speaker"]:
                    sp_set.add(x["_speaker"])
                views_set.add(x["_cam_view"])
                props_set.update(x["_props"])
                for c, st in x["_costumes"].items():
                    if c in costume_seen and costume_seen[c] != st:
                        costume_conflict = True
                        break
                    costume_seen[c] = st
                if costume_conflict:
                    break
            est_refs = len(views_set) + len(chars_set) + len(props_set)
            if k > 1 and (
                costume_conflict
                or len(chars_set) > MAX_CHARS_PER_SEG
                or len(sp_set) > 3
                or est_refs > MAX_REF_IMAGES
            ):
                continue

            # 全局代价：最小化 padding 帧浪费 + 软尊重 pack_break (+35) + 重罚孤立单镜 (+1200) + 软避让 8-9 图超载
            pad = max(0, aligned_f - sum_f)
            c_val = pad + soft_breaks * 35
            if k == 1:
                c_val += 1200 if sum_f < 96 else 500
            if est_refs == 8:
                c_val += 40
            elif est_refs >= 9:
                c_val += 110
            if dp_cost[j] + c_val < dp_cost[i]:
                dp_cost[i] = dp_cost[j] + c_val
                dp_next[i] = j

    packs: list[list[dict]] = []
    cur_i = 0
    while cur_i < n:
        nxt_i = dp_next[cur_i] if dp_next[cur_i] > cur_i else cur_i + 1
        packs.append(enriched[cur_i:nxt_i])
        cur_i = nxt_i
    return packs


DEFAULT_VOICE_DESC = {
    "jiang_li": "a girl of about eighteen with a bright, sweet, lively voice",
    "shen_qinghan": "a man in his late twenties with a deep, cool, low-pitched voice",
    "su_waner": "a young woman in her early twenties with a soft, delicate, sweet voice",
}


def build_seg_card(
    idx: int, episode: str, pack: list[dict], bible: dict, assets_dir: Path,
    prev_beat_context: dict | str | None = None,
    next_beat_preview: dict | str | None = None,
    scene_axes: dict | None = None,
) -> dict:
    seg_id = f"G{idx:02d}"
    full_id = f"{episode}_{seg_id}"
    base_zone = pack[0]["_base_zone"]
    z_cfg = bible.get("env_zones", {}).get(base_zone, {})
    style_lock = bible.get("style_lock", "3D CG Chinese xianxia donghua animation")
    env_name_en = z_cfg.get("name_en") or DEFAULT_ENV_NAME_EN.get(base_zone, base_zone.replace("_", " "))
    lighting = z_cfg.get("lighting_baseline") or DEFAULT_ENV_LIGHT.get(base_zone, "Natural balanced cinematic lighting.")

    shot_durs = [s["_dur_frames"] for s in pack]
    raw_frames = sum(shot_durs)
    length_frames = align_h3_frames(raw_frames)
    scale = length_frames / raw_frames if raw_frames > 0 else 1.0

    # 按出现顺序收集 env views、characters、props
    views_ordered: list[str] = []
    chars_ordered: list[str] = []
    props_ordered: list[str] = []
    char_costumes: dict[str, str] = {}
    for s in pack:
        if s["_cam_view"] not in views_ordered:
            views_ordered.append(s["_cam_view"])
        for c in s["_chars"]:
            if c not in chars_ordered:
                chars_ordered.append(c)
                char_costumes[c] = s["_costumes"].get(c, "base")
        for p in s["_props"]:
            if p not in props_ordered:
                props_ordered.append(p)

    # 构造 <Picture 1..K> 与 <Subject 1..M>：空镜优先，再角色，再道具
    pictures: list[dict] = []
    subjects: list[dict] = []
    view_to_subj: dict[str, str] = {}
    char_to_subj: dict[str, str] = {}
    prop_to_subj: dict[str, str] = {}

    # 先给空镜分配 Picture 1..E（不占 Subject 1，让角色占 Subject 1..C 符合阅读直觉）
    env_pic_map: dict[str, tuple[str, str, str]] = {}
    for v in views_ordered:
        ak, fn = resolve_env_asset(bible, base_zone, v)
        ptag = f"<Picture {len(pictures) + 1}>"
        pictures.append({"tag": ptag, "role": "env_plate", "cam_view": v, "asset_key": ak, "file": fn})
        env_pic_map[v] = (ptag, ak, fn)

    has_closeup = any(s.get("shot_size") in ("CU", "ECU") for s in pack)
    for c in chars_ordered:
        st = char_costumes.get(c, "base")
        fn = resolve_char_asset(bible, c, assets_dir, st, prefer_half=has_closeup)
        ptag = f"<Picture {len(pictures) + 1}>"
        stag = f"<Subject {len(subjects) + 1}>"
        c_cfg = bible.get("characters", {}).get(c, {})
        traits_obj = c_cfg.get("traits", {})
        traits_str = traits_obj.get(st) or traits_obj.get("base") or c_cfg.get("brief_desc", "")
        pictures.append({"tag": ptag, "role": "character", "char_key": c, "costume_state": st, "file": fn})
        subjects.append({
            "tag": stag, "kind": "character", "char_key": c,
            "name_cn": c_cfg.get("name_cn", c),
            "who_en": c_cfg.get("who_en") or DEFAULT_WHO_EN.get(c, f"the character {c}"),
            "picture_tag": ptag, "costume_state": st, "traits": traits_str,
            "pronoun": c_cfg.get("pronoun", "she"),
            "appears_in_shots": [f"[Shot {i+1}]" for i, s in enumerate(pack) if c in s["_chars"]],
        })
        char_to_subj[c] = stag

    for v in views_ordered:
        ptag, ak, fn = env_pic_map[v]
        stag = f"<Subject {len(subjects) + 1}>"
        view_label = {"0": env_name_en, "180": f"reverse {env_name_en}", "90": f"side-angle {env_name_en}"}.get(v, env_name_en)
        lm = (z_cfg.get("visible_landmarks") or {}).get(v) or z_cfg.get("visible_landmarks_en") or ""
        env_entry = {
            "tag": stag, "kind": "environment", "env_zone": base_zone,
            "cam_view": v, "asset_key": ak, "name_en": view_label, "picture_tag": ptag,
            "appears_in_shots": [f"[Shot {i+1}]" for i, s in enumerate(pack) if s["_cam_view"] == v],
        }
        if lm:
            env_entry["visible_landmarks"] = lm
        subjects.append(env_entry)
        view_to_subj[v] = stag

    for pk in props_ordered:
        if len(pictures) >= MAX_REF_IMAGES:
            break
        p_cfg = bible.get("props", {}).get(pk, {})
        fn = p_cfg.get("asset_file") or bible.get("assets", {}).get(pk, "")
        if not fn:
            continue
        ptag = f"<Picture {len(pictures) + 1}>"
        stag = f"<Subject {len(subjects) + 1}>"
        pictures.append({"tag": ptag, "role": "prop", "prop_key": pk, "file": fn})
        subjects.append({
            "tag": stag, "kind": "prop", "prop_key": pk,
            "name_cn": p_cfg.get("keyword", pk),
            "desc_en": p_cfg.get("desc_en") or DEFAULT_PROP_DESC_EN.get(pk) or p_cfg.get("subject_key", pk).replace("prop_", "the ").replace("_", " "),
            "picture_tag": ptag,
            "appears_in_shots": [f"[Shot {i+1}]" for i, s in enumerate(pack) if pk in s["_props"]],
        })
        prop_to_subj[pk] = stag

    # 收集本段说话人参考音（每角色 1 条固定音色 voice_<char>.wav，0 预配音）与台词表
    # 方案 A（实拍硬规律）：画内心声（mode=="inner_vo" 且说话人在画面内 in_frame=True）自动标记 post_dub=True，
    # 不向 H3 投喂 <Audio>/<d>（100% 绝对闭嘴 + 纯干声出片），统一导出 inner_vo_dub_manifest.json 交后期叠内心混响配音。
    ref_audios: list[dict] = []
    speaker_to_aud: dict[str, dict] = {}
    lines_map: dict[str, dict] = {}
    line_seq = 0
    for i, s in enumerate(pack):
        dlg = str(s.get("dialogue", "")).strip()
        sp = str(s.get("speaker", "")).strip()
        if not dlg or not sp:
            continue
        cap_mode = s.get("caption_mode") or (
            "speak" if s.get("audio_mode") == "h3_speak"
            else ("inner_vo" if s.get("audio_mode") == "inner_vo" else "speak")
        )
        in_frame = sp in s["_chars"]
        post_dub = (cap_mode == "inner_vo")
        c_cfg = bible.get("characters", {}).get(sp, {})
        vdesc = c_cfg.get("voice_desc") or DEFAULT_VOICE_DESC.get(sp, "a young person with a clear voice")
        pron = c_cfg.get("pronoun", "she")
        if post_dub:
            atag, stag = "", ""
        else:
            if sp not in speaker_to_aud:
                afn = c_cfg.get("ref_audio") or f"voice_{sp}.wav"
                atag = f"<Audio {len(ref_audios) + 1}>"
                stag = f"S{len(ref_audios) + 1}"
                entry = {
                    "audio_tag": atag, "speaker_tag": stag, "char_key": sp,
                    "subject_tag": char_to_subj.get(sp, ""),
                    "file": afn, "voice_desc": vdesc, "pronoun": pron,
                }
                ref_audios.append(entry)
                speaker_to_aud[sp] = entry
            ae = speaker_to_aud[sp]
            atag, stag = ae["audio_tag"], ae["speaker_tag"]
        line_seq += 1
        lid = f"L{line_seq}"
        p_val = infer_pace(s)
        lines_map[lid] = {
            "line_id": lid, "shot": s["shot"], "shot_index": i + 1,
            "speaker": sp, "subject_tag": char_to_subj.get(sp, ""),
            "speaker_tag": stag, "audio_tag": atag,
            "mode": cap_mode, "post_dub": post_dub, "text": dlg, "in_frame": in_frame,
            "emotion": str(s.get("emotion", "")).strip(),
            "pace": p_val, "pace_hint_en": PACE_HINT_EN[p_val],
            "voice_desc": vdesc, "pronoun": pron,
        }

    # 计算每镜切点（精准铺满 17k+5 网格，无尾段空窗）
    cuts: list[dict] = []
    cur_f = 0
    for i, s in enumerate(pack):
        if i < len(pack) - 1:
            gen_f = max(24, round(shot_durs[i] * scale))
        else:
            gen_f = max(24, length_frames - cur_f)
        cap_mode = s.get("caption_mode") or (
            "speak" if s.get("audio_mode") == "h3_speak"
            else ("inner_vo" if s.get("audio_mode") == "inner_vo" else "silent")
        )
        shot_lids = [lid for lid, lv in lines_map.items() if lv["shot_index"] == i + 1]
        cuts.append({
            "shot": s["shot"], "shot_index": i + 1, "act": s.get("act", ""),
            "cut_frame": cur_f, "cut_ts": fmt_ts(cur_f),
            "gen_frames": gen_f, "gen_sec": round(gen_f / FPS, 3),
            "edit_sec": float(s.get("edit_sec", 2.2)),
            "cam_view": s["_cam_view"], "env_subject": view_to_subj[s["_cam_view"]],
            "shot_size": s.get("shot_size", "MS"),
            "camera_height_angle": s.get("camera_height_angle", "eye_level"),
            "composition_type": s.get("composition_type", "single"),
            "facing": s.get("facing", "front"),
            "camera_move": s.get("camera_move", "static"),
            "pace": s.get("pace", "normal"),
            "characters": s["_chars"],
            "char_subjects": [char_to_subj[c] for c in s["_chars"] if c in char_to_subj],
            "props": s["_props"],
            "prop_subjects": [prop_to_subj[p] for p in s["_props"] if p in prop_to_subj],
            "caption_mode": cap_mode,
            "speaker": s.get("speaker", ""),
            "dialogue": s.get("dialogue", ""),
            "line_ids": shot_lids,
            "intent": s.get("intent", ""),
            "start_state": s.get("start_state", ""),
            "action_beat": s.get("action_beat", ""),
            "end_state": s.get("end_state", ""),
            "physical_action": s.get("physical_action", ""),
        })
        cur_f += gen_f

    is_indoor = bool(z_cfg.get(
        "indoor",
        any(k in base_zone.lower() for k in ("interior", "corridor", "room", "hall", "chamber", "study")),
    ))
    return {
        "schema": "v11_h3_native_av_pack",
        "seg_id": full_id, "short_seg_id": seg_id, "episode": episode,
        "prev_beat_context": prev_beat_context if prev_beat_context is not None else {},
        "next_beat_preview": next_beat_preview if next_beat_preview is not None else {},
        "scene_axes": scene_axes or {},
        "env_zone": base_zone, "indoor": is_indoor, "style_lock": style_lock, "lighting_baseline": lighting,
        "length_frames": length_frames, "raw_frames": raw_frames, "gen_sec": round(length_frames / FPS, 3),
        "shot_count": len(cuts), "has_ref_audio": len(ref_audios) > 0, "first_frame_mode": "env_plate",
        "assets": {"pictures": pictures},
        "ref_audios": ref_audios,
        "lines": lines_map,
        "subjects": subjects,
        "shots": cuts,
    }


def write_director_sheet(
    out_path: Path, episode: str, cards: list[dict], scene_axes: dict | None = None
) -> None:
    tot_shots = sum(c["shot_count"] for c in cards)
    orphans = sum(1 for c in cards if c["shot_count"] == 1)
    max_refs = max((len(c["assets"]["pictures"]) for c in cards), default=0)
    mv_counts: dict[str, int] = {}
    for c in cards:
        for sh in c["shots"]:
            mv = sh.get("camera_move", "static")
            mv_counts[mv] = mv_counts.get(mv, 0) + 1
    top_mv = sorted(mv_counts.items(), key=lambda kv: -kv[1])[:3]
    mv_str = " / ".join(f"{k}:{v}({v/max(1,tot_shots):.0%})" for k, v in top_mv)
    lines = [
        f"# {episode} 音画多镜短包分镜表（v11.2 · 原生音画同出）", "",
        f"- 短包总数：**{len(cards)}**（孤立单镜：**{orphans}**）｜总时长：**{sum(c['gen_sec'] for c in cards):.1f}s**｜镜数：**{tot_shots}**｜最大参考图：**{max_refs} 张**",
        f"- 运镜分布 Top3：{mv_str}",
    ]
    if scene_axes:
        ax_txt = json.dumps(scene_axes, ensure_ascii=False)
        if len(ax_txt) > 500:
            ax_txt = ax_txt[:500] + "..."
        lines.append(f"- 空间轴线罗盘（`scene_axes`）：`{ax_txt}`")
    lines += [
        "",
        "| 短包 | 帧/秒(图/音) | 镜号(单镜秒) | 切点 | 机位/朝向/构图 | 景别/视角/运镜 | 角色 | 道具 | H3 原生人声/心声轨 | 动作戏眼与物理节拍 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in cards:
        r_n = len(c["assets"]["pictures"])
        a_n = len(c.get("ref_audios", []))
        for sh in c["shots"]:
            dlg = f"[{sh['caption_mode']}] {sh['dialogue']}" if sh.get("dialogue") else "-"
            beat_src = (sh.get("action_beat") or sh.get("physical_action") or "").replace("\n", " ").replace("|", "/")
            if len(beat_src) > 85:
                beat_src = beat_src[:85] + "…"
            intent_str = (sh.get("intent") or "").replace("|", "/")
            action_col = f"**{intent_str}**｜{beat_src}" if beat_src else intent_str
            lines.append(
                f"| {c['short_seg_id']} | {c['length_frames']}f/{c['gen_sec']}s ({r_n}图/{a_n}音) | "
                f"{sh['shot']} ({sh.get('gen_sec', 0)}s) | {sh['cut_ts']} | "
                f"{sh['cam_view']}°/{sh.get('facing','')}/{sh.get('composition_type','')} | "
                f"{sh['shot_size']}/{sh.get('camera_height_angle','eye_level')}/{sh['camera_move']} | "
                f"{','.join(sh['characters'])} | {','.join(sh['props']) or '-'} | {dlg} | {action_col} |"
            )
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="v11.2 原生音画 2–3 镜短包编译器（DP 全局最优切块）")
    ap.add_argument("shots_json", type=Path, help="epXX_shots.json 路径")
    ap.add_argument("--out-dir", type=Path, default=None, help="输出目录（默认同级 v11_build）")
    ap.add_argument("--bible-patch", type=Path, default=None, help="可选 bible patch JSON（补充 traits 等）")
    args = ap.parse_args()

    shots_path = args.shots_json.resolve()
    raw = json.loads(shots_path.read_text(encoding="utf-8"))
    meta_blk = raw.get("meta") if isinstance(raw.get("meta"), dict) else {}
    episode = str(raw.get("episode") or meta_blk.get("episode") or "EP01").upper()
    bible_ref = raw.get("series_bible") or meta_blk.get("series_bible") or "series_bible.json"
    bible, assets_dir = load_bible(shots_path, bible_ref)
    if args.bible_patch and args.bible_patch.exists():
        patch = json.loads(args.bible_patch.read_text(encoding="utf-8"))
        for ck, cv in patch.get("characters", {}).items():
            bible.setdefault("characters", {}).setdefault(ck, {}).update(cv)
        for ek, ev in patch.get("env_zones", {}).items():
            bible.setdefault("env_zones", {}).setdefault(ek, {}).update(ev)

    out_dir = (args.out_dir or (shots_path.parent / "v11_build")).resolve()
    cards_dir = out_dir / "seg_cards"
    cards_dir.mkdir(parents=True, exist_ok=True)

    ledger = raw.get("state_ledger") if "state_ledger" in raw else meta_blk.get("state_ledger", [])
    scene_axes = raw.get("scene_axes") if isinstance(raw.get("scene_axes"), dict) else meta_blk.get("scene_axes", {})
    packs = pack_shots(raw.get("shots", []), bible, ledger)
    cards = [build_seg_card(i, episode, p, bible, assets_dir, scene_axes=scene_axes) for i, p in enumerate(packs, 1)]
    for idx, c in enumerate(cards):
        if idx == 0:
            c["prev_beat_context"] = {"seg_id": "", "shot": "", "summary": "本集开场首段（无前序镜头）。"}
        else:
            prev_c = cards[idx - 1]
            last_sh = prev_c["shots"][-1]
            dlg_tail = f" 台词/心声:[{last_sh['caption_mode']}] {last_sh['dialogue']}" if last_sh.get("dialogue") else ""
            spatial_tail = f" 空间:{last_sh['cam_view']}°/{last_sh.get('facing', '')}/{last_sh.get('composition_type', '')}"
            c["prev_beat_context"] = {
                "seg_id": prev_c["short_seg_id"],
                "shot": last_sh["shot"],
                "intent": last_sh.get("intent", ""),
                "end_state": last_sh.get("end_state", ""),
                "physical_action": last_sh.get("physical_action", ""),
                "characters": last_sh.get("characters", []),
                "props": last_sh.get("props", []),
                "facing": last_sh.get("facing", ""),
                "cam_view": last_sh.get("cam_view", ""),
                "composition_type": last_sh.get("composition_type", ""),
                "caption_mode": last_sh.get("caption_mode", ""),
                "dialogue": last_sh.get("dialogue", ""),
                "summary": f"紧承上段 {prev_c['short_seg_id']} 末镜 {last_sh['shot']}（{last_sh.get('intent', '')}）{spatial_tail}{dlg_tail}".strip(),
            }
        if idx == len(cards) - 1:
            c["next_beat_preview"] = {"seg_id": "", "shot": "", "summary": "本集终段（无后续镜头）。"}
        else:
            next_c = cards[idx + 1]
            next_sh = next_c["shots"][0]
            spatial_nxt = f" 空间:{next_sh['cam_view']}°/{next_sh.get('facing', '')}/{next_sh.get('composition_type', '')}"
            c["next_beat_preview"] = {
                "seg_id": next_c["short_seg_id"],
                "shot": next_sh["shot"],
                "intent": next_sh.get("intent", ""),
                "start_state": next_sh.get("start_state", ""),
                "physical_action": next_sh.get("physical_action", ""),
                "characters": next_sh.get("characters", []),
                "props": next_sh.get("props", []),
                "facing": next_sh.get("facing", ""),
                "cam_view": next_sh.get("cam_view", ""),
                "composition_type": next_sh.get("composition_type", ""),
                "summary": f"衔接下段 {next_c['short_seg_id']} 首镜 {next_sh['shot']}（{next_sh.get('intent', '')}）{spatial_nxt}".strip(),
            }
    for c in cards:
        (cards_dir / f"{c['seg_id']}.json").write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summary = {
        "schema": "v11_native_av_segments",
        "episode": episode,
        "assets_dir": str(assets_dir),
        "total_segments": len(cards),
        "total_shots": sum(c["shot_count"] for c in cards),
        "total_sec": round(sum(c["gen_sec"] for c in cards), 2),
        "segments": [
            {
                "seg_id": c["short_seg_id"], "full_seg_id": c["seg_id"],
                "length_frames": c["length_frames"], "gen_sec": c["gen_sec"],
                "shot_count": c["shot_count"], "shots": [s["shot"] for s in c["shots"]],
                "ref_image_count": len(c["assets"]["pictures"]),
                "ref_audio_count": len(c.get("ref_audios", [])),
            }
            for c in cards
        ],
    }
    (out_dir / "segments.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # 导出画内心声后期配音单（供剪映/TTS 叠内心混响心声轨，H3 画面侧 100% 闭嘴纯干声出片）
    dub_cues = []
    for c in cards:
        sh_by_idx = {sh["shot_index"]: sh for sh in c["shots"]}
        for lid, lv in (c.get("lines") or {}).items():
            if lv.get("post_dub"):
                sh = sh_by_idx.get(lv["shot_index"], {})
                dub_cues.append({
                    "seg_id": c["seg_id"], "short_seg_id": c["short_seg_id"],
                    "shot": lv["shot"], "shot_index": lv["shot_index"],
                    "cut_ts": sh.get("cut_ts", "00:00.000"), "gen_sec": sh.get("gen_sec", 0),
                    "speaker": lv["speaker"], "text": lv["text"],
                    "emotion": lv.get("emotion", ""), "pace": lv.get("pace", "normal"),
                })
    (out_dir / "inner_vo_dub_manifest.json").write_text(
        json.dumps({"episode": episode, "count": len(dub_cues), "cues": dub_cues}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    write_director_sheet(out_dir / "02_导演分镜表.md", episode, cards, scene_axes=scene_axes)
    print(f"[OK] v11 编译完成：{len(cards)} 短包 / {summary['total_shots']} 镜 / {summary['total_sec']}s（画内心声后期配音 {len(dub_cues)} 条）-> {out_dir}")


if __name__ == "__main__":
    main()
