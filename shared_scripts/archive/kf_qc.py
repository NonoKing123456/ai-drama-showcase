#!/usr/bin/env python3
"""红果 AI 短剧 v8.3 零 Token 关键帧自动质检与 Best-of-N 选优引擎（shared_scripts/kf_qc.py）。
功能：
1. 自动分级 classify_kf_tier（T1 常规单抽 / T2 高危多抽或 std / T3 极端物理建议 Seedream 5.5）；
2. 本地/云端零大模型 Token 视觉质检（OpenCV YuNet 人脸数/防微距漏脸/防 OTS 转头双脸/防单人分身 +
   室内防露天蓝天投毒 + 过暗/死黑/模糊检测 + 同角色 dHash 防雷同打分）；
3. 支持多候选 Best-of-N 自动择优与 Stage 4 两阶段漏斗冷审可疑清单生成。
"""
import json
import re
from pathlib import Path
from PIL import Image

MODEL_REL = Path("models") / "face_detection_yunet_2023mar.onnx"
_YUNET_DET = None
_YUNET_TRIED = False

T2_RISK_RE = re.compile(r"(剑尖|持剑|匕首|武器|手势|五指|攥紧|轻搓|茶盏|鞋尖|靴尖|悬空|坠落|飞溅|滴落|双人|三人)")
T3_EXTREME_RE = re.compile(r"(数字[一二三四五六七八九十]|比出.{0,3}手势|悬空坠落|脱离.{0,6}悬空)")
SEEDREAM_SCENE_RE = re.compile(r"(刹停|前行惯性|薄纱|粘着|悬空|飘落|微小.{0,4}(药渣|黑渣|碎屑|纸条|粉末)|俯拍.{0,6}全景)")
SEEDANCE_VIDEO_RE = re.compile(
    r"(极速.{0,4}(?:劈砍|挥剑|出剑|拔剑|剑气|交锋|对拼|连击)|高速.{0,4}(?:打斗|劈砍|连击|闪避)|"
    r"凌空劈砍|剑光交错|飞剑齐发|180度甩镜|极速甩镜|whip[- ]?pan|"
    r"剧烈爆裂|轰然炸裂|轰然粉碎|爆碎飞溅|冲天爆炸|墙壁崩塌|碎石四溅|"
    r"大型.{0,4}(?:法术|流体|灵力|雷劫|火海|水龙|冰爆)|灵力风暴|万剑归宗|雷霆劈落|烈焰席卷|滔天巨浪|法阵.{0,4}爆发)",
    re.I,
)
NO_FACE_KW_RE = re.compile(r"(严禁.{0,4}人脸|严禁.{0,4}任何人物|仅拍.{0,8}(手|靴|脚|袖|腰|鞋|地面)|仅裁切.{0,8}(小腿|膝盖|腰腹|手|裙))")
FACE_FEATURE_RE = re.compile(r"(眼眸|眉眼|红唇|瞳孔|耳廓|侧脸|正脸|下巴)")


def classify_kf_tier(s: dict) -> tuple[str, str]:
    """返回 (tier, reason)：T1=常规单抽 / T2=高危多抽或std / T3=极端物理交互（可走Seedream或T2×3）。"""
    explicit = str(s.get("kf_tier", "")).upper().strip()
    if explicit in ("T1", "T2", "T3"):
        return explicit, "explicit"
    comp = str(s.get("composition_type", ""))
    sz = str(s.get("shot_size", ""))
    txt = f"{s.get('start_state', '')} {s.get('physical_action', '')} {s.get('kf_prompt_override', '')}"
    if m := T3_EXTREME_RE.search(txt):
        return "T3", f"extreme_physics:{m.group(0)}"
    if comp in ("two_shot", "three_shot", "ots", "profile_90", "insert_macro") or sz == "ECU":
        return "T2", f"framing:{comp}/{sz}"
    if str(s.get("kf_prompt_override", "")).strip():
        return "T2", "custom_override"
    if m := T2_RISK_RE.search(txt):
        return "T2", f"risk_kw:{m.group(0)}"
    return "T1", "standard"


