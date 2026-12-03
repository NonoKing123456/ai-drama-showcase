#!/usr/bin/env python3
"""红果 AI 短剧 v8.2 跨集通用 Qwen-Image 2.1 首帧批产脚本（100% 数据驱动，零单集硬编码）。
完全从 series_bible.json + storyboard.json 读取资产映射、角色词条、环境区、道具、状态视觉锁与单镜覆写。
"""
import argparse
import json
import random
import re
import shutil
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kf_qc

DEFAULT_API = "http://127.0.0.1:6006"
TURBO_SIGMAS = "1.0, 0.978453, 0.95418, 0.926626, 0.89508, 0.845148, 0.704534, 0.414568, 0"

HEIGHT_MAP = {
    "bird_eye": "90度高空垂直顶拍",
    "high_down": "高机位35度明显俯拍",
    "low_up": "极低机位30度仰拍",
    "ground_level": "贴地极低微距机位",
    "dutch_15": "15度荷式歪斜构图",
    "eye_level": "人眼平视电影机位",
}

SIZE_MAP = {
    "WS": "35mm大景深全景",
    "MLS": "35mm中全景",
    "MS": "50mm半身中景",
    "MCU": "50mm胸上中近景",
    "CU": "85mm面部特写",
    "ECU": "100mm极近局部微距",
}

COMP_MAP = {
    "single": "",
    "ots": "过肩构图",
    "two_shot": "双人纵深同框",
    "three_shot": "三人纵深同框",
    "profile_90": "纯90度正侧面轮廓",
    "pov": "第一人称主观视角",
    "insert_macro": "局部特写纯净裁切",
    "silhouette": "逆光剪影纵深构图",
}

FACING_MAP = {
    "left": "身体与头肩明显朝向画左呈侧身姿态",
    "right": "身体与头肩明显朝向画右呈侧身姿态",
    "three_quarter_left": "呈四分之三左侧身面向画左",
    "three_quarter_right": "呈四分之三右侧身面向画右",
    "back": "人物完全背对镜头呈纯背影姿态",
    "front": "",
}

EYELINE_MAP = {
    "offscreen_top_right": "偏头侧颜仰视，目光明确投向画外右上方",
    "offscreen_top_left": "偏头侧颜仰视，目光明确投向画外左上方",
    "offscreen_bottom_left": "偏头低眸侧颜，目光沉压投向画外左下方",
    "offscreen_bottom_right": "偏头低眸侧颜，目光沉压投向画外右下方",
    "offscreen_right": "偏头右侧颜，目光平扫画外右侧",
    "offscreen_left": "偏头左侧颜，目光平扫画外左侧",
    "down_at_ground": "低头垂眸看向脚下地面，侧颜下视",
    "down_at_prop": "低头垂眸专注凝视手中或怀中道具，侧颜下视",
    "away_back": "人物完全背对镜头面向远方",
    "direct_camera": "目光直接看进镜头",
}

_DUP_PREFIX_RE = re.compile(
    r"^(极低机位|高机位|高位|低机位|低仰|微仰|略俯|高俯|平视|15度荷式歪斜|90度正上方高空俯视顶拍|"
    r"贴地|长廊半暗|大殿长廊|长廊15度斜角|逆光剪影|暗影回眸)?[^：。]{0,14}(全景|中全景|中景|中近景|近景|特写|微距|轮廓)："
)
_IMG1_CLAUSE_RE = re.compile(r"[^，。；]*<image1>[，,]?")
_HIGH_INTENSITY_EMO_RE = re.compile(r"(angry|furious|shocked|panic|breakdown|cold_fury)", re.I)
_TEXT_PROP_KEYS = {"DUCK_PAPER", "EXIT_CONTRACT"}
_TEXT_CONTENT_RE = re.compile(r"(300|退宗契|太清|“[^”]{1,12}”|\"[^\"]{1,12}\")")
_NEG_TAIL_CLEAN_RE = re.compile(r"[（(][^）)]*(?:绝无|严禁|绝不)[^）)]*[）)]")


