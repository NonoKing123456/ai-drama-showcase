#!/usr/bin/env python3
"""增量合并与切片工具（v9.2）：
解决大 JSON（70-260KB）撞 6KB/62s 代理断流与并发覆盖问题，同时支持：
  1) merge-acts    : 将 meta.json + 多幕 shots_act*.json 合并为 epXX_shots.json
  2) apply-shots   : Stage 2 局部 patch 修复 epXX_shots.json（可选冻结轴线/状态账本防打地鼠）
  3) extract-act   : Stage 5 提取单幕切片（含本幕活跃 state_ledger + 上幕尾镜锚点）
  4) apply-prompts : Stage 5 将 prompts_act*.json 安全合入 epXX_state.json（不踩踏 tts_dur/ref_audios）
"""
import argparse
import json
import re
import sys
from pathlib import Path

KEEP_FIELDS = (
    "shot", "act", "type", "subject", "env_zone", "shot_size", "camera_height_angle",
    "composition_type", "facing", "eyeline_target", "fg_element", "camera_move", "audio_mode",
    "speaker", "emotion", "dialogue", "length_frames", "edit_sec", "start_state",
    "action_beat", "end_state", "physical_action", "kf_tier", "kf_engine", "kf_anchor_shot",
    "kf_prompt", "video_engine", "ref_images",
    "ref_audios", "states_active", "same_frame_lock", "silent_ok", "cuts",
    "frame_role", "prompt",
)
ALLOWED_STATIC_FLAGS = {"same_frame_lock", "silent_ok", "cuts", "frame_role", "camera_move", "length_frames"}