def classify_kf_engine(s: dict) -> tuple[str, str]:
    """v9.0 首帧引擎路由：返回 ('seedream55' | 'qwen21', reason)。
    高危纵深全景、极端物理/微物/刹停惯性镜自动标为 seedream55，其余常规镜走 qwen21 降本提速。
    """
    explicit = str(s.get("kf_engine", "")).lower().strip()
    if explicit in ("seedream55", "qwen21"):
        return explicit, "explicit"
    tier, reason = classify_kf_tier(s)
    if tier == "T3":
        return "seedream55", f"tier_T3:{reason}"
    comp = str(s.get("composition_type", ""))
    sz = str(s.get("shot_size", ""))
    if comp == "three_shot":
        return "seedream55", f"three_shot_refs:{sz}/{comp}"
    if sz in ("WS", "MLS") and comp in ("two_shot", "three_shot"):
        return "seedream55", f"depth_multi:{sz}/{comp}"
    txt = f"{s.get('start_state', '')} {s.get('action_beat', '')} {s.get('physical_action', '')} {s.get('kf_prompt_override', '')}"
    if m := SEEDREAM_SCENE_RE.search(txt):
        return "seedream55", f"high_precision:{m.group(0)}"
    return "qwen21", "standard"


def infer_video_engine(s: dict) -> tuple[str, str]:
    """v10.4 Stage 6 视频引擎三轨混合路由（全原生 H3 音画：砍外部 TTS，h3_speak + inner_vo 均走 Ref2VA）：
    1. 最高优先级：显式 video_engine_override；
    2. h3_speak（开口对口型）与 inner_vo（闭唇内心独白 voiceover）均走 ref2va 绑定 <Audio 1> 黄金母本；
    3. 极速武打劈砍 / 180°甩镜 / 物理爆裂 / 大型玄幻流体特效自动路由 seedance25_m2v 逃生舱；
    4. 其余 lcut_cover / sfx 纯动作无声镜默认走 fl2va（1抽直出、首帧像素锁定）。
    """
    override = str(s.get("video_engine_override", "")).lower().strip()
    if override in ("fl2va", "ref2va", "seedance25_m2v"):
        return override, "override"
    amode = str(s.get("audio_mode", "")).lower().strip()
    explicit = str(s.get("video_engine", "")).lower().strip()
    if explicit == "seedance25_m2v":
        return "seedance25_m2v", "explicit"
    if amode in ("h3_speak", "inner_vo"):
        return "ref2va", f"{amode}_audio_lock"
    txt = f"{s.get('start_state', '')} {s.get('action_beat', '')} {s.get('physical_action', '')} {s.get('camera_move', '')}"
    if m := SEEDANCE_VIDEO_RE.search(txt):
        return "seedance25_m2v", f"escape_hatch:{m.group(0)}"
    if explicit in ("fl2va", "ref2va"):
        return explicit, "explicit"
    return "fl2va", f"silent:{amode or 'none'}"


def infer_face_expectation(s: dict) -> str:
    """推断本镜期望人脸状态：none / single / ots / any。"""
    explicit = str(s.get("kf_expect_faces", "")).lower().strip()
    if explicit in ("none", "single", "ots", "multi", "any"):
        return explicit
    subj = str(s.get("subject", ""))
    comp = str(s.get("composition_type", ""))
    sz = str(s.get("shot_size", ""))
    txt = f"{s.get('kf_prompt_override', '')} {s.get('start_state', '')} {s.get('physical_action', '')}"
    if NO_FACE_KW_RE.search(txt):
        return "none"
    if subj.startswith("prop_"):
        return "any" if FACE_FEATURE_RE.search(txt) else "none"
    if comp == "ots":
        return "ots"
    if comp in ("two_shot", "three_shot") and s.get("eyeline_target") != "away_back" and sz != "ECU":
        return "multi"
    if comp == "single" and s.get("eyeline_target") != "away_back" and sz != "ECU":
        return "single"
    return "any"


def dhash64(img_path: Path) -> int:
    with Image.open(img_path) as raw:
        im = raw.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
        px = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
    bits = 0
    for r in range(8):
        row = px[r * 9:(r + 1) * 9]
        for c in range(8):
            bits = (bits << 1) | (1 if row[c] > row[c + 1] else 0)
    return bits