def load_bible(cfg: dict, work_root: Path) -> dict:
    if isinstance(cfg.get("series_bible"), dict):
        return cfg["series_bible"]
    sb_field = cfg.get("series_bible")
    rel = sb_field if isinstance(sb_field, str) and sb_field else cfg.get("series_bible_file", "series_bible.json")
    p_rel = Path(rel)
    cands = [p_rel] if p_rel.is_absolute() else [work_root / p_rel, work_root.parent / p_rel]
    cands.extend([work_root / "series_bible.json", work_root.parent / "series_bible.json"])
    for cand in cands:
        if cand.exists():
            return json.loads(cand.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"未找到 series_bible.json（检索路径：{cands[0]}）")


def _resolve_anchor_key(s: dict, bible: dict) -> str:
    """解析同场锚点参考图键（优先单镜 kf_anchor_shot，其次 env_zone 已定调 anchor_asset_key）。"""
    anchor = str(s.get("kf_anchor_shot", "") or "").strip()
    if anchor:
        assets = bible.get("assets", {})
        if anchor in assets:
            return anchor
        return f"kf_anchor:{anchor}"
    ez = bible.get("env_zones", {}).get(s.get("env_zone", ""), {})
    return str(ez.get("anchor_asset_key", "") or "").strip()


def _match_prop_from_subject(subj: str, props: dict) -> str:
    """将 subject='prop_xxx' 映射至 series_bible.props 的规范键（兼容 silk_kerchief / silk_handkerchief 等别名）。"""
    if not subj or not subj.startswith("prop_"):
        return ""
    norm = subj[5:].lower().replace("-", "_")
    for pkey, pdata in props.items():
        if pkey.lower() == norm:
            return pkey
        sk = str(pdata.get("subject_key", "")).lower().replace("-", "_")
        if sk and (sk == subj.lower() or sk == norm):
            return pkey
        for al in pdata.get("subject_aliases", []):
            if str(al).lower().replace("-", "_") in (subj.lower(), norm):
                return pkey
    # 词根兜底匹配（如 prop_silk_kerchief -> SILK_KERCHIEF）
    toks = [t for t in norm.split("_") if len(t) >= 3]
    for pkey in props:
        pl = pkey.lower()
        if toks and all(t in pl for t in toks):
            return pkey
    return ""


def _prop_keywords(pdata: dict) -> list[str]:
    kws = []
    if pdata.get("keyword"):
        kws.append(str(pdata["keyword"]))
    for al in pdata.get("aliases", []):
        if str(al).strip():
            kws.append(str(al).strip())
    return kws


def select_refs(s: dict, bible: dict, engine: str | None = None) -> list[str]:
    """v10.6 物理底图优先双引擎参考图分治：
    - `<image1>` 严格优先纯无人 9:16 空景底图（严禁带活人同场锚点污染 VAE reference_latents）；
    - qwen21 硬封 <=3 图；seedream55 精选 <=5 图防多图注意力稀释；
    - 保留 OTS 不传前景角色四视图防扭头；prop_* 微距镜自动补齐 9:16 场景底图与入画袖口角色参考。
    """
    eng = (engine or str(s.get("kf_engine", "") or "qwen21")).lower().strip()
    max_refs = 5 if eng == "seedream55" else 3
    if "kf_refs" in s and s["kf_refs"] is not None:
        return list(s["kf_refs"])[:max_refs]

    env_zones = bible.get("env_zones", {})
    chars = bible.get("characters", {})
    props = bible.get("props", {})

    ez = env_zones.get(s.get("env_zone", ""), {})
    refs = [ez["asset_key"]] if ez.get("asset_key") else []

    subj = str(s.get("subject", "") or "")
    fg = str(s.get("fg_element", "") or "")
    start_and_fg = f"{s.get('start_state', '')} {fg}"
    full_char_scan = f"{start_and_fg} {s.get('action_beat', '')} {s.get('physical_action', '')} {s.get('end_state', '')}"

    if subj in chars and chars[subj].get("asset_key"):
        ak = chars[subj]["asset_key"]
        if ak not in refs and len(refs) < max_refs:
            refs.append(ak)
    elif subj.startswith("prop_"):
        pk = _match_prop_from_subject(subj, props)
        if pk and pk not in refs and len(refs) < max_refs:
            refs.append(pk)
        # 微距道具镜若画面出现人物袖口/手部，自动补齐对应角色服化参考防瞎编路人袖
        sleeve_hints = [
            ("JL", ("姜离", "黑红", "红丝带")),
            ("SWE", ("苏婉儿", "粉白", "素白广袖", "纤白", "素手")),
            ("SQH", ("沈清寒", "霜白", "银纹", "冷白五指", "修长冷白")),
        ]
        if len(refs) < max_refs:
            for cak, kws in sleeve_hints:
                if cak not in refs and any(k in start_and_fg for k in kws):
                    refs.append(cak)
                    break

    # OTS 镜刻意不传前景虚化人物四视图（防反扭头露脸）；
    # two_shot / three_shot 补齐第 2/3 位同框角色
    if s.get("composition_type") in ("two_shot", "three_shot"):
        for cdata in chars.values():
            ak = cdata.get("asset_key", "")
            cname = cdata.get("name_cn", "")
            if cname and ak and cname in full_char_scan and ak not in refs and len(refs) < max_refs:
                refs.append(ak)

    # 严格按静态起势 start_state + fg_element 绑定第 0 帧可见核心道具
    for pkey, pdata in props.items():
        if pkey in refs or len(refs) >= max_refs:
            continue
        if any(kw in start_and_fg for kw in _prop_keywords(pdata)):
            refs.append(pkey)

    # 兜底：若 macro_clean 且仍无参考图
    if not refs:
        for pkey, pdata in props.items():
            if any(kw in full_char_scan for kw in _prop_keywords(pdata)):
                refs.append(pkey)
                break
    if not refs:
        for cdata in chars.values():
            ak, cname = cdata.get("asset_key", ""), cdata.get("name_cn", "")
            if cname and ak and cname in full_char_scan:
                refs.append(ak)
                break
    return refs[:max_refs]


