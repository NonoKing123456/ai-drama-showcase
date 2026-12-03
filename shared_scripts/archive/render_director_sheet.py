#!/usr/bin/env python3
"""跨集通用（v10）：将 storyboard.json 渲染为【完整中文导演分镜表 + 中性事实体检仪表盘 + 景别心电图】.
原则：仪表盘只报客观事实（不设诱导凑数的美学配额达标线），台词回退 dialogue，动作与 intent 完整无截断。
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

SZ_CN = {"WS": "全景", "MLS": "中全", "MS": "中景", "MCU": "中近", "CU": "近景", "ECU": "微距"}
SZ_LVL = {"WS": "6", "MLS": "5", "MS": "4", "MCU": "3", "CU": "2", "ECU": "1"}
HT_CN = {"bird_eye": "90°顶拍", "high_down": "高俯", "eye_level": "平视", "low_up": "低仰", "ground_level": "贴地", "dutch_15": "15°歪斜"}
CP_CN = {"single": "单人", "ots": "过肩", "two_shot": "双人", "three_shot": "三人", "profile_90": "90°正侧", "pov": "主观", "insert_macro": "局部", "silhouette": "剪影"}
MV_CN = {
    "static": "固定", "push_in": "推镜", "fast_push_in": "急推", "pull_out": "拉镜",
    "slow_push_in": "缓推", "slow_pull_out": "缓拉",
    "pan_left": "左摇", "pan_right": "右摇", "truck_left": "左移", "truck_right": "右移",
    "tilt_up": "上摇", "tilt_down": "下摇", "pedestal_up": "升镜", "pedestal_down": "降镜",
    "arc_left": "左弧移", "arc_right": "右弧移", "track_side": "侧跟",
    "handheld_tense": "紧张手持", "handheld_micro": "微晃",
}
EY_CN = {"offscreen_top_right": "右上↗", "offscreen_top_left": "左上↖", "offscreen_bottom_left": "左下↙", "offscreen_bottom_right": "右下↘", "offscreen_right": "右→", "offscreen_left": "左←", "down_at_ground": "看地↓", "down_at_prop": "聚物", "away_back": "背对", "direct_camera": "盯镜◎"}
AUD_CN = {"h3_speak": "对口型", "lcut_cover": "续上镜声", "inner_vo": "闭唇心声", "sfx": "纯音效"}


def _load_bible(cfg: dict, base_dir: Path) -> dict:
    sb_field = cfg.get("series_bible")
    if isinstance(sb_field, dict):
        return sb_field
    rel = sb_field if isinstance(sb_field, str) and sb_field else cfg.get("series_bible_file", "series_bible.json")
    p_rel = Path(rel)
    cands = [p_rel] if p_rel.is_absolute() else [base_dir / p_rel, base_dir.parent / p_rel]
    cands.extend([base_dir / "series_bible.json", base_dir.parent / "series_bible.json"])
    for p in cands:
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return {}


def full_action_cell(s: dict) -> str:
    act_txt = str(s.get("physical_action") or s.get("action_beat") or "").strip().replace("\n", " ")
    intent = str(s.get("intent") or "").strip().replace("\n", " ")
    if intent:
        return f"**[{intent}]** {act_txt}"
    return act_txt


def render_sheet(cfg: dict, out_md: Path, bible: dict | None = None) -> None:
    if bible is None:
        bible = _load_bible(cfg, out_md.resolve().parent)
    subj_cn = {cid: c.get("name_cn", cid) for cid, c in bible.get("characters", {}).items()}
    scenes = cfg.get("scenes", [])
    n = len(scenes) or 1
    total_sec = sum(float(s.get("edit_sec", 0) or 0) for s in scenes)
    wide_mid = sum(1 for s in scenes if s.get("shot_size") in ("WS", "MLS", "MS"))
    close = sum(1 for s in scenes if s.get("shot_size") in ("MCU", "CU"))
    macro = sum(1 for s in scenes if s.get("shot_size") == "ECU")
    tts_ready = sum(1 for s in scenes if float(s.get("tts_dur", 0) or 0) > 0)

    # 中性事实①：心声（inner_vo）画面主体分布（说话人自拍 vs 听者反应 vs 道具）
    vo_self = vo_listener = vo_prop = 0
    vo_self_s = vo_listener_s = vo_prop_s = 0.0
    for s in scenes:
        if s.get("audio_mode") != "inner_vo":
            continue
        sec = float(s.get("edit_sec", 0) or 0)
        subj, spk = str(s.get("subject", "")), str(s.get("speaker", ""))
        if subj.startswith("prop_"):
            vo_prop += 1
            vo_prop_s += sec
        elif subj == spk or not spk:
            vo_self += 1
            vo_self_s += sec
        else:
            vo_listener += 1
            vo_listener_s += sec
    vo_total = vo_self + vo_listener + vo_prop

    # 中性事实②：同人连切（非道具）与最长连切段
    same_cuts, cur_run, max_run, run_start, max_span = 0, 1, 1, "", ""
    for i, s in enumerate(scenes):
        subj = str(s.get("subject", ""))
        if i > 0 and subj and not subj.startswith("prop_") and subj == scenes[i - 1].get("subject"):
            same_cuts += 1
            cur_run += 1
            if cur_run > max_run:
                max_run = cur_run
                max_span = f"{run_start}–{s['shot']} ({subj_cn.get(subj, subj)})"
        else:
            cur_run = 1
            run_start = s.get("shot", "")

    # 中性事实③：每幕镜数/时长 & 构图/运镜/前景分布 & 无中远景锚点最大间隔
    act_stats: dict[str, list[float]] = defaultdict(lambda: [0, 0.0])
    comp_cnt = Counter(s.get("composition_type", "?") for s in scenes)
    mv_cnt = Counter(s.get("camera_move", "?") for s in scenes)
    fg_cnt = sum(1 for s in scenes if str(s.get("fg_element", "")).strip())
    max_gap_s, cur_gap_s = 0.0, 0.0
    for s in scenes:
        aid = str(s.get("act", "act1"))
        sec = float(s.get("edit_sec", 0) or 0)
        act_stats[aid][0] += 1
        act_stats[aid][1] += sec
        if s.get("shot_size") in ("WS", "MLS", "MS") or s.get("composition_type") in ("two_shot", "three_shot"):
            cur_gap_s = 0.0
        else:
            cur_gap_s += sec
            max_gap_s = max(max_gap_s, cur_gap_s)

    act_summary = " ｜ ".join(f"{k}: {int(v[0])}镜/{v[1]:.1f}s" for k, v in act_stats.items())
    comp_summary = " · ".join(f"{CP_CN.get(k, k)}={v}" for k, v in comp_cnt.most_common())
    mv_summary = " · ".join(f"{MV_CN.get(k, k)}={v}" for k, v in mv_cnt.most_common())
    vo_summary = (
        f"自拍 `{vo_self}镜({vo_self_s:.1f}s)` / 听者 `{vo_listener}镜({vo_listener_s:.1f}s)` / 道具 `{vo_prop}镜({vo_prop_s:.1f}s)`"
        if vo_total else "无 inner_vo"
    )
    wave = "-".join(SZ_LVL.get(s.get("shot_size", "MS"), "4") for s in scenes)

    lines = [
        f"# {cfg.get('project', '')} · {cfg.get('episode', 'EP01')} 导演分镜表（v10 完整可读版）",
        "",
        "## 中性事实体检仪表盘（仅呈客观数据，供导演与盲审结合语境判断）",
        "",
        "| 观测项 | 实测事实 |",
        "| :--- | :--- |",
        f"| **总镜数 / 总实剪时长** | `{len(scenes)} 镜` / `{total_sec:.1f}s` |",
        f"| **心声（inner_vo）画面主体分布** | {vo_summary} |",
        f"| **同人连续切（非道具）** | `{same_cuts} 次 ({same_cuts*100/n:.1f}%)`，最长连切 `{max_run} 镜` {max_span} |",
        f"| **分幕体量分布** | {act_summary} |",
        f"| **景别分布（远中 : 近特 : 微距）** | `{wide_mid*100/n:.0f}% : {close*100/n:.0f}% : {macro*100/n:.0f}%` (`{wide_mid}:{close}:{macro}`) |",
        f"| **构图多样性 / 含前景镜数** | {comp_summary} ｜ 含前景 `{fg_cnt}/{len(scenes)}` 镜 |",
        f"| **运镜分布** | {mv_summary} |",
        f"| **最长无中远景锚点间隔 / 实音回填** | `{max_gap_s:.1f}s` / `{tts_ready}` 条已测 `tts_dur` |",
        "",
        f"> **景别心电图（6全景·5中全·4中景·3中近·2近景·1微距）**：  \n> `{wave}`",
        "",
    ]

    if cfg.get("scene_axes"):
        lines.append("## 场次 180° 轴线锁定表")
        lines.append("")
        for ax in cfg["scene_axes"]:
            desc = ax.get("desc") or json.dumps(ax.get("facing_lock", {}), ensure_ascii=False)
            lines.append(f"- **{ax.get('id', 'AX')}**（`{ax.get('from_shot','')}–{ax.get('to_shot','')}`）：{desc}")
        lines.append("")

    act_titles = cfg.get("act_titles", {})
    cur_act = None
    for s in scenes:
        if s.get("act") != cur_act:
            cur_act = s.get("act")
            lines += [
                f"## {act_titles.get(cur_act, cur_act)}", "",
                "| 镜号 | 时长 | 景别 | 机位/构图 | 视线 | 运镜 | 主体、剪辑动机与完整表演动作 | 声音与台词 |",
                "| :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |",
            ]
        subj = subj_cn.get(s.get("subject", ""), s.get("subject", "").replace("prop_", "道具:"))
        tts_s = f" *(实音{s['tts_dur']:.1f}s)*" if float(s.get("tts_dur", 0) or 0) > 0 else ""
        dlg_txt = str(s.get("marked_dialogue") or s.get("dialogue") or "").strip().replace("\n", " ")
        aud = f"**{AUD_CN.get(s.get('audio_mode',''), '')}**{tts_s}<br>{dlg_txt}"
        sz = f"**{SZ_CN.get(s.get('shot_size',''),'')}**<br>`{s.get('shot_size','')}`"
        fg_mark = " *(含前景)*" if str(s.get("fg_element", "")).strip() else ""
        cam = f"{HT_CN.get(s.get('camera_height_angle',''),'')}<br>{CP_CN.get(s.get('composition_type',''),'')}{fg_mark}"
        eye = EY_CN.get(s.get("eyeline_target", ""), "-")
        raw_mv = str(s.get("camera_move", ""))
        mv = MV_CN.get(raw_mv, raw_mv)
        lines.append(f"| **{s['shot']}** | {float(s.get('edit_sec', 0) or 0):.1f}s | {sz} | {cam} | {eye} | {mv} | **{subj}**：{full_action_cell(s)} | {aud} |")

    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] 导演分镜表（v10 无截断版）已生成：{out_md} ({len(scenes)} 镜 · {total_sec:.1f}s)")


def main():
    ap = argparse.ArgumentParser(description="将 storyboard.json 渲染为完整可读中文导演分镜表")
    ap.add_argument("config", type=Path, help="storyboard.json 路径")
    ap.add_argument("--out", type=Path, default=None, help="输出 Markdown 路径（默认同目录 02_导演分镜表.md）")
    args = ap.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    out = args.out or (args.config.resolve().parent / "02_导演分镜表.md")
    render_sheet(cfg, out)


if __name__ == "__main__":
    main()