def _get_yunet(score_thresh: float = 0.65):
    global _YUNET_DET, _YUNET_TRIED
    if _YUNET_TRIED:
        return _YUNET_DET
    _YUNET_TRIED = True
    try:
        import cv2
        base = Path(__file__).resolve().parent
        cands = [base / MODEL_REL, base / MODEL_REL.name, Path.cwd() / "shared_scripts" / MODEL_REL]
        model_p = next((p for p in cands if p.exists()), None)
        if model_p and hasattr(cv2, "FaceDetectorYN_create"):
            _YUNET_DET = cv2.FaceDetectorYN_create(str(model_p), "", (544, 960), score_thresh, 0.3, 50)
    except Exception:
        _YUNET_DET = None
    return _YUNET_DET


def _cv_metrics(img_path: Path) -> dict:
    """提取轻量 CV 指标（人脸数、上区蓝天占比、亮度均值/跨度、清晰度）；无 cv2 时自动降级 Pillow。"""
    metrics = {"faces": -1, "max_face_conf": 0.0, "sky_ratio": 0.0, "luma_mean": 0.0, "luma_span": 0, "sharpness": 0.0}
    try:
        import cv2
        import numpy as np
        buf = np.fromfile(str(img_path), dtype=np.uint8)
        bgr = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        if bgr is None:
            return metrics
        small = cv2.resize(bgr, (544, 960))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        metrics["luma_mean"] = round(float(gray.mean()), 1)
        metrics["luma_span"] = int(gray.max()) - int(gray.min())
        metrics["sharpness"] = round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 1)
        top_hsv = cv2.cvtColor(small[:336, :], cv2.COLOR_BGR2HSV)
        sky_mask = (top_hsv[:, :, 0] >= 95) & (top_hsv[:, :, 0] <= 130) & (top_hsv[:, :, 1] >= 70) & (top_hsv[:, :, 2] >= 110)
        metrics["sky_ratio"] = round(float(sky_mask.mean()), 4)
        det = _get_yunet()
        if det is not None:
            _, faces = det.detect(small)
            metrics["faces"] = 0 if faces is None else int(len(faces))
            metrics["max_face_conf"] = 0.0 if faces is None else round(float(faces[:, -1].max()), 3)
        return metrics
    except Exception:
        with Image.open(img_path) as im:
            g = im.convert("L")
            ext = g.getextrema()
            px = list(g.get_flattened_data()) if hasattr(g, "get_flattened_data") else list(g.getdata())
            metrics["luma_mean"] = round(sum(px) / max(1, len(px)), 1)
            metrics["luma_span"] = ext[1] - ext[0]
        return metrics