def load_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def save_json(p: Path, data: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_merge_acts(args: argparse.Namespace) -> None:
    meta = load_json(args.meta)
    shots, seen = [], set()
    for act_file in args.acts:
        raw = load_json(act_file)
        items = raw if isinstance(raw, list) else raw.get("shots", [])
        for s in items:
            sid = s.get("shot")
            if not sid:
                sys.exit(f"[FAIL] {act_file} 中存在缺失 shot 字段的条目")
            if sid in seen:
                sys.exit(f"[FAIL] 重复镜号 {sid}（位于 {act_file}）")
            seen.add(sid)
            shots.append(s)
    meta["shots"] = shots
    save_json(args.target, meta)
    print(f"[OK] merge-acts -> {args.target} ({len(shots)} shots from {len(args.acts)} files)")


def cmd_apply_shots(args: argparse.Namespace) -> None:
    ep = load_json(args.target)
    patch = load_json(args.patch)
    frozen = set(args.freeze_shots.split(",")) if args.freeze_shots else set()
    frozen.discard("")

    if "update_meta" in patch:
        for k, v in patch["update_meta"].items():
            if args.freeze_invariants and k in ("scene_axes", "state_ledger"):
                sys.exit(f"[BLOCKED] 冻结模式禁止修改 {k}，防止跨镜打地鼠振荡")
            ep[k] = v

    shots = list(ep.get("shots", []))
    idx = {s["shot"]: i for i, s in enumerate(shots)}
    updated, inserted, deleted = 0, 0, 0

    for sid in patch.get("delete_shots", []):
        if sid in frozen:
            sys.exit(f"[BLOCKED] 禁止删除已冻结镜号 {sid}")
        if sid in idx:
            shots[idx[sid]] = None
            deleted += 1
    shots = [s for s in shots if s is not None]
    idx = {s["shot"]: i for i, s in enumerate(shots)}

    for sid, fields in patch.get("update_shots", {}).items():
        if sid in frozen:
            sys.exit(f"[BLOCKED] 禁止修改已冻结镜号 {sid}")
        if sid not in idx:
            sys.exit(f"[FAIL] update_shots 中的镜号 {sid} 不存在于 {args.target}")
        shots[idx[sid]].update(fields)
        updated += 1

    for item in patch.get("insert_after", []):
        after_sid, new_shot = item["after"], item["shot"]
        if after_sid not in idx:
            sys.exit(f"[FAIL] insert_after 参照镜号 {after_sid} 不存在")
        new_sid = new_shot.get("shot", "")
        if not new_sid or new_sid in idx:
            sys.exit(f"[FAIL] insert_after 新镜号 `{new_sid}` 缺失或与现有镜号重复")
        shots.insert(idx[after_sid] + 1, new_shot)
        idx = {s["shot"]: i for i, s in enumerate(shots)}
        inserted += 1

    ep["shots"] = shots
    save_json(args.target, ep)
    print(f"[OK] apply-shots -> {args.target} (updated={updated}, inserted={inserted}, deleted={deleted}, total={len(shots)})")


def extract_soundscape(prompt: str) -> str:
    m = re.search(r"overall_soundscape\s*:\s*(.+)", prompt or "")
    return m.group(1).strip() if m else ""


def cmd_extract_act(args: argparse.Namespace) -> None:
    sb = load_json(args.storyboard)
    scenes = sb.get("scenes", [])
    act_indices = [i for i, s in enumerate(scenes) if s.get("act") == args.act]
    if not act_indices:
        acts = sorted({s.get("act", "") for s in scenes})
        sys.exit(f"[FAIL] 未找到幕次 {args.act}，可用幕次：{acts}")

    act_scenes = [scenes[i] for i in act_indices]
    first_idx = act_indices[0]
    prev_tail = None
    if first_idx > 0:
        ps = scenes[first_idx - 1]
        prev_tail = {
            "shot": ps.get("shot"), "act": ps.get("act"), "env_zone": ps.get("env_zone"),
            "end_state": ps.get("end_state"), "camera_move": ps.get("camera_move"),
            "overall_soundscape": extract_soundscape(ps.get("prompt", "")),
        }

    active_ids = set()
    for s in act_scenes:
        active_ids.update(s.get("states_active", []))
    ledgers = [l for l in sb.get("state_ledger", []) if l.get("id") in active_ids]
    compact = [{k: s[k] for k in KEEP_FIELDS if k in s} for s in act_scenes]

    out_obj = {
        "episode": sb.get("episode"),
        "style_lock": sb.get("style_lock", ""),
        "kf_style_lock": sb.get("kf_style_lock", ""),
        "act": args.act,
        "act_title": (sb.get("act_titles") or {}).get(args.act, ""),
        "shot_count": len(compact),
        "prev_act_tail": prev_tail,
        "scene_axes": sb.get("scene_axes", []),
        "active_state_ledger": ledgers,
        "shots": compact,
    }
    save_json(args.out, out_obj)
    print(f"[OK] extract-act {args.act} -> {args.out} ({len(compact)} shots, {len(ledgers)} active states)")


def cmd_apply_prompts(args: argparse.Namespace) -> None:
    ep_path = args.ep_shots.resolve()
    ep_dir = ep_path.parent
    ep = load_json(ep_path)
    patch = load_json(args.patch)
    frozen = {x.strip().upper() for x in (args.freeze_shots or "").split(",") if x.strip()}
    for sid in patch.get("prompts", {}).keys():
        if sid.upper() in frozen:
            sys.exit(f"[BLOCKED] apply-prompts 禁止修改已冻结镜号 {sid}")
    for sid in patch.get("shot_fields", {}).keys():
        if sid.upper() in frozen:
            sys.exit(f"[BLOCKED] apply-prompts 禁止修改已冻结镜号 {sid} 的 shot_fields")

    ep_tag = str(ep.get("episode", "EP01")).lower().replace(".", "")
    state_path = args.state or (ep_dir / ep.get("state_file", f"{ep_tag}_state.json"))
    state = load_json(state_path) if state_path.exists() else {"episode": ep.get("episode"), "shots": {}}
    state.setdefault("shots", {})

    valid_ids = {s["shot"] for s in ep.get("shots", [])}
    p_cnt, f_cnt = 0, 0
    for sid, prompt_text in patch.get("prompts", {}).items():
        if sid not in valid_ids:
            sys.exit(f"[FAIL] 提示词补丁中的镜号 {sid} 不存在于 {ep_path.name}")
        state["shots"].setdefault(sid, {"tts_dur": 0.0, "scratch_audio": "", "ref_audios": [], "prompt": ""})
        state["shots"][sid]["prompt"] = prompt_text
        p_cnt += 1
    save_json(state_path, state)

    shot_fields = patch.get("shot_fields", {})
    if shot_fields:
        by_id = {s["shot"]: s for s in ep.get("shots", [])}
        for sid, fields in shot_fields.items():
            if sid not in by_id:
                sys.exit(f"[FAIL] shot_fields 中镜号 {sid} 不存在")
            bad = set(fields.keys()) - ALLOWED_STATIC_FLAGS
            if bad:
                sys.exit(f"[BLOCKED] shot_fields 含非白名单静态字段 {sorted(bad)}，请走 apply-shots")
            by_id[sid].update(fields)
            f_cnt += 1
        save_json(ep_path, ep)
    print(f"[OK] apply-prompts -> {state_path.name} (prompts={p_cnt}, static_flags={f_cnt})")


def cmd_apply_kf_prompts(args: argparse.Namespace) -> None:
    ep_path = args.ep_shots.resolve()
    ep_dir = ep_path.parent
    ep = load_json(ep_path)
    patch = load_json(args.patch)
    frozen = {x.strip().upper() for x in (args.freeze_shots or "").split(",") if x.strip()}
    kf_map = patch.get("kf_prompts") or patch.get("prompts") or {}
    for sid in kf_map.keys():
        if sid.upper() in frozen:
            sys.exit(f"[BLOCKED] apply-kf-prompts 禁止修改已冻结镜号 {sid}")

    ep_tag = str(ep.get("episode", "EP01")).lower().replace(".", "")
    state_path = args.state or (ep_dir / ep.get("state_file", f"{ep_tag}_state.json"))
    state = load_json(state_path) if state_path.exists() else {"episode": ep.get("episode"), "shots": {}}
    state.setdefault("shots", {})

    valid_ids = {s["shot"] for s in ep.get("shots", [])}
    cnt = 0
    for sid, kf_text in kf_map.items():
        if sid not in valid_ids:
            sys.exit(f"[FAIL] 首帧词补丁中的镜号 {sid} 不存在于 {ep_path.name}")
        state["shots"].setdefault(sid, {"tts_dur": 0.0, "scratch_audio": "", "ref_audios": [], "kf_prompt": "", "prompt": ""})
        state["shots"][sid]["kf_prompt"] = str(kf_text).strip()
        cnt += 1
    save_json(state_path, state)
    print(f"[OK] apply-kf-prompts -> {state_path.name} (kf_prompts={cnt})")


def main() -> None:
    ap = argparse.ArgumentParser(description="红果 AI 短剧 v10.5 按幕增量合并与切片工具")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("merge-acts")
    p1.add_argument("target", type=Path)
    p1.add_argument("--meta", type=Path, required=True)
    p1.add_argument("--acts", type=Path, nargs="+", required=True)
    p1.set_defaults(func=cmd_merge_acts)

    p2 = sub.add_parser("apply-shots")
    p2.add_argument("target", type=Path)
    p2.add_argument("--patch", type=Path, required=True)
    p2.add_argument("--freeze-invariants", action="store_true")
    p2.add_argument("--freeze-shots", default="")
    p2.set_defaults(func=cmd_apply_shots)

    p3 = sub.add_parser("extract-act")
    p3.add_argument("storyboard", type=Path)
    p3.add_argument("--act", required=True)
    p3.add_argument("--out", type=Path, required=True)
    p3.set_defaults(func=cmd_extract_act)

    p4 = sub.add_parser("apply-prompts")
    p4.add_argument("ep_shots", type=Path)
    p4.add_argument("--patch", type=Path, required=True)
    p4.add_argument("--state", type=Path, default=None)
    p4.add_argument("--freeze-shots", default="", help="逗号分隔的已冻结镜号，命中即硬拦截")
    p4.set_defaults(func=cmd_apply_prompts)

    p5 = sub.add_parser("apply-kf-prompts")
    p5.add_argument("ep_shots", type=Path)
    p5.add_argument("--patch", type=Path, required=True)
    p5.add_argument("--state", type=Path, default=None)
    p5.add_argument("--freeze-shots", default="", help="逗号分隔的已冻结镜号，命中即硬拦截")
    p5.set_defaults(func=cmd_apply_kf_prompts)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