def _needs_visible_text(s: dict, refs: list[str]) -> bool:
    if any(r in _TEXT_PROP_KEYS for r in refs):
        return True
    txt = f"{s.get('subject', '')} {s.get('start_state', '')}"
    return bool(_TEXT_CONTENT_RE.search(txt))


def _style_tail(s: dict, refs: list[str], bible: dict) -> str:
    env_zones = bible.get("env_zones", {})
    ez = env_zones.get(s.get("env_zone", ""), {})
    tight = s.get("shot_size") in ("MCU", "CU", "ECU")
    tpl = ez.get("style_tight" if tight else "style_wide") or ez.get("style_wide") or "UE5国漫3D影视静帧。"
    env_key = ez.get("asset_key", "")
    anchor_key = _resolve_anchor_key(s, bible)
    has_env = bool(refs and env_key and refs[0] == env_key and not anchor_key)
    if not has_env:
        tpl = _IMG1_CLAUSE_RE.sub("", tpl).lstrip("，, ")
    # 清理圣经历史尾缀中的负向粉红大象句式，统一转写为正向锚点
    tpl = _NEG_TAIL_CLEAN_RE.sub("，全室内暖金光影暗部层次通透", tpl)
    if _needs_visible_text(s, refs):
        tpl = re.sub(r"[，,]?\s*(?:无文字|画面洁净清爽)", "，道具指定图案与字样清晰锐利", tpl)
    else:
        tpl = re.sub(r"[，,]?\s*无文字", "，画面洁净清爽", tpl)
    tpl = re.sub(r"[，,]{2,}", "，", tpl).strip("，, ")
    if not tpl.endswith("。"):
        tpl += "。"
    return tpl


def _inject_inline_tags(text: str, tag: dict[str, str], chars: dict, props: dict) -> tuple[str, set[str]]:
    """按 Qwen-Image 2.1 / Seedream 5.5 官方多图就近指代规范，在正文首次出现已绑定角色或道具词后直接附着（<imageN>）。"""
    spans: list[tuple[int, int, str, str]] = []  # (start, end, ref_key, kind)
    occupied: list[tuple[int, int]] = []

    def _overlaps(a: int, b: int) -> bool:
        return any(not (b <= s or a >= e) for s, e in occupied)

    # 1. 已绑定角色首次出现即就近贴标签（OTS 前景角色不在 tag 中，自动豁免）
    for cdata in chars.values():
        ak = cdata.get("asset_key", "")
        cname = str(cdata.get("name_cn", "") or "").strip()
        if not ak or ak not in tag or not cname:
            continue
        pos = text.find(cname)
        if pos >= 0 and not _overlaps(pos, pos + len(cname)):
            spans.append((pos, pos + len(cname), ak, "char"))
            occupied.append((pos, pos + len(cname)))

    # 2. 已绑定道具首次出现即就近贴标签（按关键词长度降序优先匹配全称，避开纯数字引号内误插）
    inline_props: set[str] = set()
    for pkey, pdata in props.items():
        if pkey not in tag:
            continue
        kws = sorted(
            [kw for kw in _prop_keywords(pdata) if not kw.isdigit()],
            key=len,
            reverse=True,
        )
        for kw in kws:
            pos = text.find(kw)
            if pos >= 0 and not _overlaps(pos, pos + len(kw)):
                spans.append((pos, pos + len(kw), pkey, "prop"))
                occupied.append((pos, pos + len(kw)))
                inline_props.add(pkey)
                break

    if not spans:
        return text, inline_props
    out = text
    for _st, ed, rk, _kind in sorted(spans, key=lambda x: x[0], reverse=True):
        out = out[:ed] + f"（{tag[rk]}）" + out[ed:]
    return out, inline_props