def score_keyframe(img_path: Path, s: dict, bible: dict, existing_hashes: list[int] | None = None) -> dict:
    """对单张关键帧做零 Token 质检，返回 {passed, score, hard_fails, warns, metrics, dhash}。"""
    hard_fails, warns = [], []
    score = 100.0
    if not img_path.exists():
        return {"passed": False, "score": 0.0, "hard_fails": [f"首帧图不存在：{img_path}"], "warns": [], "metrics": {}, "dhash": 0}

    with Image.open(img_path) as im:
        w, h = im.size
        if abs((w / h) - (9 / 16)) > 0.04:
            hard_fails.append(f"宽高比异常：{w}x{h}（须 9:16 竖屏）")
            score -= 50.0

    m = _cv_metrics(img_path)
    dh = dhash64(img_path)
    ez = bible.get("env_zones", {}).get(s.get("env_zone", ""), {})
    is_indoor = bool(ez.get("is_indoor", False))

    if m["luma_span"] < 12:
        hard_fails.append(f"疑似纯黑/纯色坏图（亮度跨度 {m['luma_span']}）")
        score -= 60.0
    elif m["luma_mean"] < (14.0 if is_indoor else 22.0):
        hard_fails.append(f"画面严重死黑欠曝（均亮 {m['luma_mean']}）")
        score -= 40.0
    elif m["luma_mean"] < (22.0 if is_indoor else 38.0):
        warns.append(f"画面偏暗（均亮 {m['luma_mean']}）")
        score -= 8.0
    elif m["luma_mean"] > 235.0:
        warns.append(f"画面疑似过曝泛白（均亮 {m['luma_mean']}）")
        score -= 10.0

    if is_indoor and m["sky_ratio"] > 0.08:
        hard_fails.append(f"室内场景上部检出 {m['sky_ratio']*100:.1f}% 露天蓝天投毒")
        score -= 45.0
    elif is_indoor and m["sky_ratio"] > 0.03:
        warns.append(f"室内上部蓝色偏多（{m['sky_ratio']*100:.1f}%），请核对是否漏进天空")
        score -= 8.0

    expect = infer_face_expectation(s)
    n_f = m["faces"]
    if n_f >= 0:
        if expect == "none" and n_f > 0:
            hard_fails.append(f"禁人脸微距/道具镜检出 {n_f} 张人脸（conf={m['max_face_conf']}）")
            score -= 50.0
        elif expect == "single" and n_f >= 2:
            hard_fails.append(f"单人镜检出 {n_f} 张人脸（疑似分身）")
            score -= 45.0
        elif expect == "single" and n_f == 0:
            hard_fails.append("单人正面/侧面镜未检出人脸（疑似背身或裁头崩图）")
            score -= 40.0
        elif expect == "ots" and n_f >= 2:
            hard_fails.append(f"过肩 OTS 镜检出 {n_f} 张人脸（疑似前景人物转头露脸）")
            score -= 45.0
        elif expect == "ots" and n_f == 0:
            warns.append("过肩 OTS 镜未检出焦点人物正脸，请确认是否正常侧颜/背光")
            score -= 10.0
        elif expect == "multi" and n_f < 2:
            warns.append(f"多人同框镜仅检出 {n_f} 张人脸，请核对是否漏人或大侧脸遮挡")
            score -= 12.0

    if m["sharpness"] > 0 and m["sharpness"] < 22.0:
        warns.append(f"画面整体偏糊（sharpness={m['sharpness']}）")
        score -= 12.0

    min_dist = 64
    if existing_hashes:
        min_dist = min((dh ^ oh).bit_count() for oh in existing_hashes)
        if min_dist <= 10:
            warns.append(f"与同角色已有镜构图高度接近（dHash最小距离={min_dist}）")
            score -= 18.0
        elif min_dist <= 14:
            score -= 6.0
    m["min_dhash_dist"] = min_dist
    m["expect_faces"] = expect

    return {
        "passed": len(hard_fails) == 0,
        "score": round(max(0.0, score), 1),
        "hard_fails": hard_fails,
        "warns": warns,
        "metrics": m,
        "dhash": dh,
    }


def write_qc_reports(results: dict[str, dict], out_dir: Path) -> Path:
    """输出 animatic/qc_report.json 与 qc_summary.md，供两阶段漏斗冷审只放大检查 suspect_shots。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    suspects = [
        sid for sid, r in results.items()
        if (not r["passed"]) or r["warns"] or r["score"] < 90.0
    ]
    payload = {
        "total": len(results),
        "hard_fail_count": sum(1 for r in results.values() if not r["passed"]),
        "warn_count": sum(1 for r in results.values() if r["warns"]),
        "suspect_shots": suspects,
        "shots": {sid: {k: v for k, v in r.items() if k != "dhash"} for sid, r in results.items()},
    }
    json_p = out_dir / "qc_report.json"
    json_p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Stage 4 零 Token CV 质检与两阶段冷审分流单",
        "",
        f"- **总镜数**：`{payload['total']}` | **硬拦截**：`{payload['hard_fail_count']}` | **预警/待放大复检**：`{len(suspects)}` 镜",
        f"- **Pass 1 拼图粗扫**：请冷审仅查看 `triage_grid_*.jpg` + `sheet_*.jpg`（严禁全量读取原图烧 Token）",
        f"- **Pass 2 推荐放大原图清单**：`{', '.join(suspects) if suspects else '无（全部高分通过）'}`",
        "",
    ]
    if suspects:
        lines += ["| 镜号 | 分级 | CV得分 | 硬报错 / 预警说明 | 指标 |", "| :--- | :--- | :---: | :--- | :--- |"]
        for sid in suspects:
            r = results[sid]
            notes = "；".join(r["hard_fails"] + r["warns"]) or "低分复检"
            mt = r["metrics"]
            mtxt = f"face={mt.get('faces')}({mt.get('expect_faces')}), sky={mt.get('sky_ratio',0)*100:.1f}%, luma={mt.get('luma_mean')}, sharp={mt.get('sharpness')}"
            lines.append(f"| **{sid}** | `{r.get('tier', '?')}` | `{r['score']}` | {notes} | `{mtxt}` |")
    (out_dir / "qc_summary.md").write_text("\n".join(lines), encoding="utf-8")
    return json_p
