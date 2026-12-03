#!/usr/bin/env python3
"""红果 AI 短剧 v8.2 自动化门禁校验器（Gate 1 空间与机位熵 + Gate 1.5 生图词稀释/AST + Gate 2 首帧去重 + Gate 3 H3 音画硬门禁）。"""
import argparse
import ast
import importlib.util
import inspect
import json
import re
import subprocess
import sys
import wave
from collections import Counter, defaultdict
from pathlib import Path

BANNED_REALISM = re.compile(r"\b(short[- ]?drama|live[- ]?action|cosplay|photorealistic|real\s+person)\b", re.I)
BANNED_NEG = re.compile(r"\b(not|no|never|without|don't|cannot|can't)\b", re.I)
BANNED_WEAK_VOICE = re.compile(r"\b(breathless|breathy|sobbing|gasps?|gasping|muffled|whispering|shaky\s+breath)\b", re.I)
BANNED_BOILERPLATE = re.compile(r"(\d+(?:\.\d+)?s\s*[-–~]\s*\d+(?:\.\d+)?s|voice\s*&\s*acting\s*lock|strictly\s+matching.*composition)", re.I)
BANNED_DRIFT_CAMERA = re.compile(
    r"\b(?:camera\s+)?(?:smoothly\s+)?widening\s+outward\b",
    re.I,
)
WALK_TRAP = re.compile(r"\b(walking|strolling|pulling\s+(?:slightly\s+)?back|tracking\s+back)\b", re.I)
FIRM_ANCHOR = re.compile(r"\b(stand(?:s|ing)\s+firmly|planted\s+in\s+place|stationary|stand(?:s|ing)\s+still|seated|kneel(?:s|ing))\b", re.I)
PUSH_IN_RE = re.compile(r"\b(push(?:es|ing)?[- ]?in|dolly[- ]?in|zoom(?:s|ing)?[- ]?in)\b", re.I)
CLOSED_LIPS_RE = re.compile(
    r"\b(?:lips\s+(?:remain(?:ing)?|stay(?:s|ing)?)\s+(?:completely\s+|firmly\s+)?closed|"
    r"keep(?:s|ing)?\s+(?:his|her|their)\s+lips\s+(?:completely\s+|firmly\s+)?closed)\b",
    re.I,
)
ENG_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9'-]*")

# v9.0 五大片场物理连贯性校验正则（Gate 1 零成本前置拦截）
HIDDEN_PROP_RE = re.compile(r"(药渣|黑渣|碎屑|纸条|粉末|暗器|毒针|藏.{0,4}(袖|发|衣))")
TINY_SCALE_RE = re.compile(r"(指甲|米粒|绿豆|芝麻|微小|极轻|极薄|薄片|茶叶|毫米|寸|细小|微尘)")
STOP_POSE_RE = re.compile(r"(停步|扶柱|刹停|站定|驻足)")
MOMENTUM_RE = re.compile(r"(惯性|前倾|前扬|衣摆|发尾|未稳|刹停|余势|顺势|刚刹)")
WATCH_DEPART_RE = re.compile(r"(目送|离去|远去|背影渐远|离开)")
DARK_OUTDOOR_RE = re.compile(r"(暗影|黑暗|漆黑|昏暗|阴暗)")
DAYLIGHT_RE = re.compile(r"(阳光|日光|暖阳|日照|通透|亮|白昼|晴朗)")
KNEEL_STATE_RE = re.compile(r"(kneel|sit|跪|坐)", re.I)
GROUND_ANCHOR_RE = re.compile(r"(跪|地面|青石|石板|蒲团|膝|坐)")

# 通用不可拍文学/心理词（剧集专属禁词请在 series_bible.json 的 extra_unfilmable_words 配置）
UNFILMABLE_METAPHOR = re.compile(
    r"(五雷轰顶|灵魂出窍|眼里.{0,4}冒火|卷钱跑路|憋出一肚坏水|满血复活|假笑咔嚓裂开|"
    r"山雨欲来|滴水不漏|面具彻底碎裂|抛下.{0,6}钩子|丝毫不怀疑|死活不露破绽|"
    r"瞳孔地震|字字入耳心神微荡|最深秘密.{0,6}道破|劫后余生)"
)

VALID_HEIGHTS = {"bird_eye", "high_down", "eye_level", "low_up", "ground_level", "dutch_15"}
VALID_COMPS = {"single", "ots", "two_shot", "three_shot", "profile_90", "pov", "insert_macro", "silhouette"}
VALID_CAMERA_MOVES = {
    "static", "push_in", "fast_push_in", "slow_push_in", "pull_out", "slow_pull_out",
    "pan_left", "pan_right", "truck_left", "truck_right", "tilt_up", "tilt_down",
    "pedestal_up", "pedestal_down", "arc_left", "arc_right", "track_side",
    "handheld_tense", "handheld_micro",
}


def load_bible(cfg: dict, work_root: Path | None) -> dict:
    if isinstance(cfg.get("series_bible"), dict):
        return cfg["series_bible"]
    if work_root is None:
        return {}
    sb_field = cfg.get("series_bible")
    rel = sb_field if isinstance(sb_field, str) and sb_field else cfg.get("series_bible_file", "series_bible.json")
    p_rel = Path(rel)
    cands = [p_rel] if p_rel.is_absolute() else [work_root / p_rel, work_root.parent / p_rel]
    cands.extend([work_root / "series_bible.json", work_root.parent / "series_bible.json"])
    for cand in cands:
        if cand.exists():
            return json.loads(cand.read_text(encoding="utf-8"))
    return {}


def probe_audio_dur(path: Path) -> float:
    if path.suffix.lower() == ".wav":
        try:
            with wave.open(str(path), "rb") as w:
                return w.getnframes() / float(w.getframerate())
        except Exception:
            pass
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)], text=True
    )
    return float(out.strip())


def resolve_path(work_root: Path, rel: str) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else (work_root / rel)