def _prune_extra_image_tags(prompt: str, max_idx: int) -> str:
    """当 Seedream 多参考图专写 kf_prompt 临时降级到 Qwen <=3 图执行时，仅平滑移除超出 max_idx 的（<imageK>）标注，保留正文摄影描写。"""
    def _repl(m: re.Match) -> str:
        idx = int(m.group(1))
        return m.group(0) if idx <= max_idx else ""

    out = re.sub(r"[（(]<image(\d+)>[）)]", _repl, prompt)
    out = re.sub(r"<image(\d+)>", _repl, out)
    out = re.sub(r"[，,]{2,}", "，", out)
    return out.strip()


def build_prompt(s: dict, refs: list[str], bible: dict, engine: str | None = None) -> str:
    # v10.5 纯执行器模式：优先直接消费 Hat 3A-KF 专职写词产出的电影摄影级 kf_prompt（零套话拼贴）
    kf_p = str(s.get("kf_prompt", "") or "").strip()
    if kf_p:
        return _prune_extra_image_tags(kf_p, len(refs))

    if str(s.get("kf_prompt_override", "")).strip():
        ov = str(s["kf_prompt_override"]).strip().rstrip("。.")
        return f"{ov}。{_style_tail(s, refs, bible)}"

    chars = bible.get("characters", {})
    props = bible.get("props", {})
    tag = {k: f"<image{i+1}>" for i, k in enumerate(refs)}

    h_txt = HEIGHT_MAP.get(s.get("camera_height_angle", "eye_level"), "")
    sz_txt = SIZE_MAP.get(s.get("shot_size", "MS"), "")
    cp_txt = COMP_MAP.get(s.get("composition_type", "single"), "")
    face_txt = FACING_MAP.get(str(s.get("facing", "")).lower(), "")
    eye_txt = EYELINE_MAP.get(s.get("eyeline_target", ""), "")
    clean_start = _DUP_PREFIX_RE.sub("", str(s.get("start_state", ""))).strip().rstrip("。.")
    clean_start, inline_props = _inject_inline_tags(clean_start, tag, chars, props)

    head = f"{h_txt}{sz_txt}{cp_txt}：{clean_start}。"
    mid = []
    anchor_key = _resolve_anchor_key(s, bible)
    if anchor_key and refs and refs[0] == anchor_key:
        mid.append("同场光影色调与空间透视承接<image1>基准。")
    if s.get("composition_type") not in ("two_shot", "three_shot") and face_txt:
        mid.append(f"{face_txt}。")
    if s.get("audio_mode") == "h3_speak" and _HIGH_INTENSITY_EMO_RE.search(str(s.get("emotion", ""))):
        mid.append("眉峰紧锁、神情冷冽凝重起势。")
    if s.get("composition_type") == "silhouette":
        mid.append("清晰暖金边缘轮廓光勾勒人物身形与发丝，暗部层次通透。")
    if eye_txt:
        mid.append(f"{eye_txt}。")

    emitted_prop_tags: set[str] = set(inline_props)
    if s.get("fg_element"):
        fg_txt = str(s["fg_element"]).strip().rstrip("。.")
        if s.get("composition_type") == "ots":
            if str(s.get("kf_ots_fg_override", "")).strip():
                fg_txt = str(s["kf_ots_fg_override"]).strip().rstrip("。.")
            else:
                anti = ""
                for cid, cdata in chars.items():
                    if cid != s.get("subject") and cdata.get("name_cn") and cdata["name_cn"] in fg_txt:
                        anti = cdata.get("ots_fg_anti_bleed", "")
                        break
                if not anti:
                    anti = "前景人物完全背对镜头呈极度虚化纯背面肩背剪影"
                # 温和正向清洗历史 ots_fg_anti_bleed 中的负向词
                anti = re.sub(r"[，,]?\s*(?:前景)?(?:严禁|绝不)[^，。）)]*", "", anti).strip("，, ")
                fg_txt += f"（{anti}）"
        for pkey, pdata in props.items():
            if pkey in tag and pkey not in emitted_prop_tags and pdata.get("clause_tpl") and any(kw in fg_txt for kw in _prop_keywords(pdata)):
                fg_txt += pdata["clause_tpl"].format(tag=tag[pkey])
                emitted_prop_tags.add(pkey)
        mid.append(f"前景：{fg_txt}。")

    # 无论 fg_element 是否为空，确保每一个已绑定的道具参考图都有对应 <imageN> 锚定句
    prop_clauses = []
    for pkey, pdata in props.items():
        if pkey in tag and pkey not in emitted_prop_tags:
            tpl = pdata.get("clause_tpl") or f"（{pdata.get('keyword') or pkey}承{{tag}}）"
            prop_clauses.append(tpl.format(tag=tag[pkey]).strip("（）()"))
            emitted_prop_tags.add(pkey)
    if prop_clauses:
        mid.append(f"道具材质与形制严格一致：{'，'.join(prop_clauses)}。")

    for cl in s.get("kf_extra_clauses", []):
        if str(cl).strip():
            mid.append(str(cl).strip())

    subj = s.get("subject", "")
    if s.get("is_inner_voice") and subj in chars:
        mid.append(f"{chars[subj]['name_cn']}双唇自然闭拢。")

    states = set(s.get("states_active", []))
    for st_id, rule in bible.get("state_visual_rules", {}).items():
        if st_id not in states:
            continue
        if rule.get("subject") and subj != rule["subject"]:
            continue
        if rule.get("shot_sizes") and s.get("shot_size") not in rule["shot_sizes"]:
            continue
        if rule.get("clause"):
            rc = re.sub(r"[（(][^）)]*(?:绝不|严禁)[^）)]*[）)]", "", str(rule["clause"]))
            rc = re.sub(r"(?:绝不|严禁)[^，。]*", "", rc).strip("，, ")
            if rc:
                mid.append(rc if rc.endswith("。") else f"{rc}。")

    char_tags = []
    for cdata in chars.values():
        ak = cdata.get("asset_key", "")
        if ak and ak in tag:
            char_tags.append(f"{cdata['name_cn']}（{tag[ak]}）")
    if char_tags:
        char_clause = f"仅取{'、'.join(char_tags)}的外貌发型与服饰，电影动态抓拍。"
    else:
        char_clause = ""
    return head + "".join(mid) + char_clause + _style_tail(s, refs, bible)


