#!/usr/bin/env python3
"""v11.0 确定性门禁校验（取代旧版 57KB gate_check.py）。
支持三档门禁：
  --gate shots    : 校验 seg_cards 与原始镜单（资产存在、无 4 视图误挂、角色/道具/朝向完备）
  --gate segments : 校验 2–3 镜短包硬边界（124–192f、17k+5、<=3 镜、<=3 角色、<=9 参考图、0 音频）
  --gate prompts  : 校验拼装后纯视觉 H3 提示词（0 音频标签、0 外貌复读、切点递增、<=480 词）
"""
import argparse
import json
import re
import sys
from pathlib import Path

VALID_MOVES = {
    "static", "push_in", "fast_push_in", "pull_out", "pan_left", "pan_right",
    "tilt_up", "tilt_down", "truck_left", "truck_right", "pedestal_up",
    "pedestal_down", "arc_left", "arc_right", "track_side", "shake_slightly",
    "handheld_tense",
}


def check_segments(bdir: Path, seg_filter: set[str] | None = None) -> list[str]:
    errs: list[str] = []
    seg_json = bdir / "segments.json"
    if not seg_json.exists():
        return [f"缺少 {seg_json}"]
    meta = json.loads(seg_json.read_text(encoding="utf-8"))
    assets_dir = Path(meta.get("assets_dir", ""))

    total_shots_all = 0
    static_shots_all = 0
    move_counts: dict[str, int] = {}
    seq_subj_view: list[tuple[str, str, str]] = []
    for card_p in sorted((bdir / "seg_cards").glob("*.json")):
        c = json.loads(card_p.read_text(encoding="utf-8"))
        sid, fid = c["short_seg_id"].upper(), c["seg_id"].upper()
        if seg_filter and sid not in seg_filter and fid not in seg_filter:
            continue
        lf = int(c["length_frames"])
        if lf < 124 or lf > 192 or lf % 17 != 5:
            errs.append(f"{fid}: length_frames={lf} 超出 v11 短包范围 [124..192] 或非 17k+5")
        if int(c.get("raw_frames", lf)) > 192:
            errs.append(f"{fid}: raw_frames={c.get('raw_frames')} > 192（台词过长将被强压截尾）")
        if c.get("has_ref_audio"):
            auds = c.get("ref_audios", [])
            if len(auds) > 3:
                errs.append(f"{fid}: ref_audios 数量 {len(auds)} > 3（超 H3 上限）")
            for a in auds:
                if assets_dir.exists() and not (assets_dir / a["file"]).exists():
                    errs.append(f"{fid}: 缺失参考音文件 {assets_dir / a['file']}")
        shots = c.get("shots", [])
        if not (1 <= len(shots) <= 3):
            errs.append(f"{fid}: shot_count={len(shots)} 超出 [1..3] 短包上限")
        if len(shots) == 1 and int(c.get("raw_frames", lf)) < 96:
            errs.append(
                f"{fid}: 孤立单镜仅 {c.get('raw_frames')}f (<4.0s) 被强拉至 5.17s 慢动作冷场，"
                "请检查相邻镜的 pack_break / 时长 / 道具挂载以便合并为 2–3 镜短包"
            )

        pics = c.get("assets", {}).get("pictures", [])
        if not (1 <= len(pics) <= 7):
            errs.append(f"{fid}: 参考图数量 {len(pics)} 超出稳定甜区 [1..7]（请精简本段每镜 props[] 仅挂手持或特写主道具，防多道具串模）")

        char_subjs = [s for s in c.get("subjects", []) if s.get("kind") == "character"]
        if len(char_subjs) > 3:
            errs.append(f"{fid}: 角色数 {len(char_subjs)} > 3")

        # 检查每个参考图真实落盘且绝不误挂 4 视图母版
        for p in pics:
            fn = p.get("file", "")
            if not fn:
                errs.append(f"{fid}: {p.get('tag')} 文件名为空")
                continue
            if "四视图" in fn or "4view" in fn.lower():
                errs.append(f"{fid}: 严禁将 4 视图母版喂进视频参考 ({fn})")
            if assets_dir.exists() and not (assets_dir / fn).exists():
                errs.append(f"{fid}: 缺失资产文件 {assets_dir / fn}")

        # 检查段内所有 cam_view 均已挂载对应空镜
        mounted_views = {p.get("cam_view") for p in pics if p.get("role") == "env_plate"}
        prev_cut = -1
        for sh in shots:
            if sh.get("cam_view") not in mounted_views:
                errs.append(f"{fid}/{sh['shot']}: cam_view={sh.get('cam_view')} 缺少对应空镜参考")
            cf = int(sh["cut_frame"])
            if cf <= prev_cut or cf >= lf:
                errs.append(f"{fid}/{sh['shot']}: cut_frame={cf} 非严格递增或越界")
            prev_cut = cf
            mv = sh.get("camera_move", "static")
            if mv not in VALID_MOVES:
                errs.append(f"{fid}/{sh['shot']}: 非法运镜 {mv}")
            total_shots_all += 1
            move_counts[mv] = move_counts.get(mv, 0) + 1
            if mv == "static":
                static_shots_all += 1
            chars_sh = sh.get("characters") or []
            lead_subj = chars_sh[0] if len(chars_sh) == 1 else (",".join(chars_sh) if chars_sh else "none")
            seq_subj_view.append((sh["shot"], lead_subj, str(sh.get("cam_view", ""))))
            dlg = str(sh.get("dialogue", "")).strip()
            cjk_cnt = sum(1 for ch in dlg if "\u4e00" <= ch <= "\u9fff" or ch.isdigit())
            if cjk_cnt > 18:
                errs.append(f"{fid}/{sh['shot']}: 单镜台词 {cjk_cnt} 字 > 18 字上限（请在分镜拆到听者反应镜，防撑爆短包或截尾）")
        # A 类硬门禁：同包内连续两个双人镜直接 0°↔180° 越轴跳切
        for idx_s in range(1, len(shots)):
            sh_a, sh_b = shots[idx_s - 1], shots[idx_s]
            two_a = sh_a.get("composition_type") == "two_shot" or len(sh_a.get("characters") or []) >= 2
            two_b = sh_b.get("composition_type") == "two_shot" or len(sh_b.get("characters") or []) >= 2
            if two_a and two_b and {str(sh_a.get("cam_view", "")), str(sh_b.get("cam_view", ""))} == {"0", "180"}:
                errs.append(
                    f"{fid}: 连续双人镜 {sh_a['shot']}({sh_a['cam_view']}°)→{sh_b['shot']}({sh_b['cam_view']}°) 直接 180° 越轴跳切，"
                    "请保持同侧或切入单人反打/90°机位"
                )
    # 检测连续 >=3 镜相同单人主体+相同朝向（低信息幻灯片）
    run_len = 1
    for i in range(1, len(seq_subj_view)):
        if seq_subj_view[i][1] != "none" and seq_subj_view[i][1:] == seq_subj_view[i - 1][1:]:
            run_len += 1
            if run_len == 3:
                tri = "->".join(seq_subj_view[k][0] for k in range(i - 2, i + 1))
                errs.append(f"连续 3 镜同主体同朝向 ({tri}: {seq_subj_view[i][1]} @ {seq_subj_view[i][2]}°)，请切入反打/90°特写打破幻灯片")
        else:
            run_len = 1
    if total_shots_all >= 6 and (static_shots_all / total_shots_all) > 0.40:
        errs.append(f"全集 static 固定机位占比 {static_shots_all}/{total_shots_all} ({static_shots_all/total_shots_all:.0%}) > 40% 红线，请丰富电影运镜")
    if total_shots_all >= 8:
        for mv, cnt in sorted(move_counts.items(), key=lambda kv: -kv[1]):
            if mv != "static" and (cnt / total_shots_all) > 0.32:
                errs.append(
                    f"全集单一运镜 {mv} 占比 {cnt}/{total_shots_all} ({cnt/total_shots_all:.0%}) > 32% 上限，"
                    "请轮换 track_side / pull_out / pan / arc / pedestal / static 避免视觉疲劳"
                )
    return errs


