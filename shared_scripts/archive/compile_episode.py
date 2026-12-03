#!/usr/bin/env python3
"""跨集通用 SSOT 非破坏性编译器（v10 · 导演/制片拆层 + 双向台词校验版）：
将 series_bible.json + epXX_shots.json + epXX_state.json 非破坏性合并编译为 storyboard.json 与完整可读导演表：
  1. 严禁清空已测 tts_dur / scratch_audio / ref_audios / prompt；
  2. 制片层自动推导：当 Hat 2 未填 length_frames / kf_canary_shots / canary 时，自动按 edit_sec/tts_dur 对齐合法 n%17==5（且 h3_speak >= 107f）并自动分层抽样金丝雀；
  3. 双向全量 + 顺序剧本逐字对齐校验（防删戏漏台词、乱序、lcut_cover/sfx 错塞台词）；
  4. state_ledger 边界强校验 + 按 subject 精准挂载（兼容无 subject 的历史项目）。
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kf_qc
import render_director_sheet

import hashlib

DYNAMIC_DEFAULTS = {"tts_dur": 0.0, "scratch_audio": "", "ref_audios": [], "kf_prompt": "", "prompt": ""}
FRAME_GRID = (73, 90, 107, 124, 141, 158)
# 兼容 **角色**：xxx 与非加粗 角色：xxx / 角色（心声）：xxx
SCRIPT_DLG_RE = re.compile(
    r"^(?:\*\*)?([\u4e00-\u9fff]{1,6})(?:\*\*)?(?:\s*[（(][^）)]{1,24}[）)])?(?:\*\*)?\s*[：:]\s*(.+)$"
)
NON_DLG_HEADS = {
    "场次", "场景", "地点", "时间", "人物", "道具", "备注", "集数", "标题",
    "梗概", "钩子", "节拍", "音乐", "音效", "转场", "镜头", "核心", "主线",
    "伏笔", "提示", "字数", "台词", "动作", "画面", "风格",
}


def strip_cn(text: str) -> str:
    return "".join(re.findall(r"[\u4e00-\u9fff]", str(text)))


def resolve_bible(ep_dir: Path, ep_cfg: dict, override: Path | None) -> tuple[Path, dict]:
    if override:
        p = override.resolve()
    else:
        rel = ep_cfg.get("series_bible", "series_bible.json")
        p = (ep_dir / rel).resolve()
        if not p.exists() and (ep_dir.parent / rel).exists():
            p = (ep_dir.parent / rel).resolve()
    if not p.exists():
        sys.exit(f"[FAIL] 缺失剧集圣经 series_bible.json：{p}")
    return p, json.loads(p.read_text(encoding="utf-8"))


def derive_length_frames(scenes: list[dict], i: int, fps: float) -> int:
    s = scenes[i]
    am = s.get("audio_mode", "sfx")
    edit_sec = float(s.get("edit_sec", 0) or 2.0)
    tts_d = float(s.get("tts_dur", 0) or 0)
    cn_chars = len(strip_cn(s.get("dialogue", "")))
    if am == "h3_speak":
        cover_sec = edit_sec
        j = i + 1
        while j < len(scenes) and scenes[j].get("audio_mode") == "lcut_cover":
            cover_sec += float(scenes[j].get("edit_sec", 0) or 0)
            j += 1
        est_sec = (cn_chars / 3.6 + 0.85) if cn_chars > 0 else cover_sec
        need_sec = max(cover_sec, (tts_d + 0.75) if tts_d > 0 else est_sec)
        floor_f = 107
    elif am == "inner_vo":
        # v10.4：思考内心独白直接进 H3 Ref2VA 生成，按字数预留充裕发声与收尾帧长（>=107f）
        est_sec = (cn_chars / 3.8 + 0.85) if cn_chars > 0 else edit_sec
        need_sec = max(edit_sec, (tts_d + 0.75) if tts_d > 0 else est_sec)
        floor_f = 107
    elif s.get("type") == "action_burst":
        need_sec = edit_sec
        # 短促非开口动作镜（<=2.0s）紧贴 73f (3.04s) 防时间稀释成慢动作
        floor_f = 73 if edit_sec <= 2.0 else 90
    else:
        need_sec = max(edit_sec, (tts_d + 0.15) if tts_d > 0 else edit_sec)
        floor_f = 73
    need_f = max(floor_f, int(need_sec * fps + 0.999))
    for g in FRAME_GRID:
        if g >= need_f:
            return g
    return FRAME_GRID[-1]


def auto_pack_dual_cuts(scenes: list[dict], fps: float = 24.0) -> tuple[list[dict], dict[str, str]]:
    """自动将相邻 h3_speak + lcut_cover（总实剪 <= 5.2s）打包为 1 条 124f–141f Ref2VA 双镜任务。
    切点自动对齐 17*m 独立锚点帧（51 / 68 / 85）。返回 (packed_scenes, absorbed_map)。
    """
    packed: list[dict] = []
    absorbed: dict[str, str] = {}
    anchor_frames = (51, 68, 85)
    i = 0
    while i < len(scenes):
        s1 = scenes[i]
        if i + 1 < len(scenes):
            s2 = scenes[i + 1]
            e1 = float(s1.get("edit_sec", 0) or 0)
            e2 = float(s2.get("edit_sec", 0) or 0)
            total_edit = e1 + e2
            can_pack = (
                s1.get("audio_mode") == "h3_speak"
                and s2.get("audio_mode") == "lcut_cover"
                and not s1.get("cuts")
                and not s2.get("cuts")
                and s1.get("video_engine") != "seedance25_m2v"
                and s2.get("video_engine") != "seedance25_m2v"
                and s1.get("type") != "action_burst"
                and s2.get("type") != "action_burst"
                and e1 >= 1.2
                and e2 >= 0.8
                and total_edit <= 5.2
            )
            if can_pack:
                tts_d = float(s1.get("tts_dur", 0) or 0)
                need_sec = max(total_edit, (tts_d + 0.75) if tts_d > 0 else total_edit)
                target_cut_f = e1 * fps
                cut_frame = min(anchor_frames, key=lambda af: abs(af - target_cut_f))
                total_frames = 124 if (need_sec * fps <= 124 and (124 - cut_frame) >= 34) else 141
                if total_frames - cut_frame < 34:
                    cut_frame = 68 if (total_frames - 68) >= 34 else 51
                merged = dict(s1)
                merged["video_engine"] = "ref2va"
                merged["length_frames"] = total_frames
                merged["edit_sec"] = round(total_edit, 2)
                img1 = (s1.get("ref_images") or [f"keyframes/{s1['shot']}.png"])[0]
                img2 = (s2.get("ref_images") or [f"keyframes/{s2['shot']}.png"])[0]
                merged["ref_images"] = [img1, img2]
                merged["cuts"] = [{
                    "at_frame": cut_frame,
                    "at_sec": round(cut_frame / fps, 3),
                    "shot": s2["shot"],
                    "shot1_edit_sec": round(e1, 2),
                    "shot2_edit_sec": round(e2, 2),
                    "shot2_meta": {
                        "subject": s2.get("subject", ""),
                        "shot_size": s2.get("shot_size", ""),
                        "start_state": s2.get("start_state", ""),
                        "action_beat": s2.get("action_beat", ""),
                        "camera_move": s2.get("camera_move", "static"),
                    },
                }]
                merged["packed_shots"] = [s1["shot"], s2["shot"]]
                packed.append(merged)
                absorbed[s2["shot"]] = s1["shot"]
                i += 2
                continue
        packed.append(s1)
        i += 1
    return packed, absorbed


def verify_script_sync(script_path: Path, scenes: list[dict]) -> None:
    if not script_path.exists():
        sys.exit(f"[FAIL] 缺失文学剧本文件 {script_path}，拒绝无剧本编译！")
    raw_lines = script_path.read_text(encoding="utf-8").splitlines()
    script_cn = strip_cn("\n".join(raw_lines))

    errs = []
    # 1. 禁止 lcut_cover / sfx 误填台词
    for s in scenes:
        if s.get("audio_mode") in ("lcut_cover", "sfx") and strip_cn(s.get("dialogue", "")):
            errs.append(f"[{s['shot']}] audio_mode=`{s['audio_mode']}` 不可填写台词 `{s['dialogue']}`")

    # 2. 正向逐字 + 单调顺序校验
    cursor = 0
    sb_blocks: list[str] = []
    vo_buf, vo_ids = [], []

    def flush_vo() -> None:
        nonlocal cursor
        if not vo_buf:
            return
        blk = strip_cn("".join(vo_buf))
        if blk:
            sb_blocks.append(blk)
            pos = script_cn.find(blk, cursor)
            if pos < 0:
                if blk in script_cn:
                    errs.append(f"VO({'+'.join(vo_ids)}) 顺序倒置或重复出现：{''.join(vo_buf)[:30]}")
                else:
                    errs.append(f"VO({'+'.join(vo_ids)}) 未逐字出自剧本：{''.join(vo_buf)[:30]}")
            else:
                cursor = pos + len(blk)
        vo_buf.clear()
        vo_ids.clear()

    for s in scenes:
        am = s.get("audio_mode")
        if am == "inner_vo":
            vo_buf.append(s.get("dialogue", ""))
            vo_ids.append(s["shot"])
        else:
            flush_vo()
            if am == "h3_speak" and strip_cn(s.get("dialogue", "")):
                blk = strip_cn(s["dialogue"])
                sb_blocks.append(blk)
                pos = script_cn.find(blk, cursor)
                if pos < 0:
                    if blk in script_cn:
                        errs.append(f"[{s['shot']}] 台词顺序倒置或重复：{s['dialogue'][:30]}")
                    else:
                        errs.append(f"[{s['shot']}] 台词未逐字出自剧本：{s['dialogue'][:30]}")
                else:
                    cursor = pos + len(blk)
    flush_vo()

    # 3. 反向全量覆盖校验（防分镜漏删剧本台词/心声；兼容加粗与非加粗角色名）
    sb_all_cn = "".join(sb_blocks)
    for ln_no, line in enumerate(raw_lines, start=1):
        st_ln = line.strip()
        if not st_ln or st_ln.startswith(("#", ">", "-", "* ")) and not st_ln.startswith("**"):
            continue
        m = SCRIPT_DLG_RE.match(st_ln)
        if not m:
            continue
        who = m.group(1).strip()
        if who in NON_DLG_HEADS:
            continue
        raw_body = m.group(2).strip()
        # 非加粗行要求含引号或括号（心声/动作提示），避免误抓纯散文说明
        if not st_ln.startswith("**") and not any(q in raw_body for q in ("“", "\"", "「")) and "（" not in st_ln and "(" not in st_ln:
            continue
        cn_line = strip_cn(raw_body)
        if len(cn_line) >= 4 and cn_line not in sb_all_cn:
            errs.append(f"[漏戏] 剧本第 {ln_no} 行台词/心声未收入分镜：{raw_body[:32]}")

    if errs:
        print(f"[FAIL] 分镜与 {script_path.name} 双向逐字对齐失败（{len(errs)} 项）：", file=sys.stderr)
        for e in errs:
            print("  -", e, file=sys.stderr)
        sys.exit(1)


def load_existing_state(state_path: Path, sb_path: Path) -> dict[str, dict]:
    state: dict[str, dict] = {}
    if sb_path.exists():
        old_sb = json.loads(sb_path.read_text(encoding="utf-8"))
        for s in old_sb.get("scenes", []):
            state[s["shot"]] = {k: s.get(k, v) for k, v in DYNAMIC_DEFAULTS.items()}
    if state_path.exists():
        st_cfg = json.loads(state_path.read_text(encoding="utf-8"))
        for sid, vals in st_cfg.get("shots", {}).items():
            state.setdefault(sid, dict(DYNAMIC_DEFAULTS))
            for k, v in vals.items():
                if k in DYNAMIC_DEFAULTS and (v or not state[sid].get(k)):
                    state[sid][k] = v
    return state


def auto_assign_kf_anchors(scenes: list[dict], bible: dict) -> None:
    """v10.6 已废除带活人同场锚点（Qwen 2.1 VAE reference_latents 传入带人物图必致鬼影串色与透视死锁）。
    所有镜头 `<image1>` 严格使用对应角度的纯无人空景底图（ENV_0/180/90、WSTEPS_0/180、CORR/CORR_180/CORR_90）。
    """
    return


def auto_sample_canaries(scenes: list[dict], existing_kf: list[str]) -> list[str]:
    if not any(s.get("canary") for s in scenes):
        picks = [
            next((s for s in scenes if s.get("audio_mode") == "h3_speak"), None),
            next((s for s in scenes if s.get("audio_mode") == "inner_vo" and not str(s.get("subject", "")).startswith("prop_")), None),
            next((s for s in scenes if str(s.get("subject", "")).startswith("prop_") or s.get("type") == "action_burst"), None),
        ]
        for p in picks:
            if p is not None:
                p["canary"] = True
    if existing_kf:
        return existing_kf
    kf_ids = [s["shot"] for s in scenes if s.get("kf_tier") == "T3" or s.get("kf_engine") == "seedream55"][:4]
    # 保证覆盖多人同框镜与道具/文字镜，避免金丝雀漏测多参考图
    multi_pick = next((s["shot"] for s in scenes if s.get("composition_type") in ("two_shot", "three_shot") and s["shot"] not in kf_ids), None)
    if multi_pick:
        kf_ids.append(multi_pick)
    prop_pick = next((s["shot"] for s in scenes if str(s.get("subject", "")).startswith("prop_") and s["shot"] not in kf_ids), None)
    if prop_pick:
        kf_ids.append(prop_pick)
    for s in scenes:
        if len(kf_ids) >= 8:
            break
        if s.get("canary") and s["shot"] not in kf_ids:
            kf_ids.append(s["shot"])
    return kf_ids or [s["shot"] for s in scenes[:4]]


def compile_episode(
    shots_path: Path,
    bible_override: Path | None = None,
    state_override: Path | None = None,
    pack_cuts: bool = False,
    no_pack_cuts: bool = False,
) -> Path:
    ep_dir = shots_path.resolve().parent
    ep_cfg = json.loads(shots_path.read_text(encoding="utf-8"))
    bible_path, bible = resolve_bible(ep_dir, ep_cfg, bible_override)
    ep_tag = str(ep_cfg.get("episode", "EP01")).lower().replace(".", "")
    state_path = state_override or (ep_dir / ep_cfg.get("state_file", f"{ep_tag}_state.json"))
    sb_path = ep_dir / "storyboard.json"
    fps = float(ep_cfg.get("fps") or bible.get("fps", 24))

    prev_sb_packed = False
    if sb_path.exists():
        try:
            prev_sb_packed = bool(json.loads(sb_path.read_text(encoding="utf-8")).get("auto_pack_cuts", False))
        except Exception:
            prev_sb_packed = False
    do_pack = False if no_pack_cuts else (bool(pack_cuts) or bool(ep_cfg.get("auto_pack_cuts", False)) or prev_sb_packed)

    prev_state = load_existing_state(state_path, sb_path)
    # 模式 C · Stage 1.5 预配音精准时长锚点表自动对接
    timing_map: dict[str, dict] = {}
    timing_p = ep_dir / "01b_voice_timing.json"
    if timing_p.is_file():
        for it in json.loads(timing_p.read_text(encoding="utf-8")).get("lines", []):
            timing_map[it["line_id"]] = it

    scenes = []
    for raw in (ep_cfg.get("shots") or ep_cfg.get("scenes", [])):
        s = dict(raw)
        sid = s["shot"]
        st = prev_state.get(sid, {})
        for k, dv in DYNAMIC_DEFAULTS.items():
            s[k] = st.get(k, dv)
        s["cn_chars"] = len(strip_cn(s.get("dialogue", "")))
        s["is_inner_voice"] = (s.get("audio_mode") == "inner_vo")
        s.setdefault("ref_images", [f"keyframes/{sid}.png"])
        s["states_active"] = list(s.get("states_active", []))
        scenes.append(s)

    # 若存在 Stage 1.5 预配音表，自动回填 voice_line_id 对应 tts_dur / scratch_audio 并生成整段 vo_blocks
    vo_blocks: list[dict] = []
    if timing_map:
        by_vlid: dict[str, list[dict]] = {}
        for s in scenes:
            vlid = str(s.get("voice_line_id", "") or "").strip()
            if vlid and vlid in timing_map:
                by_vlid.setdefault(vlid, []).append(s)
        for vlid, grp in by_vlid.items():
            tinfo = timing_map[vlid]
            full_cn = strip_cn("".join(x.get("dialogue", "") for x in grp))
            cur_sha = hashlib.sha1(full_cn.encode("utf-8")).hexdigest()[:16]
            if tinfo.get("dialogue_sha1") and cur_sha != tinfo["dialogue_sha1"]:
                print(
                    f"[WARN] {vlid} 分镜台词与预配音原文不一致（可能后期改词未重录），"
                    f"请运行: python shared_scripts/prescore_script.py synth {ep_dir} --lines {vlid}",
                    file=sys.stderr,
                )
            tot_dur = float(tinfo.get("tts_dur", 0) or 0)
            wav_rel = str(tinfo.get("wav_path", ""))
            if len(grp) == 1:
                grp[0]["tts_dur"] = round(tot_dur, 2)
                if wav_rel:
                    grp[0]["scratch_audio"] = wav_rel
            else:
                # 多镜共享同一整段心声：按子句时间戳或汉字数比例切算各镜参考段长，并登记 vo_blocks 整段铺轨
                clauses = tinfo.get("clauses") or []
                weights = [max(1, len(strip_cn(x.get("dialogue", "")))) for x in grp]
                tot_w = sum(weights) or 1
                used_c = 0
                for idx_g, sc in enumerate(grp):
                    sc_cn = strip_cn(sc.get("dialogue", ""))
                    seg_dur = 0.0
                    matched_c = ""
                    k = used_c
                    while k < len(clauses) and len(matched_c) < len(sc_cn):
                        matched_c += strip_cn(clauses[k].get("text", ""))
                        seg_dur += float(clauses[k].get("dur", 0) or 0)
                        k += 1
                    if seg_dur > 0 and (sc_cn in matched_c or matched_c in sc_cn):
                        used_c = k
                        sc["tts_dur"] = round(seg_dur, 2)
                    else:
                        sc["tts_dur"] = round(tot_dur * (weights[idx_g] / tot_w), 2)
                    if idx_g == 0 and wav_rel:
                        sc["scratch_audio"] = wav_rel
                    else:
                        sc["scratch_audio"] = ""
            if any(x.get("audio_mode") == "inner_vo" for x in grp) and wav_rel:
                vo_blocks.append({
                    "line_id": vlid,
                    "shots": [x["shot"] for x in grp],
                    "audio_path": wav_rel,
                    "dur": round(tot_dur, 2),
                    "text": tinfo.get("dialogue", ""),
                })

    # 制片层自动推导 length_frames（仅在导演未显式指定时自动填充，兼容历史项目）
    for i, s in enumerate(scenes):
        if not int(s.get("length_frames", 0) or 0):
            s["length_frames"] = derive_length_frames(scenes, i, fps)
        tier, _ = kf_qc.classify_kf_tier(s)
        kf_eng, _ = kf_qc.classify_kf_engine(s)
        vid_eng, _ = kf_qc.infer_video_engine(s)
        s["kf_tier"], s["kf_engine"], s["video_engine"] = tier, kf_eng, vid_eng

    auto_assign_kf_anchors(scenes, bible)

    idx = {s["shot"]: i for i, s in enumerate(scenes)}
    for ledger in ep_cfg.get("state_ledger", []):
        f_sid, t_sid = ledger.get("from_shot", ""), ledger.get("to_shot", "")
        if f_sid not in idx or t_sid not in idx or idx[f_sid] > idx[t_sid]:
            sys.exit(f"[FAIL] state_ledger `{ledger.get('id')}` 区间非法：{f_sid}..{t_sid}")
        lo, hi = idx[f_sid], idx[t_sid]
        owner = str(ledger.get("subject", "")).strip()
        for k, sc in enumerate(scenes):
            applies = (not owner or owner in ("all", "scene") or sc.get("subject") == owner
                       or sc.get("composition_type") in ("two_shot", "three_shot", "ots"))
            if lo <= k <= hi and applies:
                if ledger["id"] not in sc["states_active"]:
                    sc["states_active"].append(ledger["id"])
            elif ledger["id"] in sc["states_active"]:
                sc["states_active"].remove(ledger["id"])

    verify_script_sync(ep_dir / ep_cfg.get("script_file", "01_文学剧本.md"), scenes)
    kf_canaries = auto_sample_canaries(scenes, list(ep_cfg.get("kf_canary_shots", [])))

    scene_axes = [dict(ax) for ax in ep_cfg.get("scene_axes", [])]
    state_ledger = [dict(st) for st in ep_cfg.get("state_ledger", [])]
    absorbed_map: dict[str, str] = {}
    if do_pack:
        scenes, absorbed_map = auto_pack_dual_cuts(scenes, fps)
        if absorbed_map:
            for item in scene_axes + state_ledger:
                if item.get("from_shot") in absorbed_map:
                    item["from_shot"] = absorbed_map[item["from_shot"]]
                if item.get("to_shot") in absorbed_map:
                    item["to_shot"] = absorbed_map[item["to_shot"]]

    voice_profiles = {cid: c["voice"] for cid, c in bible.get("characters", {}).items() if "voice" in c}
    if ep_cfg.get("shot_tts_overrides"):
        voice_profiles["shot_overrides"] = ep_cfg["shot_tts_overrides"]

    compiled = {
        "schema_version": "v10.5",
        "project": ep_cfg.get("project") or bible.get("project", ep_dir.name),
        "series_bible": os.path.relpath(bible_path, ep_dir).replace("\\", "/"),
        "state_file": state_path.name,
        "episode": ep_cfg.get("episode", "EP01"),
        "fps": int(fps),
        "style_lock": ep_cfg.get("style_lock") or bible.get("style_lock", "3D CG Chinese xianxia donghua animation"),
        "kf_style_lock": ep_cfg.get("kf_style_lock") or bible.get("kf_style_lock", "UE5国漫3D影视光追质感"),
        "script_version": ep_cfg.get("script_version", "v1"),
        "storyboard_version": ep_cfg.get("storyboard_version", "v10"),
        "act_titles": ep_cfg.get("act_titles", {}),
        "new_env_zones_needed": ep_cfg.get("new_env_zones_needed", []),
        "new_props_needed": ep_cfg.get("new_props_needed", []),
        "auto_pack_cuts": bool(do_pack),
        "kf_canary_shots": kf_canaries,
        "scene_axes": scene_axes,
        "state_ledger": state_ledger,
        "voice_profiles": voice_profiles,
        "vo_blocks": vo_blocks,
        "scenes": scenes,
    }
    sb_path.write_text(json.dumps(compiled, ensure_ascii=False, indent=2), encoding="utf-8")
    state_out = {"episode": compiled["episode"], "shots": {s["shot"]: {k: s[k] for k in DYNAMIC_DEFAULTS} for s in scenes}}
    state_path.write_text(json.dumps(state_out, ensure_ascii=False, indent=2), encoding="utf-8")
    render_director_sheet.render_sheet(compiled, ep_dir / "02_导演分镜表.md", bible=bible)
    preserved = sum(1 for s in scenes if float(s.get("tts_dur", 0) or 0) > 0)
    n_fl2v = sum(1 for s in scenes if s.get("video_engine") == "fl2va")
    n_r2v = sum(1 for s in scenes if s.get("video_engine") == "ref2va")
    n_s25 = sum(1 for s in scenes if s.get("video_engine") == "seedance25_m2v")
    n_sd = sum(1 for s in scenes if s.get("kf_engine") == "seedream55")
    pack_note = f" | 自动双镜打包={len(absorbed_map)}组" if absorbed_map else ""
    print(
        f"[OK] SSOT v10.2 非破坏性编译完成：{sb_path} ({len(scenes)} 镜 · 保留 {preserved} 条语音状态 | "
        f"首帧 Seedream={n_sd}/Qwen={len(scenes)-n_sd} | 视频 FL2VA={n_fl2v}/Ref2VA={n_r2v}/Seedance={n_s25}{pack_note})"
    )
    return sb_path


def main():
    ap = argparse.ArgumentParser(description="跨集通用 SSOT v10.2 编译器（series_bible + epXX_shots + epXX_state -> storyboard.json）")
    ap.add_argument("shots", type=Path, help="单集声明式分镜 epXX_shots.json")
    ap.add_argument("--bible", type=Path, default=None, help="可选指定 series_bible.json 路径")
    ap.add_argument("--state", type=Path, default=None, help="可选指定 epXX_state.json 路径")
    ap.add_argument("--pack-cuts", action="store_true", help="自动将相邻 h3_speak + lcut_cover（总实剪<=5.2s）打包为单节点 124f–141f Ref2VA 双镜任务")
    ap.add_argument("--no-pack-cuts", action="store_true", help="显式取消已有双镜打包态，强制按单镜展开编译")
    args = ap.parse_args()
    compile_episode(args.shots, args.bible, args.state, pack_cuts=args.pack_cuts, no_pack_cuts=args.no_pack_cuts)


if __name__ == "__main__":
    main()