def build_workflow(mode: str, refs: list[str], assets: dict[str, str], prompt: str,
                   width: int, height: int, res_budget: int, seed: int, prefix: str, cfg_val: float = 0.0) -> dict:
    unet = "qwen_image_2.1_turbo_int8_convrot.safetensors" if mode == "turbo" else "qwen_image_2.1_int8_convrot.safetensors"
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_8b_int8_convrot.safetensors", "type": "qwen_image", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}},
        "4": {"class_type": "QwenImage21Cache", "inputs": {"model": ["1", 0], "device": "auto", "dtype": "default"}},
        "6": {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
    }
    enc_inputs = {"clip": ["2", 0], "vae": ["3", 0], "prompt": prompt, "negative_prompt": "", "resolution": res_budget}
    for i, key in enumerate(refs, start=1):
        nid = str(20 + i)
        if key in assets:
            img_name = assets[key]
        elif key.startswith("kf_anchor:"):
            raw_anchor = key.split(":", 1)[1].strip()
            img_name = raw_anchor if raw_anchor.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) else f"{raw_anchor}.png"
        else:
            raise KeyError(f"参考图键 `{key}` 未在 series_bible.json 的 assets 中注册")
        wf[nid] = {"class_type": "LoadImage", "inputs": {"image": img_name}}
        enc_inputs[f"images.image_{i}"] = [nid, 0]
    wf["5"] = {"class_type": "TextEncodeQwenImage21", "inputs": enc_inputs}
    if mode == "turbo":
        wf["7"] = {"class_type": "ManualSigmas", "inputs": {"sigmas": TURBO_SIGMAS}}
        wf["8"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}}
        wf["9"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}}
        wf["10"] = {"class_type": "CFGGuider", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["5", 1], "cfg": cfg_val or 1.0}}
        wf["11"] = {"class_type": "SamplerCustomAdvanced", "inputs": {
            "noise": ["9", 0], "guider": ["10", 0], "sampler": ["8", 0], "sigmas": ["7", 0], "latent_image": ["6", 0]
        }}
    else:
        wf["11"] = {"class_type": "KSampler", "inputs": {
            "model": ["4", 0], "positive": ["5", 0], "negative": ["5", 1], "latent_image": ["6", 0],
            "seed": seed, "steps": 25, "cfg": cfg_val or 2.5, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0,
        }}
    wf["12"] = {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["3", 0]}}
    wf["13"] = {"class_type": "SaveImage", "inputs": {"images": ["12", 0], "filename_prefix": prefix}}
    return wf