def check_gate1(cfg: dict, work_root: Path | None = None) -> tuple[list[str], list[str]]:
    """Gate 1（v10 纯物理与数据契约硬门禁）：零美学配额，专拦物理穿帮、类型错误与上下游硬冲突。"""
    errors, warns = [], []
    scenes = cfg.get("scenes", [])
    fps = float(cfg.get("fps", 24))
    if not scenes:
        return ["分镜表为空（scenes 缺失）"], warns

    if cfg.get("new_env_zones_needed"):
        errors.append(f"[UPSTREAM_BIBLE] 剧本需要新场景未注册至 series_bible.json：{cfg['new_env_zones_needed']}（请先补录圣经，严禁借壳长廊穿帮）")
    if cfg.get("new_props_needed"):
        errors.append(f"[UPSTREAM_BIBLE] 剧本需要新跨镜道具未注册至 series_bible.json：{cfg['new_props_needed']}（请先补录圣经 props，严禁跨镜道具漂移）")

    bible = load_bible(cfg, work_root)
    valid_envs = set(bible.get("env_zones", {}).keys())
    extra_words = [w for w in bible.get("extra_unfilmable_words", []) if str(w).strip()]
    extra_re = re.compile("|".join(re.escape(str(w)) for w in extra_words)) if extra_words else None

    shot_ids = [s.get("shot", f"#{i+1}") for i, s in enumerate(scenes)]
    shot_idx = {sid: i for i, sid in enumerate(shot_ids)}
    by_subj: dict[str, list[dict]] = defaultdict(list)
    push_streak = 0
    prev_push_speed = ""

    for i, s in enumerate(scenes):
        sid = shot_ids[i]
        subj = str(s.get("subject", ""))
        is_prop = subj.startswith("prop_")
        for f in ("start_state", "action_beat", "end_state", "physical_action", "env_zone"):
            if not str(s.get(f, "")).strip():
                errors.append(f"[{sid}] 缺少必填字段 `{f}`")
        if valid_envs and s.get("env_zone") and s["env_zone"] not in valid_envs:
            errors.append(f"[{sid}] env_zone `{s['env_zone']}` 未在 series_bible.json 注册，允许值：{sorted(valid_envs)}")

        ch = str(s.get("camera_height_angle", ""))
        cp = str(s.get("composition_type", ""))
        ey = str(s.get("eyeline_target", "")).strip()
        cam_mv = str(s.get("camera_move", "")).lower()
        if ch == "dutch_15" and cam_mv == "track_side":
            errors.append(f"[{sid}] 禁止 dutch_15 + track_side 组合（斜构图横移必致空间撕裂，与 Gate 3 对齐）")

        if not is_prop:
            by_subj[subj].append(s)
            if ch not in VALID_HEIGHTS:
                errors.append(f"[{sid}] 人物镜缺失/非法 camera_height_angle `{ch}`")
            if cp not in VALID_COMPS:
                errors.append(f"[{sid}] 人物镜缺失/非法 composition_type `{cp}`")
            if not ey:
                errors.append(f"[{sid}] 人物镜缺失 eyeline_target（视线落点，杜绝默认盯镜头）")
            # v10 补全 three_quarter_left/right 扭脖子硬拦截
            fc = str(s.get("facing", "")).lower()
            fc_left = fc in ("left", "three_quarter_left")
            fc_right = fc in ("right", "three_quarter_right")
            if cp not in ("two_shot", "three_shot", "pov") and (
                (fc_left and ey in ("offscreen_right", "offscreen_top_right", "offscreen_bottom_right")) or
                (fc_right and ey in ("offscreen_left", "offscreen_top_left", "offscreen_bottom_left"))
            ):
                errors.append(f"[朝向视线矛盾] [{sid}] facing=`{fc}` 却配 eyeline=`{ey}`（扭脖子穿帮，请改正确机位或拆分轴线场）")
            if (fc == "back" or ey == "away_back") and s.get("audio_mode") == "h3_speak" and cp not in ("two_shot", "three_shot"):
                errors.append(f"[背影误开口] [{sid}] 纯背影镜 (`facing={fc}/eyeline={ey}`) 不可标 h3_speak")

        vis_txt = f"{s.get('start_state','')} {s.get('action_beat','')} {s.get('physical_action','')} {s.get('kf_prompt_override','')}"
        if m := UNFILMABLE_METAPHOR.search(vis_txt):
            errors.append(f"[{sid}] 含不可拍文学心理词 `{m.group(0)}`（须改为摄影机可拍的物理动作/表情）")
        if extra_re and (m := extra_re.search(vis_txt)):
            errors.append(f"[{sid}] 含剧集禁拍心理词 `{m.group(0)}`（须改为摄影机可拍的物理动作/表情）")
        if re.search(r"(特写切|手切|脚部切|切回|硬切|瞬切|再切)", vis_txt):
            errors.append(f"[{sid}] 疑似单首帧假单镜（含多机位切换词）：单镜严格 1 首帧 1 机位")

        if (is_prop or s.get("type") == "prop_insert") and HIDDEN_PROP_RE.search(vis_txt) and not TINY_SCALE_RE.search(vis_txt):
            warns.append(f"[{sid}] 隐藏小物证建议写明微小尺度参照（如极轻极薄），防生图生成过大重块")
        if i > 0 and not is_prop:
            prev_s = scenes[i - 1]
            prev_cm = str(prev_s.get("camera_move", "")).lower()
            if prev_cm.startswith("track_") and prev_s.get("subject") == subj and STOP_POSE_RE.search(vis_txt):
                if not MOMENTUM_RE.search(vis_txt):
                    warns.append(f"[{sid}] 承接上镜跟拍 `{prev_cm}` 的停步镜建议写明刹停惯性")
        if cp in ("two_shot", "three_shot") and WATCH_DEPART_RE.search(vis_txt):
            if str(s.get("facing", "")).lower() == "front":
                errors.append(f"[{sid}] 纵深目送远去镜前景 facing 不可为 `front`（须背侧身面向后景目标）")

        if not is_prop:
            st_rules = bible.get("state_visual_rules", {})
            ledger_subj = {st.get("id", ""): st.get("subject", "") for st in cfg.get("state_ledger", [])}
            chars_meta = bible.get("characters", {})
            for st_id in s.get("states_active", []):
                if KNEEL_STATE_RE.search(str(st_id)):
                    owner = str(ledger_subj.get(st_id, "")).strip()
                    if not owner:
                        low_id = str(st_id).lower()
                        for ck, cv in chars_meta.items():
                            ak = str(cv.get("asset_key", "")).lower()
                            if low_id.startswith(ck.lower() + "_") or (ak and low_id.startswith(ak + "_")):
                                owner = ck
                                break
                    if owner and owner != subj:
                        continue
                    rule_txt = str(st_rules.get(st_id, ""))
                    if not (GROUND_ANCHOR_RE.search(rule_txt) or GROUND_ANCHOR_RE.search(vis_txt)):
                        errors.append(f"[{sid}] 处于跪/坐状态 `{st_id}` 但缺失地面/跪坐视觉锚点")

        ez_name = str(s.get("env_zone", ""))
        ez_info = bible.get("env_zones", {}).get(ez_name, {})
        if ez_info and not ez_info.get("is_indoor", False) and ez_name != "macro_clean":
            if s.get("shot_size") == "ECU" or cp == "insert_macro":
                if DARK_OUTDOOR_RE.search(vis_txt) and not DAYLIGHT_RE.search(vis_txt):
                    warns.append(f"[{sid}] 室外微距含暗影词且缺失通透照度锚点")

        if i > 0 and s.get("track", 1) != 2:
            p = scenes[i - 1]
            if subj and not is_prop and subj == p.get("subject"):
                if s.get("shot_size") in ("CU", "MCU") and p.get("shot_size") == s.get("shot_size"):
                    if ch == p.get("camera_height_angle") and cp == p.get("composition_type"):
                        errors.append(f"[{sid}] 与上镜 [{shot_ids[i-1]}] 同主角同景别同机位硬跳切")

        if s.get("track") == 2:
            src = s.get("tail_relay_from", "")
            if i == 0 or src != shot_ids[i - 1]:
                errors.append(f"[{sid}] 轨 2 尾帧接力 tail_relay_from 必须指向上镜 [{shot_ids[i-1] if i>0 else 'NONE'}]")
            if not s.get("same_subject_camera_as_prev", False):
                errors.append(f"[{sid}] 轨 2 尾帧接力未确认 same_subject_camera_as_prev=true")

        is_push = "push" in cam_mv
        if is_push:
            p_speed = "fast" if "fast" in cam_mv else ("slow" if "slow" in cam_mv else "normal")
            push_streak = (push_streak + 1) if p_speed == prev_push_speed else 1
            prev_push_speed = p_speed
            if push_streak >= 3:
                errors.append(f"[{sid}] 连续 {push_streak} 镜同向同速 push-in（支持两连递进推镜，超过 2 镜请穿插其他运镜）")
        else:
            push_streak = 0
            prev_push_speed = ""

        frames = int(s.get("length_frames", 0) or 0)
        edit_sec = float(s.get("edit_sec", 0) or (frames / fps if frames else 0.0))
        has_cuts = bool(s.get("cuts"))
        max_edit = 5.6 if has_cuts else 4.6
        if edit_sec < 0.5 or edit_sec > max_edit:
            errors.append(f"[{sid}] {'双镜打包' if has_cuts else '单镜'}实剪时长 {edit_sec:.2f}s 超出物理可剪范围 (0.5s~{max_edit:.1f}s)")
        static_lim = 3.55 if (s.get("audio_mode") == "inner_vo" or s.get("type") in ("reaction", "climax")) else 3.25
        eff_static_sec = (
            float(s["cuts"][0].get("shot1_edit_sec", edit_sec))
            if (has_cuts and isinstance(s["cuts"], list) and isinstance(s["cuts"][0], dict))
            else edit_sec
        )
        if cam_mv == "static" and eff_static_sec > static_lim:
            errors.append(f"[{sid}] 固定机位实剪 {eff_static_sec:.2f}s 超过 {static_lim:.2f}s 红线")
        if frames > 141:
            warns.append(f"[{sid}] 帧数 {frames}f 超过 141f 黄金稳态档，上 4090 前须金丝雀实测显存")

        # L-cut 与实测 tts_dur 时长守恒（兼容 v10 编译器自动升档 107f 的短对白镜）
        if s.get("audio_mode") == "h3_speak" and frames:
            cover_sec = edit_sec
            j = i + 1
            while j < len(scenes) and scenes[j].get("audio_mode") == "lcut_cover":
                cover_sec += float(scenes[j].get("edit_sec", 0) or 0)
                j += 1
            vid_sec = frames / fps
            tts_d = float(s.get("tts_dur", 0) or 0)
            if tts_d > 0:
                if tts_d > cover_sec + 0.15:
                    errors.append(f"[{sid}] 实测语音 {tts_d:.2f}s 超出 L-cut 实剪窗口 {cover_sec:.2f}s")
                if tts_d > vid_sec - 0.75:
                    errors.append(f"[{sid}] 实测语音 {tts_d:.2f}s 逼近/超过 H3 录制 {vid_sec:.2f}s（须留 >=0.75s 安全垫）")
            elif frames > 107 and cover_sec < vid_sec - 0.65:
                warns.append(f"[{sid}] L-cut 实剪覆盖 {cover_sec:.2f}s 远短于录制 {vid_sec:.2f}s（Stage 3 测音后请核对）")
            if cover_sec > vid_sec + 0.60:
                errors.append(f"[{sid}] L-cut 实剪覆盖 {cover_sec:.2f}s > H3 录制 {vid_sec:.2f}s + 0.60s（音频播完留死寂空拍）")
        elif s.get("audio_mode") == "inner_vo":
            tts_d = float(s.get("tts_dur", 0) or 0)
            vid_sec = frames / fps if frames else 0.0
            if tts_d > 0 and tts_d > edit_sec:
                errors.append(f"[{sid}] 实测心声 {tts_d:.2f}s 超出本镜实剪 {edit_sec:.2f}s")
            if tts_d > 0 and vid_sec and tts_d > vid_sec - 0.10:
                errors.append(f"[{sid}] 实测心声 {tts_d:.2f}s 逼近/超过视频帧长 {vid_sec:.2f}s")
        elif frames and edit_sec > (frames / fps + 0.05):
            errors.append(f"[{sid}] 垫镜/无声镜实剪 {edit_sec:.2f}s 超出视频帧长 {frames/fps:.2f}s")

    # 仅保留非 POV 盯镜头硬拦截（零美学配额，不逼凑数）
    for subj, lst in by_subj.items():
        n = len(lst)
        if n < 6:
            continue
        direct_cnt = sum(1 for x in lst if x.get("eyeline_target") == "direct_camera" and x.get("composition_type") != "pov")
        if direct_cnt / n > 0.15 or direct_cnt > 2:
            errors.append(f"[盯镜头超标] 角色 `{subj}` 非POV盯镜头 {direct_cnt}/{n} 镜（上限 ≤15% 且 ≤2镜）")

    # 180° 场次轴线守恒校验（强类型检查，彻底根治字符串静默瘫痪）
    for ax in cfg.get("scene_axes", []):
        ax_id = ax.get("id", "AX")
        f_sid, t_sid = ax.get("from_shot", ""), ax.get("to_shot", "")
        rules = ax.get("facing_lock")
        if not isinstance(rules, dict) or not rules:
            errors.append(f"[轴线格式错误] scene_axes `{ax_id}` 的 facing_lock 必须为非空字典 {{\"char_key\": [\"left\"]}}，严禁写中文字符串！")
            continue
        if f_sid not in shot_idx or t_sid not in shot_idx or shot_idx[f_sid] > shot_idx[t_sid]:
            errors.append(f"[轴线区间错误] scene_axes `{ax_id}` 区间 `{f_sid}..{t_sid}` 不存在或倒置")
            continue
        for k in range(shot_idx[f_sid], shot_idx[t_sid] + 1):
            sc = scenes[k]
            subj = sc.get("subject", "")
            if subj in rules and sc.get("composition_type") not in ("pov", "three_shot", "two_shot") and sc.get("facing") != "back":
                allowed = set(rules[subj])
                if sc.get("facing") not in allowed:
                    errors.append(f"[180°越轴] [{shot_ids[k]}] 位于轴线场 `{ax_id}`，{subj} 朝向 `{sc.get('facing')}` 违反锁定 {sorted(allowed)}")

    # State Ledger 区间精确闭环（边界强校验 + 按 subject 精准核验）
    for st in cfg.get("state_ledger", []):
        st_id, f_sid, t_sid = st.get("id", ""), st.get("from_shot", ""), st.get("to_shot", "")
        if f_sid not in shot_idx or t_sid not in shot_idx or shot_idx[f_sid] > shot_idx[t_sid]:
            errors.append(f"[状态账本区间错误] state_ledger `{st_id}` 区间 `{f_sid}..{t_sid}` 不存在或倒置")
            continue
        lo, hi = shot_idx[f_sid], shot_idx[t_sid]
        owner = str(st.get("subject", "")).strip()
        for k, sc in enumerate(scenes):
            applies = (not owner or owner in ("all", "scene") or sc.get("subject") == owner
                       or sc.get("composition_type") in ("two_shot", "three_shot", "ots"))
            has_st = st_id in sc.get("states_active", [])
            if lo <= k <= hi and applies and not has_st:
                errors.append(f"[{shot_ids[k]}] 位于状态 `{st_id}` ({f_sid}..{t_sid}) 内但未声明")
            elif (k < lo or k > hi) and has_st:
                errors.append(f"[{shot_ids[k]}] 状态 `{st_id}` 溢出区间 ({f_sid}..{t_sid})，防穿帮")
    return errors, warns