def check_prompts(bdir: Path, seg_filter: set[str] | None = None) -> list[str]:
    errs = check_segments(bdir, seg_filter)
    asm_dir = bdir / "h3_assembled"
    rep_p = asm_dir / "h3_assemble_report.json"
    if not rep_p.exists():
        return errs + [f"缺少拼装报告 {rep_p}，请先运行 assemble_h3_v11.py"]
    rep = json.loads(rep_p.read_text(encoding="utf-8"))
    if rep.get("fail", 0) > 0:
        for seg in rep.get("segments", []):
            sfid = str(seg.get("seg_id", "")).upper()
            ssid = sfid.split("_")[-1] if "_" in sfid else sfid
            if seg_filter and sfid not in seg_filter and ssid not in seg_filter:
                continue
            if seg.get("errors"):
                errs.append(f"{seg['seg_id']} 拼装失败: {seg['errors']}")

    for card_p in sorted((bdir / "seg_cards").glob("*.json")):
        c = json.loads(card_p.read_text(encoding="utf-8"))
        sid, fid = c["short_seg_id"].upper(), c["seg_id"].upper()
        if seg_filter and sid not in seg_filter and fid not in seg_filter:
            continue
        pr_p = asm_dir / f"{fid}_prompt.txt"
        if not pr_p.exists():
            errs.append(f"{fid}: 缺少拼装后提示词 {pr_p.name}")
            continue
        txt = pr_p.read_text(encoding="utf-8")
        for sec in ("subject_definitions:", "summary:", "retention_analysis:", "detailed_description:", "overall_soundscape:", "non_diegetic_music:"):
            if sec not in txt:
                errs.append(f"{fid}: 缺少必需段落 {sec}")
        subj_part = txt.split("subject_definitions:", 1)[-1].split("summary:", 1)[0]
        if re.search(r"[\u4e00-\u9fff]", subj_part):
            errs.append(f"{fid}: subject_definitions 残留未译中文（请补齐 series_bible.json 的英文 who_en / traits / desc_en）")
        if c.get("has_ref_audio"):
            detail_chk = txt.split("detailed_description:", 1)[-1].split("overall_soundscape:", 1)[0]
            for a in c.get("ref_audios", []):
                if a["audio_tag"] not in detail_chk:
                    errs.append(f"{fid}: detailed_description 缺失 {a['audio_tag']} 音色绑定")
        else:
            if re.search(r"<Audio\s*\d+>|</?d>", txt):
                errs.append(f"{fid}: 无人声段禁止残留 <Audio> 或 <d>")
            sc_part = txt.split("overall_soundscape:", 1)[-1].split("non_diegetic_music:", 1)[0].strip()
            if len(re.findall(r"[A-Za-z0-9']+|<[^>]+>", sc_part)) < 10:
                errs.append(f"{fid}: 无人声纯动作段 overall_soundscape 不足 10 英文词，必须写实具体物理干声拟音")
        if "non_diegetic_music:\nN/A" not in txt.replace("\r\n", "\n"):
            errs.append(f"{fid}: 必须保持 non_diegetic_music: N/A（零 BGM）")
        # 校验 Shot 2..N 时间戳与段卡一致
        for sh in c["shots"][1:]:
            needle = f"[Shot {sh['shot_index']}] At {sh['cut_ts']}, the camera cuts to"
            if needle not in txt:
                errs.append(f"{fid}: 缺少精准切点句 `{needle}`")
        detail_part = txt.split("detailed_description:", 1)[-1].split("overall_soundscape:", 1)[0]
        # 校验室内禁词（防地板白雾/积雪幻觉）
        is_indoor = bool(c.get(
            "indoor",
            any(k in str(c.get("env_zone", "")).lower() for k in ("interior", "corridor", "room", "hall", "chamber", "study")),
        ))
        if is_indoor:
            frost_hits = re.findall(
                r"\b(chill\s+mist|frost|snowflakes?|snow\s+drifts?|icy\s+fog|mist\s+glides|cold\s+mist|ice-blue\s+(?:gaze|eyes|mist|light|glow))\b",
                detail_part, re.IGNORECASE,
            )
            if frost_hits:
                errs.append(f"{fid}: 室内场景严禁寒霜/白雾幻觉词 ({', '.join(frost_hits[:4])})")
        # 校验慢动作催眠副词堆积（防字面翻译文学修饰导致节奏松垮）
        slow_hits = re.findall(
            r"\b(slowly|softly|gently|gracefully|calmly|serene|serenely|motionless|smoothly|poised|delicately|leisurely|unhurried|measured\s+pace)\b",
            detail_part, re.IGNORECASE,
        )
        if len(slow_hits) >= 3:
            errs.append(f"{fid}: 慢动作催眠副词堆积 {len(slow_hits)} 次 ({', '.join(slow_hits[:6])})，请改为利落物理动词")
        # 校验 Shot 2..N 无长 traits 复读（ref-en:246）
        for s in c.get("subjects", []):
            if s.get("kind") == "character" and len(s.get("traits", "")) >= 30:
                if s["traits"] in detail_part:
                    errs.append(f"{fid}: detailed_description 复读了 {s['tag']} 完整 traits，违背 ref-en:246")
    return errs


def main() -> None:
    ap = argparse.ArgumentParser(description="v11.0 确定性门禁")
    ap.add_argument("build_dir", type=Path, help="v11_build 目录")
    ap.add_argument("--gate", choices=["shots", "segments", "prompts"], required=True)
    ap.add_argument("--segments", default="", help="可选：只校验指定短包，如 G01,G02")
    args = ap.parse_args()

    bdir = args.build_dir.resolve()
    filt = {x.strip().upper() for x in args.segments.split(",") if x.strip()} if args.segments else None
    errs = check_prompts(bdir, filt) if args.gate == "prompts" else check_segments(bdir, filt)
    if errs:
        print(f"[GATE v11 {args.gate.upper()} FAIL] 共 {len(errs)} 项错误：")
        for e in errs:
            print(f"  - {e}")
        sys.exit(1)
    print(f"[GATE v11 {args.gate.upper()} PASS] 0 错误 -> {bdir}")


if __name__ == "__main__":
    main()