def submit_and_wait(api: str, wf: dict, timeout_s: int = 360) -> list[dict]:
    req = urllib.request.Request(
        f"{api}/prompt", data=json.dumps({"prompt": wf}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    pid = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))["prompt_id"]
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        h = json.loads(urllib.request.urlopen(f"{api}/history/{pid}", timeout=15).read().decode("utf-8"))
        if pid in h:
            item = h[pid]
            if item.get("status", {}).get("status_str") == "error":
                raise RuntimeError(f"ComfyUI error: {json.dumps(item.get('status'), ensure_ascii=False)[:800]}")
            return [im for out in item.get("outputs", {}).values() for im in out.get("images", [])]
        time.sleep(1.5)
    raise TimeoutError(f"Timeout {timeout_s}s for prompt_id={pid}")


def main() -> None:
    ap = argparse.ArgumentParser(description="红果 AI 短剧 v8.3 跨集通用 Qwen-Image 2.1 分级多抽与零Token选优批产脚本")
    ap.add_argument("--config", type=Path, required=True, help="单集 storyboard.json 路径")
    ap.add_argument("--work-root", type=Path, default=None, help="项目根目录（默认取 config 所在目录）")
    ap.add_argument("--api", default=DEFAULT_API)
    ap.add_argument("--mode", choices=["turbo", "std"], default="turbo")
    ap.add_argument("--t2-mode", choices=["turbo", "std"], default="std", help="T2/T3 高危镜采样模式（默认 std 25步提稳）")
    ap.add_argument("--no-tiered", action="store_true", help="关闭分级多抽，强制全集单抽")
    ap.add_argument("--t2-candidates", type=int, default=2, help="T2 高危镜 Best-of-N 候选数（默认 2）")
    ap.add_argument("--t3-candidates", type=int, default=3, help="T3 极端物理镜 Best-of-N 候选数（默认 3）")
    ap.add_argument("--max-retries", type=int, default=2, help="CV 硬质检失败时自动换 seed 补抽上限（默认 2）")
    ap.add_argument("--keep-candidates", action="store_true", help="保留落选候选图到 _candidates/ 目录备查")
    ap.add_argument("--cfg", type=float, default=0.0, help="0=自动(turbo:1.0, std:2.5)")
    ap.add_argument("--width", type=int, default=1088)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--res-budget", type=int, default=1280)
    ap.add_argument("--canary", action="store_true", help="仅生成 storyboard.json 中 kf_canary_shots")
    ap.add_argument("--shots", nargs="*", help="仅生成指定镜号列表")
    ap.add_argument("--seed-base", type=int, default=20260401)
    ap.add_argument("--out-dir", default="keyframes")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--skip-seedream", action="store_true", help="v9.0 跳过标为 kf_engine=seedream55 的高危镜（留给即梦 Seedream 5.5 直出）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--export-prompts", default="", help="将全部提示词导出到 Markdown 文件供冷审")
    args = ap.parse_args()

    work_root = args.work_root or args.config.resolve().parent
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    bible = load_bible(cfg, work_root)
    assets = bible.get("assets", {})
    ep_tag = str(cfg.get("episode", "ep")).lower().replace(".", "")
    tiered = not args.no_tiered

    scenes = cfg.get("scenes", [])
    if args.canary:
        want = set(cfg.get("kf_canary_shots", []))
        scenes = [s for s in scenes if s["shot"] in want] if want else scenes[:6]
    elif args.shots:
        want = set(args.shots)
        scenes = [s for s in scenes if s["shot"] in want]

    if args.export_prompts:
        out_md = Path(args.export_prompts)
        title = cfg.get("title", cfg.get("project", "EP"))
        lines = [f"# {title} · Qwen-Image 2.1 首帧提示词清单（v8.3 分级数据驱动版，共 {len(scenes)} 镜）\n"]
        for s in scenes:
            refs = select_refs(s, bible)
            tier, reason = kf_qc.classify_kf_tier(s)
            p = build_prompt(s, refs, bible)
            lines.append(
                f"### {s['shot']} [{tier}:{reason}] ({s['shot_size']} / {s.get('camera_height_angle')} / "
                f"{s.get('composition_type')} / {s['subject']} / refs={refs})\n- **Prompt**：{p}\n"
            )
        out_md.write_text("\n".join(lines), encoding="utf-8")
        print(f"[EXPORT] 已导出 {len(scenes)} 镜提示词至 {out_md}")
        if args.dry_run:
            return

    out_dir = Path(args.out_dir) if Path(args.out_dir).is_absolute() else (work_root / args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cand_dir = out_dir / "_candidates"
    if args.keep_candidates and not args.dry_run:
        cand_dir.mkdir(parents=True, exist_ok=True)

    tier_counts = {"T1": 0, "T2": 0, "T3": 0}
    seedream_shots: list[str] = []
    total_draws = 0
    hashes_by_subj: dict[str, list[int]] = {}
    remote_input_dir = Path("/root/ComfyUI/input")
    anchor_targets: set[str] = set()
    for sc in cfg.get("scenes", []):
        anc = str(sc.get("kf_anchor_shot", "") or "").strip()
        if anc:
            anchor_targets.add(anc)
            anchor_targets.add(Path(anc).stem)
    for ez in bible.get("env_zones", {}).values():
        ak = str(ez.get("anchor_asset_key", "") or "").strip()
        if ak:
            anchor_targets.add(ak)
            if ak in assets:
                anchor_targets.add(Path(assets[ak]).stem)

    def _sync_anchor_to_comfy_input(shot_id: str, img_path: Path) -> None:
        if (shot_id in anchor_targets or f"{shot_id}.png" in anchor_targets) and remote_input_dir.is_dir():
            shutil.copy2(img_path, remote_input_dir / f"{shot_id}.png")
            print(f"  [ANCHOR-SYNC] {shot_id}.png -> {remote_input_dir / f'{shot_id}.png'}", flush=True)

    # 锚点优先拓扑排序：确保作为同场 kf_anchor_shot 的镜（如 S02/S07/S13）先出图并同步进 ComfyUI/input/
    scenes = (
        [s for s in scenes if s["shot"] in anchor_targets]
        + [s for s in scenes if s["shot"] not in anchor_targets]
    )

    print(f"=== Qwen-Image 2.1 v10.4 (base={args.mode}, t2={args.t2_mode}, res={args.res_budget}, tiered={tiered}, skip_seedream={args.skip_seedream}, {args.width}x{args.height}) | 待审 {len(scenes)} 镜 ===")

    for idx, s in enumerate(scenes, 1):
        sid = s["shot"]
        dst = out_dir / f"{sid}.png"
        subj = str(s.get("subject", ""))
        tier, reason = kf_qc.classify_kf_tier(s)
        kf_eng, eng_reason = kf_qc.classify_kf_engine(s)
        if kf_eng == "seedream55":
            seedream_shots.append(sid)
            if args.skip_seedream:
                print(f"  [SEEDREAM55-SKIP] {sid} [{tier}|{eng_reason}] -> 留给即梦 Seedream 5.5 直出")
                continue
        tier_counts[tier] += 1
        shot_mode = args.t2_mode if (tiered and tier in ("T2", "T3")) else args.mode
        n_cand = (args.t3_candidates if tier == "T3" else args.t2_candidates if tier == "T2" else 1) if tiered else 1
        total_draws += n_cand

        if args.skip_existing and dst.exists():
            if subj and not subj.startswith("prop_"):
                hashes_by_subj.setdefault(subj, []).append(kf_qc.dhash64(dst))
            _sync_anchor_to_comfy_input(sid, dst)
            print(f"  [SKIP] {sid} [{tier}]")
            continue

        s_eff = s
        refs = select_refs(s_eff, bible, engine="qwen21")
        if not args.dry_run and refs and refs[0].startswith("kf_anchor:") and remote_input_dir.is_dir():
            anc_raw = refs[0].split(":", 1)[1].strip()
            anc_fname = anc_raw if anc_raw.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) else f"{anc_raw}.png"
            if not (remote_input_dir / anc_fname).is_file():
                # 若同场锚点图因 CV 未过被隔离而未入 input/，安全退回场景标准空镜底图，防止批跑中断
                s_eff = dict(s)
                s_eff["kf_anchor_shot"] = ""
                refs = select_refs(s_eff, bible, engine="qwen21")
                print(f"  [ANCHOR-FALLBACK] {sid}: 未找到 {anc_fname}，自动回退场景底图 refs={refs}", flush=True)
        prompt = build_prompt(s_eff, refs, bible, engine="qwen21")
        if args.dry_run:
            print(f"[{idx:02d}/{len(scenes)}] {sid:4s} [{tier}|{shot_mode}×{n_cand}] refs={refs} len={len(prompt)} ({reason})\n  {prompt[:135]}...")
            continue

        t0 = time.time()
        tmp_dir = Path(tempfile.mkdtemp(prefix=f"kf_{sid}_"))
        scored: list[tuple[Path, dict, int]] = []
        try:
            max_attempts = n_cand + max(0, args.max_retries)
            for k in range(max_attempts):
                if k >= n_cand and any(r["passed"] for _, r, _ in scored):
                    break
                seed = args.seed_base + idx * 97 + k * 1009 + random.randint(0, 17)
                wf = build_workflow(shot_mode, refs, assets, prompt, args.width, args.height, args.res_budget, seed, f"{ep_tag}_{shot_mode}_{sid}_c{k+1}", args.cfg)
                imgs = submit_and_wait(args.api, wf)
                im = imgs[0]
                q = urllib.parse.urlencode({"filename": im["filename"], "subfolder": im.get("subfolder", ""), "type": im.get("type", "output")})
                cp = tmp_dir / f"{sid}_c{k+1}_s{seed}.png"
                cp.write_bytes(urllib.request.urlopen(f"{args.api}/view?{q}", timeout=60).read())
                r = kf_qc.score_keyframe(cp, s, bible, hashes_by_subj.get(subj))
                scored.append((cp, r, seed))
                if args.keep_candidates:
                    shutil.copy2(cp, cand_dir / cp.name)
                if k >= n_cand and r["passed"] and r["score"] >= 90.0:
                    break

            best_p, best_r, best_seed = max(scored, key=lambda x: (x[1]["passed"], x[1]["score"]))
            if best_r["passed"]:
                shutil.copy2(best_p, dst)
                _sync_anchor_to_comfy_input(sid, dst)
                if subj and not subj.startswith("prop_") and best_r.get("dhash"):
                    hashes_by_subj.setdefault(subj, []).append(best_r["dhash"])
                tag_ok = "PASS"
            else:
                fail_dir = out_dir / "_failed_cv"
                fail_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(best_p, fail_dir / f"{sid}.png")
                esc_p = out_dir / "_escalate_seedream.json"
                esc_list = json.loads(esc_p.read_text(encoding="utf-8")) if esc_p.exists() else []
                esc_list.append({"shot": sid, "score": best_r["score"], "hard_fails": best_r["hard_fails"], "warns": best_r["warns"]})
                esc_p.write_text(json.dumps(esc_list, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                tag_ok = "ESCALATE-SEEDREAM"
            extra = f" | {';'.join(best_r['hard_fails'] + best_r['warns'])}" if (best_r["hard_fails"] or best_r["warns"]) else ""
            print(f"  [{tag_ok} {idx:02d}/{len(scenes)}] {sid} [{tier}|{shot_mode}|best-of-{len(scored)}] score={best_r['score']} seed={best_seed} ({time.time()-t0:.1f}s){extra}", flush=True)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    if args.dry_run:
        print(f"=== Dry-run 分级汇总：T1={tier_counts['T1']} / T2={tier_counts['T2']} / T3={tier_counts['T3']} | 预计 Qwen 首轮抽数={total_draws} ===")
        if seedream_shots:
            print(f"=== v9.0 推荐 Seedream 5.5 直出高危镜 ({len(seedream_shots)} 镜)：{', '.join(seedream_shots)} ===")


if __name__ == "__main__":
    main()