def _check_ast_dup_keys(py_path: Path) -> list[str]:
    errs = []
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            seen: dict[object, int] = {}
            for k in node.keys:
                if isinstance(k, ast.Constant):
                    val = k.value
                    if val in seen:
                        errs.append(f"[AST重复键] {py_path.name}:{k.lineno} 字典键 `{val}` 重复定义（首次在第 {seen[val]} 行，会静默覆盖！）")
                    else:
                        seen[val] = k.lineno
    return errs


def check_gate15(cfg: dict, work_root: Path, qwen_script: Path | None = None) -> tuple[list[str], list[str]]:
    errors, warns = [], []
    py_path = qwen_script or (Path(__file__).resolve().parent / "cloud_batch_qwen21.py")
    if not py_path.exists():
        return [f"缺失生图脚本：{py_path}"], warns

    errors.extend(_check_ast_dup_keys(py_path))

    spec = importlib.util.spec_from_file_location("_qwen_mod", py_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    bible = load_bible(cfg, work_root)
    env_zones = bible.get("env_zones", {})
    assets_map = bible.get("assets", {})
    chars_map = bible.get("characters", {})
    props_map = bible.get("props", {})
    char_asset_keys = {c.get("asset_key", "") for c in chars_map.values() if c.get("asset_key")}
    prop_asset_keys = set(props_map.keys())
    pending_assets = set(bible.get("pending_assets", []))
    asset_dirs = [d for d in (work_root / "assets", work_root.parent / "assets") if d.exists()]
    sel_params = len(inspect.signature(mod.select_refs).parameters)
    bld_params = len(inspect.signature(mod.build_prompt).parameters)

    scenes = cfg.get("scenes", [])
    prompts_by_subj: dict[str, list[tuple[str, str]]] = defaultdict(list)
    angle_kw = re.compile(r"(俯拍|仰拍|顶拍|贴地|90度|正侧|过肩|背影|荷式|微距|全景|中景|中近景|特写|极近|半身|平视|空镜)")
    neg_kf_re = re.compile(r"(严禁|绝不|绝无|无文字)")
    text_cue_re = re.compile(r"(300|退宗契|“[^”]{1,12}”|\"[^\"]{1,12}\")")
    portrait_boilerplate_re = re.compile(r"(画面单一主体清晰独立入画|五官服饰独立清晰|仅取参考图外貌服饰)")
    rot_magic_re = re.compile(r"(反向旋转|旋转\s*\d+\s*度|横转\s*\d+\s*度)")
    static_proc_re = re.compile(r"(半蹲起身|起身|滑出|翻飞|扑向|拎停|拈出|正欲)")
    back_face_re = re.compile(r"(面颊|五官|眉眼|眼眸|红唇)")
    gaze_cue_re = re.compile(r"(低头垂眸|垂眸|抬眸|冷眸|侧目|惊目|含笑望|微仰望|望向|直望|直锁|冷锁|俯视|仰望|斜睨|凝视|凝望|看向|盯|冷视|目视|低锁|偏头|侧颜|侧脸|视线|目光)")
    spatial_cue_re = re.compile(r"(画左|画右|左侧|右侧|前景|后景|左前|右前|左方|右方|相对|相向|对面|面对面)")
    has_any_kf_prompt = any(str(x.get("kf_prompt", "")).strip() for x in scenes)
    if not has_any_kf_prompt:
        warns.append("[Stage4] 当前尚未运行 Hat 3A-KF 专职首帧写词（kf_prompt 为空），建议先运行 wf_stage4_kf_prompts.py")

    pending_hit: set[str] = set()
    for s in scenes:
        sid = s["shot"]
        eng = str(s.get("kf_engine", "") or "qwen21").lower().strip()
        if sel_params >= 3:
            refs = mod.select_refs(s, bible, engine=eng)
        elif sel_params >= 2:
            refs = mod.select_refs(s, bible)
        else:
            refs = mod.select_refs(s)
        if bld_params >= 4:
            p = mod.build_prompt(s, refs, bible, engine=eng)
        elif bld_params >= 3:
            p = mod.build_prompt(s, refs, bible)
        else:
            p = mod.build_prompt(s, refs)
        prompts_by_subj[s.get("subject", "")].append((sid, p))

        # 1. 空参考图硬拦截 + 引擎参考图上限（Qwen<=3 / Seedream<=5 防注意力稀释）+ 禁带人 kf_anchor
        if not refs:
            errors.append(f"[{sid}] 参考图 refs 为空（防无参考图裸绘漂移）")
        max_refs = 5 if eng == "seedream55" else 3
        if len(refs) > max_refs:
            errors.append(f"[{sid}] 引擎 `{eng}` 参考图超限：{len(refs)} > {max_refs}（refs={refs}）")

        # 2. 参考图物理文件存在性核验 + 严禁带活人 kf_anchor 污染 VAE reference_latents
        for rk in refs:
            if rk.startswith("kf_anchor:"):
                errors.append(f"[{sid}] 禁止使用带人物同场锚点 `{rk}` 作为 <image1>（必致鬼影串色与透视死锁，须用纯无人空景底图）")
                continue
            fname = assets_map.get(rk)
            if not fname:
                errors.append(f"[{sid}] 参考图键 `{rk}` 未在 series_bible.assets 中注册")
            elif asset_dirs and not any((d / fname).exists() for d in asset_dirs):
                if rk in pending_assets:
                    pending_hit.add(f"{rk}({fname})")
                else:
                    errors.append(f"[{sid}] 参考图物理文件缺失：`{rk}` -> `{fname}`")

        # 3. 多人同框（two_shot/three_shot）与道具主镜（prop_*）必绑参考图硬校验（OTS 保持豁免）
        cp = str(s.get("composition_type", ""))
        subj = str(s.get("subject", ""))
        if cp in ("two_shot", "three_shot"):
            scan_c = f"{s.get('start_state', '')} {s.get('fg_element', '')} {s.get('action_beat', '')} {s.get('physical_action', '')} {s.get('end_state', '')}"
            mentioned_keys = {
                cv["asset_key"] for ck, cv in chars_map.items()
                if cv.get("asset_key") and (ck == subj or (cv.get("name_cn") and cv["name_cn"] in scan_c))
            }
            bound_char_keys = [r for r in refs if r in char_asset_keys]
            need_c = min(3 if cp == "three_shot" else 2, len(mentioned_keys))
            if need_c >= 2 and len(bound_char_keys) < need_c:
                errors.append(f"[{sid}] `{cp}` 镜漏绑同框角色参考图（期望≥{need_c}人，实际={bound_char_keys}，refs={refs}）")
        if subj.startswith("prop_") and not any(r in prop_asset_keys for r in refs):
            errors.append(f"[{sid}] 道具主镜 `{subj}` 未绑定任何道具参考图（refs={refs}）")

        if has_any_kf_prompt:
            if not str(s.get("kf_prompt", "")).strip():
                errors.append(f"[{sid}] 缺失专职首帧摄影词 `kf_prompt`（请先经 wf_stage4_kf_prompts.py 补齐）")
            max_chars = 165 if eng == "seedream55" else 130
            if len(p) > max_chars:
                errors.append(f"[{sid}] 首帧 Prompt 过长（{len(p)}字 > {max_chars}字上限，易致 Qwen3-VL 指令过载丢细节）")
        if m_bp := portrait_boilerplate_re.search(p):
            errors.append(f"[{sid}] 命中立绘/防呆冗余套话 `{m_bp.group(0)}`")
        if m_rot := rot_magic_re.search(p):
            errors.append(f"[{sid}] 禁止文字玄学旋转 `{m_rot.group(0)}`（须通过正确角度的无人空景底图控制背景，不靠文字硬转）")
        if has_any_kf_prompt and (m_sp := static_proc_re.search(p)):
            errors.append(f"[{sid}] 第 0 帧静态首帧含连续过程词 `{m_sp.group(0)}`（须改为静态定格瞬间）")
        fc_low = str(s.get("facing", "")).lower().strip()
        ey_low = str(s.get("eyeline_target", "")).lower().strip()
        if cp not in ("two_shot", "three_shot") and (fc_low == "back" or ey_low == "away_back"):
            if m_bf := back_face_re.search(p):
                errors.append(f"[{sid}] 纯背影镜 (`facing={fc_low}/eyeline={ey_low}`) 不可提及 `{m_bf.group(0)}`（防背影回头露脸）")
        if (
            not subj.startswith("prop_")
            and cp not in ("pov", "silhouette", "insert_macro")
            and fc_low != "back"
            and ey_low not in ("direct_camera", "away_back")
            and s.get("shot_size") != "ECU"
        ):
            if not gaze_cue_re.search(p):
                errors.append(f"[{sid}] 非直视镜头镜缺失显式转头/视线落点描写（eyeline=`{ey_low}`，防默认直视镜头）")
        if cp in ("two_shot", "three_shot"):
            if not spatial_cue_re.search(p):
                errors.append(f"[{sid}] `{cp}` 多人镜缺失明确左右/前后空间站位描写（防并排朝镜头站立）")
            if (
                has_any_kf_prompt
                and fc_low != "back"
                and ey_low != "away_back"
                and s.get("camera_height_angle") != "ground_level"
                and "背影" not in p
                and len([r for r in refs if r in char_asset_keys]) >= 2
            ):
                g_hits = re.findall(r"(低头垂眸盯|抬眸望向|冷眸俯视|侧目直锁|含笑望向|微仰望向|惊目直望|冷眸斜睨|冷眸直锁|望向|直望|直锁|冷锁|俯视|仰望|斜睨|凝视|凝望|看向|盯)", p)
                if len(g_hits) < 2:
                    errors.append(f"[{sid}] `{cp}` 多人露脸镜仅检出 {len(g_hits)} 处视线落点（须为每位露脸角色各自写明视线）")

        if not angle_kw.search(p[:45]):
            errors.append(f"[{sid}] 生图 Prompt 前 45 字缺失机位/景别锚点")
        if s.get("eyeline_target") != "direct_camera" and "直视镜头" in p:
            errors.append(f"[{sid}] 非 direct_camera 镜却在 Prompt 中硬写 `直视镜头`")
        if "。。" in p:
            errors.append(f"[{sid}] 生图 Prompt 含连续双句号 `。。`")
        if "无文字" in p and (text_cue_re.search(p) or any(r in ("DUCK_PAPER", "EXIT_CONTRACT") for r in refs)):
            errors.append(f"[{sid}] 含字道具/画面要求与尾缀 `无文字` 正面冲突")
        if m_neg := neg_kf_re.search(p):
            errors.append(f"[{sid}] 生图正向 Prompt 含负向/粉红大象禁用词 `{m_neg.group(0)}`")

        ez = env_zones.get(s.get("env_zone", ""), {})
        if ez.get("is_indoor"):
            for bw in ez.get("banned_outdoor_words", []):
                if bw and bw in p:
                    errors.append(f"[{sid}] 室内区 `{s.get('env_zone')}` 混入露天词 `{bw}`")
            b_pre = tuple(ez.get("banned_outdoor_asset_prefixes", []))
            if b_pre and any(r.startswith(b_pre) for r in refs):
                errors.append(f"[{sid}] 室内区 `{s.get('env_zone')}` 误挂露天底图 {refs}（防蓝天投毒！）")
        # 严格校验 <imageN> 标签与 refs 100% 一一对应（零悬空参考图、零越界标签）
        expected_tags = {f"<image{k+1}>" for k in range(len(refs))}
        used_tags = set(re.findall(r"<image\d+>", p))
        if used_tags != expected_tags:
            errors.append(f"[{sid}] 参考图标签不一致：refs={refs} 期望={sorted(expected_tags)} 实际={sorted(used_tags)}")

    if pending_hit:
        warns.append(f"[PENDING_ASSET] 以下新登记空景底图待从即梦生成并拉回 assets/ 后方可开跑 GPU：{sorted(pending_hit)}")

    # 同角色提示词模板稀释率 & 4-gram Jaccard 雷同聚类
    for subj, items in prompts_by_subj.items():
        if subj.startswith("prop_") or len(items) < 5:
            continue
        gram_sets = [(sid, {p[i:i+4] for i in range(max(0, len(p) - 3))}) for sid, p in items]
        gram_freq = Counter(g for _, gs in gram_sets for g in gs)
        common_thresh = max(3, int(len(items) * 0.6))
        uniq_ratios = [sum(1 for g in gs if gram_freq[g] < common_thresh) / max(1, len(gs)) for _, gs in gram_sets]
        avg_uniq = sum(uniq_ratios) / len(uniq_ratios)
        if avg_uniq < 0.38:
            errors.append(f"[模板严重稀释] 角色 `{subj}` 平均有效差异词占比仅 {avg_uniq*100:.1f}%（硬红线 ≥38%）")

        high_sim_shots = set()
        for a in range(len(gram_sets)):
            for b in range(a + 1, len(gram_sets)):
                sa, ga = gram_sets[a]
                sb, gb = gram_sets[b]
                jac = len(ga & gb) / max(1, len(ga | gb))
                if jac > 0.72:
                    high_sim_shots.update([sa, sb])
        if len(high_sim_shots) >= 4:
            errors.append(f"[Prompt雷同簇] 角色 `{subj}` 存在 {len(high_sim_shots)} 镜两两相似度 >72%：{sorted(high_sim_shots)[:8]}")

    # 金丝雀分层抽样检查（数据驱动：优先读 storyboard.json 的 kf_canary_shots 与 series_bible.lead_character）
    canaries = list(cfg.get("kf_canary_shots") or getattr(mod, "CANARY_SHOTS", []))
    custom_keys = set(getattr(mod, "CUSTOM_SHOTS", {}).keys()) | {
        s["shot"] for s in scenes if str(s.get("kf_prompt_override", "")).strip()
    }
    s_map = {s["shot"]: s for s in scenes}
    lead_char = bible.get("lead_character")
    if not lead_char:
        char_counts = Counter(s.get("subject", "") for s in scenes if s.get("subject") and not str(s.get("subject")).startswith("prop_"))
        lead_char = char_counts.most_common(1)[0][0] if char_counts else ""
    if lead_char:
        lead_shots = [s["shot"] for s in scenes if s.get("subject") == lead_char]
        lead_can = [c for c in canaries if s_map.get(c, {}).get("subject") == lead_char]
        min_need = min(2, len(lead_shots))
        if len(lead_can) < min_need:
            errors.append(f"[金丝雀偏差] kf_canary_shots 覆盖主角 `{lead_char}` 不足 {min_need} 镜（当前 {lead_can}）")
        generic_lead = [sid for sid in lead_shots if sid not in custom_keys]
        if generic_lead and not any(c in generic_lead for c in canaries):
            errors.append(f"[金丝雀幸存者偏差] 存在通用模板主角 `{lead_char}` 镜，但 kf_canary_shots 全部选了特写覆写镜（须抽检 ≥1 镜通用模板）")
    return errors, warns


def _dhash64(img_path: Path) -> int:
    from PIL import Image
    im = Image.open(img_path).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    px = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
    bits = 0
    for r in range(8):
        row = px[r * 9:(r + 1) * 9]
        for c in range(8):
            bits = (bits << 1) | (1 if row[c] > row[c + 1] else 0)
    return bits


def check_gate2(cfg: dict, work_root: Path) -> tuple[list[str], list[str]]:
    errors, warns = [], []
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import kf_qc

    bible = load_bible(cfg, work_root)
    scenes = cfg.get("scenes", [])
    hashes_by_subj: dict[str, list[tuple[str, int]]] = defaultdict(list)
    qc_results: dict[str, dict] = {}

    for s in scenes:
        sid = s["shot"]
        imgs = s.get("ref_images", [])
        if not imgs:
            errors.append(f"[{sid}] 缺失 ref_images 首帧路径")
            continue
        p = resolve_path(work_root, imgs[0])
        subj = str(s.get("subject", ""))
        prev_h = [h for _, h in hashes_by_subj[subj]] if (subj and not subj.startswith("prop_")) else None
        r = kf_qc.score_keyframe(p, s, bible, prev_h)
        tier, _ = kf_qc.classify_kf_tier(s)
        r["tier"] = tier
        qc_results[sid] = r
        for e in r["hard_fails"]:
            errors.append(f"[{sid}] {e}")
        for w in r["warns"]:
            warns.append(f"[{sid}] {w}")
        if r["dhash"] and subj and not subj.startswith("prop_"):
            hashes_by_subj[subj].append((sid, r["dhash"]))

    for subj, items in hashes_by_subj.items():
        if len(items) < 4:
            continue
        dup_shots = set()
        for a in range(len(items)):
            for b in range(a + 1, len(items)):
                sa, ha = items[a]
                sb, hb = items[b]
                dist = (ha ^ hb).bit_count()
                if dist <= 10:
                    dup_shots.update([sa, sb])
        if len(dup_shots) >= 4:
            errors.append(f"[首帧视觉雷同簇] 角色 `{subj}` 检出 {len(dup_shots)} 张高度雷同首帧（dHash≤10）：{sorted(dup_shots)}")

    if qc_results:
        kf_qc.write_qc_reports(qc_results, work_root / "animatic")
    return errors, warns


def _extract_visual_body(prompt: str) -> str:
    """提取 H3 官方结构化提示词的画面动作正文区（detailed_description / integrated_multimodal_description），避免官方模板固定措辞误触否定词。"""
    m = re.search(
        r"(?:detailed_description|integrated_multimodal_description)\s*:\s*(.*?)(?:\n\s*overall_soundscape\s*:|\Z)",
        prompt, re.I | re.S,
    )
    return m.group(1) if m else prompt


def check_gate3(cfg: dict, work_root: Path, act_filter: str | None = None) -> tuple[list[str], list[str]]:
    errors, warns = [], []
    scenes = cfg.get("scenes", [])
    if act_filter:
        scenes = [s for s in scenes if str(s.get("act", "")).strip() == act_filter]
        if not scenes:
            return [f"Gate 3 指定幕次 `{act_filter}` 未匹配到任何镜头"], warns
    fps = float(cfg.get("fps", 24))
    push_streak = 0
    prev_push_speed = ""

    style_lock = str(cfg.get("style_lock", "2.5D Chinese donghua animation")).strip()
    is_3d_style = "3d cg" in style_lock.lower()

    for i, s in enumerate(scenes):
        sid = s.get("shot", f"#{i+1}")
        prompt = str(s.get("prompt", "")).strip()
        if not prompt:
            errors.append(f"[{sid}] prompt 为空")
            continue

        amode = str(s.get("audio_mode", "")).lower().strip()
        v_eng = str(s.get("video_engine", "")).lower().strip() or ("ref2va" if amode in ("h3_speak", "inner_vo") else "fl2va")
        vis_body = _extract_visual_body(prompt)

        if style_lock not in prompt:
            errors.append(f"[{sid}] prompt 缺失画风硬锁 `{style_lock}`")
        if is_3d_style and (m_st := re.search(r"\b(2\.5D|cel[- ]?shaded|2D[- ]?animated)\b", prompt, re.I)):
            errors.append(f"[{sid}] 3D CG 项目禁止混入 2D 冲突画风词 `{m_st.group(0)}`（违反 MiniMax H3 规范铁律2）")
        if m := BANNED_REALISM.search(prompt):
            errors.append(f"[{sid}] 命中真人漂移黑名单词 `{m.group(0)}`")
        if m := BANNED_NEG.search(vis_body):
            errors.append(f"[{sid}] 画面动作正文命中 CFG=1 否定词 `{m.group(0)}`")
        if m := BANNED_WEAK_VOICE.search(vis_body):
            errors.append(f"[{sid}] 命中弱气声哑卡词 `{m.group(0)}`")
        if m := BANNED_BOILERPLATE.search(prompt):
            errors.append(f"[{sid}] 命中禁用时间戳/工程八股 `{m.group(0)}`")
        if m := BANNED_DRIFT_CAMERA.search(prompt):
            errors.append(f"[{sid}] 命中已知漂移运镜写法 `{m.group(0)}`（请改用标准电影运镜如 `pulls out` / `pushes in` / `trucks` / `arcs`）")
        if m := re.search(r"\bpause\s+mid[- ]?blink\b", vis_body, re.I):
            errors.append(f"[{sid}] 命中高危翻白眼伪微动词 `{m.group(0)}`")

        if v_eng == "seedance25_m2v":
            # 10% 极限大动态逃生舱（即梦 Seedance 2.5）：免除 H3 双轨模板与 17k+5 帧网格硬拦
            continue

        eng_words = ENG_WORD_RE.findall(prompt)
        max_w = 450 if v_eng == "ref2va" else 260
        if len(eng_words) > max_w:
            errors.append(f"[{sid}] 英文提示词 {len(eng_words)} 词超限（{v_eng} 上限 ≤{max_w} 词）")

        # v10.4 自研 MiniMax H3 双轨四模结构硬门禁（h3_speak 与 inner_vo 均原生走 Ref2VA 绑定 <Audio 1>）
        if amode in ("h3_speak", "inner_vo") and v_eng != "ref2va":
            errors.append(f"[{sid}] `{amode}` 原生语音/心声镜必须走 `ref2va` 轨（FL2VA 无参考音频口）")
        if amode in ("lcut_cover", "sfx") and v_eng == "ref2va" and not str(s.get("ref2va_reason", "")).strip():
            warns.append(f"[{sid}] 纯无声/垫镜 `{amode}` 走 ref2va 轨且未填 ref2va_reason（建议切 `fl2va` 锁死第0帧省算力）")

        f_role = str(s.get("frame_role", "first")).lower().strip()
        if v_eng == "ref2va":
            for sec in ("subject_definitions:", "summary:", "retention_analysis:", "detailed_description:", "overall_soundscape:", "non_diegetic_music:"):
                if sec not in prompt:
                    errors.append(f"[{sid}] Ref2VA 缺失官方 6 段必需字段 `{sec}`")
            if "<Picture 1>" not in prompt or "<Subject 1>" not in prompt:
                errors.append(f"[{sid}] Ref2VA 缺失官方参考标签 `<Picture 1>` 或 `<Subject 1>`")
            if "The shot begins from <Picture 1>" not in vis_body:
                errors.append(f"[{sid}] Ref2VA detailed_description 缺失官方开场锚定 `The shot begins from <Picture 1>`（铁律6）")
            if s.get("composition_type") in ("two_shot", "three_shot") and "<Subject 2>" not in prompt:
                errors.append(f"[{sid}] Ref2VA 多人同框镜 (`{s.get('composition_type')}`) 缺失 `<Subject 2>` 定义（防非说话人串嘴漂移，铁律6）")
            if not re.search(r"non_diegetic_music:\s*N/A\b", prompt):
                errors.append(f"[{sid}] Ref2VA 未锁死 `non_diegetic_music: N/A`（必诱发古风 BGM 污染音轨！）")
        elif v_eng == "fl2va":
            if f_role == "last":
                if not re.match(r"^How the reference pictures align with the target video — <Picture 1> \(from \[Shot 1\]\) aligns with the \d+\.\d{2}-second mark of the target video\.", prompt):
                    errors.append(f"[{sid}] L2VA 尾帧镜开头缺失官方尾帧对齐首行 `How the reference pictures align with the target video — <Picture 1> (from [Shot 1]) aligns with the S.SS-second mark of the target video.`")
            elif s.get("last_frame_image"):
                if not prompt.startswith("How the reference pictures align with the target video — Picture 1"):
                    errors.append(f"[{sid}] 双帧 FL2VA 开头缺失官方双帧对齐首行")
            else:
                if not prompt.startswith("For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced."):
                    errors.append(f"[{sid}] I2VA/FL2VA 开头缺失官方首帧对齐首行 `For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.`")
            if ", Beginning from <Picture 1>" in vis_body:
                errors.append(f"[{sid}] FL2VA 命中非法单句逗号串烧 `, Beginning from <Picture 1>`（须改用完整英文时序散文，铁律4）")
            sent_cnt = len(re.findall(r"(?<!\d)\.(?!\d)|[!?]", vis_body))
            if sent_cnt < 3:
                errors.append(f"[{sid}] FL2VA 正文完整句数不足 3 句（当前仅 {sent_cnt} 句，禁止单句逗号堆砌，铁律4）")
            for sec in ("integrated_multimodal_description:", "overall_soundscape:", "non_diegetic_music:"):
                if sec not in prompt:
                    errors.append(f"[{sid}] I2VA/FL2VA 缺失官方 3 段必需字段 `{sec}`")
            if not re.search(r"non_diegetic_music:\s*N/A\b", prompt):
                errors.append(f"[{sid}] I2VA/FL2VA 未锁死 `non_diegetic_music: N/A`")
            if "<Audio 1>" in prompt or "<d>" in prompt:
                errors.append(f"[{sid}] FL2VA 无声/心声轨 prompt 不可含 `<Audio 1>` 或 `<d>` 对白标签")

        # 运镜一致性与物理红线：兼容 v2.0 完整电影运镜库与历史 slow_* 命名 + 禁 dutch_15 + track_side
        cm = str(s.get("camera_move", "static")).lower().strip()
        if s.get("camera_height_angle") == "dutch_15" and cm == "track_side":
            errors.append(f"[{sid}] 禁止 `dutch_15` 叠加 `track_side`（斜角横移必撕裂建筑透视）")
        cam_expect = {
            "static": (r"\b(holds a static (?:shot|frame)|static (?:shot|frame))\b", "holds a static shot / static frame"),
            "push_in": (r"\b(push(?:es|ing)?\s+in|push[- ]?in|dolly[- ]?in|zoom(?:s|ing)?[- ]?in)\b", "pushes in / push-in"),
            "fast_push_in": (r"\b(push(?:es|ing)?\s+in|push[- ]?in|dolly[- ]?in|zoom(?:s|ing)?[- ]?in)\b", "rapidly pushes in / rapid zoom-in"),
            "slow_push_in": (r"\b(push(?:es|ing)?\s+in|push[- ]?in|dolly[- ]?in|zoom(?:s|ing)?[- ]?in)\b", "pushes in"),
            "pull_out": (r"\b(pull(?:s|ing)?\s+out|pull[- ]?out|dolly[- ]?out|zoom(?:s|ing)?[- ]?out)\b", "pulls out"),
            "slow_pull_out": (r"\b(pull(?:s|ing)?\s+out|pull[- ]?out|dolly[- ]?out|zoom(?:s|ing)?[- ]?out)\b", "pulls out"),
            "pan_left": (r"\bpans?\s+left\b", "pans left"),
            "pan_right": (r"\bpans?\s+right\b", "pans right"),
            "truck_left": (r"\b(trucks?|tracks?)\s+left\b", "trucks left"),
            "truck_right": (r"\b(trucks?|tracks?)\s+right\b", "trucks right"),
            "tilt_up": (r"\btilts?\s+up\b", "tilts up"),
            "tilt_down": (r"\btilts?\s+down\b", "tilts down"),
            "pedestal_up": (r"\b(pedestals?|rises?|booms?)\s+up\b", "pedestals up"),
            "pedestal_down": (r"\b(pedestals?|lowers?|booms?)\s+down\b", "pedestals down"),
            "arc_left": (r"\b(arcs?|circles?)\s+left\b", "arcs left"),
            "arc_right": (r"\b(arcs?|circles?)\s+right\b", "arcs right"),
            "track_side": (r"\b(tracks?|trucks?)\s+(?:right|left)\b", "tracks right/left"),
            "handheld_tense": (r"\b(handheld|shakes?\s+slightly)\b", "handheld"),
            "handheld_micro": (r"\b(handheld|shakes?\s+slightly)\b", "handheld / shakes slightly"),
        }
        if cm in cam_expect:
            pat, hint = cam_expect[cm]
            if not re.search(pat, vis_body, re.I):
                errors.append(f"[{sid}] camera_move=`{cm}` 但正文缺失对应运镜描写 `{hint}`")

        # 铁律 8：纯背影镜严禁提嘴唇/睫毛（防人物诡异回头）
        if str(s.get("facing", "")).lower() == "back" and (m_bk := re.search(r"\b(lips|mouth|eyelashes)\b", vis_body, re.I)):
            errors.append(f"[{sid}] 纯背影镜 (`facing=back`) 严禁提及 `{m_bk.group(0)}`（必诱发人物诡异回头，铁律8）")

        frames = int(s.get("length_frames", 0))
        if frames < 56 or frames > 175 or frames % 17 != 5:
            errors.append(f"[{sid}] 帧数 {frames} 非法（须满足 56..175 且 n%17==5）")
        vid_dur = frames / fps if frames else 0.0

        imgs = s.get("ref_images", [])
        cuts = s.get("cuts", []) or []
        if cuts:
            if v_eng != "ref2va":
                errors.append(f"[{sid}] 单节点多镜头打包 (`cuts`) 必须走 `ref2va` 轨（I2VA/FL2VA 缺双图编码能力）")
            if len(imgs) < len(cuts) + 1:
                errors.append(f"[{sid}] 多镜头打包声明了 {len(cuts)} 个切点，但 ref_images 仅 {len(imgs)} 张（需 ≥{len(cuts)+1} 张）")
            if "<Picture 2>" not in prompt or "<scenetrans>" not in prompt:
                errors.append(f"[{sid}] 多镜头 L-cut 必须显式包含 `<Picture 2>` 与 `<scenetrans>` 标签")
        elif len(imgs) != 1 and s.get("track", 1) != 2:
            errors.append(f"[{sid}] H3 单镜须严格 1 张首帧图，当前 {len(imgs)} 张")
        for r in imgs:
            if not resolve_path(work_root, r).exists():
                errors.append(f"[{sid}] 缺失首帧文件：{r}")
        if s.get("same_frame_lock") and (m_pe := re.search(r"\b(sword|blade|right hand|left hand|fingers|palm|fist)\b", vis_body, re.I)):
            warns.append(f"[{sid}] 已启用 same_frame_lock 同图双帧锁，建议删去粉红大象局部词 `{m_pe.group(0)}` 防诱发多余微动")

        auds = s.get("ref_audios", [])
        dialogue = str(s.get("dialogue", "")).strip()
        spk = str(s.get("speaker", "")).lower()
        emo = str(s.get("emotion", "")).lower()
        tts_dur = float(s.get("tts_dur", 0) or 0)

        if len(auds) > 1:
            errors.append(f"[{sid}] H3 单镜最多挂载 1 条参考音，当前 {len(auds)} 条")

        if amode in ("h3_speak", "inner_vo"):
            if frames < 107:
                errors.append(f"[{sid}] `{amode}` 原生语音/心声镜帧长 {frames}f 过短（须 ≥107f，主力 ≥124f 贴近官方训练甜区，铁律3）")
            if len(auds) != 1:
                errors.append(f"[{sid}] `{amode}` 必须挂载 1 条同角色黄金参考音（防跨镜换嗓）")
            if "<Audio 1>" not in prompt or prompt.count("<Audio 1>") < 3:
                errors.append(f"[{sid}] `{amode}` 必须在 subject_definitions / retention_analysis / detailed_description 三处显式绑定 `<Audio 1>`（当前出现 {prompt.count('<Audio 1>')} 次）")
            if "(S1)" not in prompt:
                errors.append(f"[{sid}] `{amode}` 缺失官方说话人/声纹编号 `(S1)`（须与 `<Audio 1>` 对齐防丢声纹）")
            if not re.search(r"<d>\[Chinese\]\s*.+?</d>", prompt, re.S):
                errors.append(f"[{sid}] `{amode}` 台词/内心独白必须使用官方 `<d>[Chinese] ...</d>` 包裹（严禁用双引号代替！）")
            else:
                # 铁律 7：官方 ref-en.txt:274 标点洁净 + 终结标点 + 汉字 100% 逐字保真
                d_all_cn = []
                for dm in re.finditer(r"<d>\[Chinese\]\s*(.+?)</d>", prompt, re.S):
                    d_inner = dm.group(1).strip()
                    if d_inner and d_inner[-1] not in ("。", "！", "？", ".", "!", "?"):
                        errors.append(f"[{sid}] `<d>` 对白/心声末尾为非法标点 `{d_inner[-1]}`（官方要求必须以 。！？.!? 收尾防幻觉续词）")
                    if m_badp := re.search(r"(……|\.\.\.|——|--|？！|\?!|！！|\?\?|~~)", d_inner):
                        errors.append(f"[{sid}] `<d>` 对白/心声含非法装饰/复合标点 `{m_badp.group(0)}`（违反铁律7，须清洗为标准标点）")
                    d_all_cn.append("".join(re.findall(r"[\u4e00-\u9fff]+", d_inner)))
                if dialogue:
                    exp_cn = "".join(re.findall(r"[\u4e00-\u9fff]+", dialogue))
                    got_cn = "".join(d_all_cn)
                    if exp_cn and exp_cn != got_cn:
                        errors.append(f"[{sid}] `<d>` 内汉字 `{got_cn}` 与分镜原台词/心声 `{exp_cn}` 不一致（违反铁律7 逐字保真）")
            # P0-1 硬拦截：禁止批量拼接出 `<Subject 1> (S1) low-angle/cinematic/close-up...` 病句
            if m_st := re.search(r"<Subject\s+\d+>\s*\(S\d+\)\s+(?:cinematic|low-angle|high-angle|medium|close-up|dutch-angle|wide|side|extreme|over-the-shoulder|full)\b", vis_body, re.I):
                errors.append(f"[{sid}] 命中 Ref2VA 病句拼接 `{m_st.group(0)}`（须先交代景别，再以 `<Subject 1> (S1)` 作主语写动词）")
            if tts_dur > 0 and vid_dur and tts_dur > vid_dur - 0.75:
                errors.append(f"[{sid}] 实测语音 {tts_dur:.2f}s 超出视频安全窗口（须 ≤{vid_dur-0.75:.2f}s，保起势与收口）")
            elif tts_dur <= 0 and vid_dur and dialogue:
                est_sec = len("".join(re.findall(r"[\u4e00-\u9fff]+", dialogue))) / 3.8
                if est_sec > vid_dur - 0.55:
                    errors.append(f"[{sid}] 按汉字估算语音 {est_sec:.2f}s 逼近/超出视频帧长 {vid_dur:.2f}s（须升档 length_frames 防截断）")
            if re.search(r"[【】（）]", prompt):
                errors.append(f"[{sid}] H3 prompt 残留中文批注符号【】/（）")
            if amode == "inner_vo":
                # v10.4：思考内心独白直接由 H3 输出 voiceover，但画面可见人物必须保持闭唇！
                if not re.search(r"\b(inner\s+monologue|voiceover|voice-over|inner\s+voice|inner\s+thought|off-screen\s+thought)\b", prompt, re.I):
                    errors.append(f"[{sid}] inner_vo 原生内心独白镜须显式写明 `inner monologue` / `voiceover`（防 H3 当成画内开口对白）")
                is_face_visible = (
                    not str(s.get("subject", "")).startswith("prop_")
                    and str(s.get("facing", "")).lower() != "back"
                    and s.get("composition_type") not in ("silhouette", "insert_macro")
                    and not s.get("mouth_open_keyframe", False)
                )
                if is_face_visible and not CLOSED_LIPS_RE.search(vis_body):
                    errors.append(f"[{sid}] 可见人脸 inner_vo 镜缺失闭唇描写（如 `keeps her lips closed` 或 `lips remain completely closed`）")
        else:
            if auds:
                errors.append(f"[{sid}] 无声/L-cut 镜头 ({amode}) 严禁挂载参考音")
            if amode == "lcut_cover":
                is_face_visible = (
                    not str(s.get("subject", "")).startswith("prop_")
                    and str(s.get("facing", "")).lower() != "back"
                    and s.get("composition_type") not in ("insert_macro", "silhouette")
                    and not s.get("mouth_open_keyframe", False)
                )
                if is_face_visible and not CLOSED_LIPS_RE.search(vis_body):
                    errors.append(f"[{sid}] 可见人脸 lcut_cover 镜缺失闭唇描写（防串嘴，如 `keeps his lips closed`）")

        for r in auds:
            ap = resolve_path(work_root, r)
            if not ap.exists():
                errors.append(f"[{sid}] 缺失参考音频：{r}")
            else:
                dur = probe_audio_dur(ap)
                if dur < 2.0 or dur > 15.0:
                    errors.append(f"[{sid}] 参考音 {dur:.2f}s 超出 H3 官方规范区间（须 2.0s–15.0s，最佳 3.0s–6.0s）")
                elif dur < 2.8:
                    warns.append(f"[{sid}] 参考音 {dur:.2f}s 偏短（官方最佳 3.0s–6.0s 饱满干声）")
                low_name = ap.name.lower()
                if spk and spk not in low_name:
                    warns.append(f"[{sid}] 参考音 `{ap.name}` 未含说话人前缀 `{spk}`，请核对命名规范 `{spk}_{emo}.wav`")
                if any(k in low_name for k in ("calm", "neutral")) and emo and emo not in ("calm", "neutral", "cold"):
                    errors.append(f"[{sid}] 情绪 `{emo}` 误挂平静原声 `{ap.name}`")

        if s.get("type") in ("dialogue_standoff", "reaction") and s.get("standing_firm") is True:
            if not FIRM_ANCHOR.search(vis_body):
                errors.append(f"[{sid}] 显式标定 standing_firm=true 镜缺失下盘锚定词（standing firmly / kneeling）")
            if m := WALK_TRAP.search(vis_body):
                errors.append(f"[{sid}] 显式标定 standing_firm=true 镜命中散步词 `{m.group(0)}`")

        is_push = bool(PUSH_IN_RE.search(vis_body))
        if is_push:
            p_speed = "fast" if ("fast" in cm or re.search(r"\b(fast|rapid(?:ly)?|quick(?:ly)?)\b", vis_body, re.I)) else ("slow" if "slow" in cm else "normal")
            push_streak = (push_streak + 1) if p_speed == prev_push_speed else 1
            prev_push_speed = p_speed
            if push_streak >= 3:
                errors.append(f"[{sid}] 连续 {push_streak} 镜同向同速 push-in（支持两连递进推镜，超过 2 镜请穿插其他运镜）")
        else:
            push_streak = 0
            prev_push_speed = ""

        if s.get("track") == 2 and not s.get("same_subject_camera_as_prev", False):
            errors.append(f"[{sid}] 轨 2 尾帧接力未确认 same_subject_camera_as_prev")

        # v9.2 声场与语法专项门禁（拦截批量拼接口吃、室内/室外声场穿帮、抽象非声学情绪词）
        if m_dup := re.search(r"(?:static shot with the camera holds a static shot|\bsunlit\s+sunlit\b|\bwith\s+(?:her|his)\s+lips\s+remain\b|cheekytreasure)", prompt, re.I):
            errors.append(f"[{sid}] 命中提示词批量拼接病句/重词 `{m_dup.group(0)}`")
        m_sc = re.search(r"overall_soundscape:\s*(.+?)(?:\nnon_diegetic_music:|$)", prompt, re.S)
        sc_text = m_sc.group(1).strip() if m_sc else ""
        ez = str(s.get("env_zone", "")).lower()
        if ("interior" in ez or "indoor" in ez):
            if m_out := re.search(r"\b(sunlit|outdoor|open-air)\b", sc_text, re.I):
                errors.append(f"[{sid}] 室内场 `{ez}` 的 overall_soundscape 误写室外词 `{m_out.group(0)}`")
            if m_brz := re.search(r"\bbreeze\b", vis_body + " " + sc_text, re.I):
                errors.append(f"[{sid}] 室内场 `{ez}` 误写室外风声 `{m_brz.group(0)}`")
        if m_abs := re.search(r"\b(atmospheric tension|dramatic tension|suspenseful silence)\b", sc_text, re.I):
            warns.append(f"[{sid}] overall_soundscape 含抽象非声学情绪词 `{m_abs.group(0)}`（建议改为具体物理声学质感）")

    # 统计全集 overall_soundscape 模板复读占比（防 >40% 镜头贴同一套通用声场八股）
    sc_counter: Counter = Counter()
    for s in scenes:
        m_sc = re.search(r"overall_soundscape:\s*(.+?)(?:\nnon_diegetic_music:|$)", str(s.get("prompt", "")), re.S)
        if m_sc:
            norm_sc = re.sub(r"\s+", " ", m_sc.group(1).strip().lower())
            if norm_sc:
                sc_counter[norm_sc] += 1
    if len(scenes) >= 10 and sc_counter:
        top_sc, top_cnt = sc_counter.most_common(1)[0]
        if top_cnt / len(scenes) > 0.40:
            warns.append(f"[声场八股偏高] 同一段 overall_soundscape 模板在 {top_cnt}/{len(scenes)} 镜重复（>{40}%，建议为关键动作/微距镜补写专属物理拟音）：`{top_sc[:70]}...`")
    return errors, warns


def run_gates(
    config_path: Path,
    work_root: Path,
    gates: list[str | int],
    qwen_script: Path | None = None,
    act_filter: str | None = None,
) -> bool:
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    all_ok = True
    for raw_g in gates:
        g = str(raw_g)
        if g == "1":
            errs, warns = check_gate1(cfg, work_root)
        elif g == "1.5":
            errs, warns = check_gate15(cfg, work_root, qwen_script)
        elif g == "2":
            errs, warns = check_gate2(cfg, work_root)
        else:
            errs, warns = check_gate3(cfg, work_root, act_filter=act_filter)
        act_note = f" [act={act_filter}]" if (g == "3" and act_filter) else ""
        print(f"\n=== Gate {g}{act_note} 校验结果 ({config_path.name}) ===")
        for w in warns:
            print(f"  [WARN] {w}")
        for e in errs:
            print(f"  [FAIL] {e}")
        if errs:
            print(f"==> Gate {g}{act_note} 未通过：{len(errs)} 项硬拦截（严禁进入下一步）！")
            all_ok = False
        else:
            print(f"==> Gate {g}{act_note} 全部通过！（0 报错，{len(warns)} 条提醒）")
    return all_ok


def main():
    ap = argparse.ArgumentParser(description="红果 AI 短剧 v8.2 自动化门禁（Gate 1 / 1.5 / 2 / 3）")
    ap.add_argument("config", type=Path, help="项目 storyboard.json 路径")
    ap.add_argument("--work-root", type=Path, default=None, help="项目根目录")
    ap.add_argument("--qwen-script", type=Path, default=None, help="Gate 1.5 待检生图脚本路径")
    ap.add_argument("--gate", choices=["1", "1.5", "2", "3", "all"], default="all")
    ap.add_argument("--act", default=None, help="可选仅校验指定幕次（如 act1），供 Stage 5 按幕跑 Gate 3 避免误检未写幕")
    args = ap.parse_args()
    wroot = args.work_root or args.config.resolve().parent
    gates = ["1", "1.5", "2", "3"] if args.gate == "all" else [args.gate]
    sys.exit(0 if run_gates(args.config, wroot, gates, args.qwen_script, act_filter=args.act) else 1)


if __name__ == "__main__":
    main()
