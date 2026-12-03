#!/usr/bin/env python3
"""单集流水线状态机与熔断事故单 CLI（v9.2）：
仅维护 pipeline_state.json（阶段锁、上游文件 SHA256、HITL 人类拍板戳、跨阶段回退队列、熔断事故单），
严禁冗余存储任何镜头级动态资产（镜头级数据仍归 epXX_state.json 唯一管理）。
"""
import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

STAGES = [
    "stage1_script", "stage2_storyboard", "stage3_pack_prompts",
    "stage4_h3_video", "stage5_post_edit",
]
HITL_GATES = ["hitl1_script", "hitl2_storyboard", "hitl3_roughcut"]


def now_iso() -> str:
    return dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def sha256_file(p: Path) -> str:
    if not p.exists() or not p.is_file():
        return ""
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def state_file(ep_dir: Path) -> Path:
    return ep_dir / "pipeline_state.json"


def load_state(ep_dir: Path) -> dict:
    sf = state_file(ep_dir)
    if not sf.exists():
        sys.exit(f"[FAIL] 未找到 {sf}，请先运行: pipeline_cli.py init {ep_dir} --episode EPXX")
    return json.loads(sf.read_text(encoding="utf-8"))


def save_state(ep_dir: Path, st: dict) -> None:
    st["updated_at"] = now_iso()
    sf = state_file(ep_dir)
    sf.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_init(args: argparse.Namespace) -> None:
    ep_dir = args.ep_dir.resolve()
    ep_dir.mkdir(parents=True, exist_ok=True)
    sf = state_file(ep_dir)
    if sf.exists() and not args.force:
        print(f"[INFO] {sf} 已存在（如需重置请加 --force）")
        return
    st = {
        "schema_version": "v9.2",
        "episode": args.episode,
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "stages": {s: {"status": "pending", "rounds": 0, "note": "", "report": "", "updated_at": ""} for s in STAGES},
        "hitl": {g: {"approved": False, "approved_at": "", "note": "", "artifact_sha": ""} for g in HITL_GATES},
        "rollback_queue": [],
        "escalations": [],
    }
    save_state(ep_dir, st)
    print(f"[OK] 初始化流水线状态机 -> {sf}")


def cmd_status(args: argparse.Namespace) -> None:
    st = load_state(args.ep_dir.resolve())
    print(f"=== Pipeline Status: {st['episode']} ({st['schema_version']}) ===")
    for s in STAGES:
        info = st["stages"].get(s, {})
        print(f"  - {s:18s}: {info.get('status','?'):15s} (rounds={info.get('rounds',0)}) {info.get('note','')}")
    print("--- HITL Gates ---")
    for g in HITL_GATES:
        h = st["hitl"].get(g, {})
        mark = "APPROVED" if h.get("approved") else "WAITING"
        print(f"  - {g:18s}: {mark:10s} {h.get('approved_at','')} {h.get('note','')}")
    rb = [x for x in st.get("rollback_queue", []) if x.get("status") == "open"]
    if rb:
        print(f"--- Open Rollbacks ({len(rb)}) ---")
        for item in rb:
            print(f"  ! [{item.get('id', '?')}] {item['from_stage']} -> {item['to_stage']} shots={item['shots']} : {item['reason']}")
    esc = st.get("escalations", [])
    if esc:
        print(f"--- Escalations ({len(esc)}) ---")
        for e in esc[-3:]:
            print(f"  * [{e['timestamp']}] {e['stage']} -> {e['report']}")


def cmd_set_stage(args: argparse.Namespace) -> None:
    ep_dir = args.ep_dir.resolve()
    st = load_state(ep_dir)
    st["stages"][args.stage] = {
        "status": args.status,
        "rounds": args.rounds,
        "note": args.note,
        "report": args.report,
        "updated_at": now_iso(),
    }
    save_state(ep_dir, st)
    print(f"[OK] {args.stage} -> {args.status} (rounds={args.rounds})")


def cmd_approve(args: argparse.Namespace) -> None:
    ep_dir = args.ep_dir.resolve()
    st = load_state(ep_dir)
    sha = sha256_file(args.artifact.resolve()) if args.artifact else ""
    st["hitl"][args.gate] = {
        "approved": True,
        "approved_at": now_iso(),
        "note": args.note,
        "artifact_sha": sha,
    }
    save_state(ep_dir, st)
    print(f"[OK] HITL {args.gate} APPROVED (sha={sha or 'n/a'})")


def cmd_rollback(args: argparse.Namespace) -> None:
    ep_dir = args.ep_dir.resolve()
    st = load_state(ep_dir)
    shots = [x.strip().upper() for x in args.shots.split(",") if x.strip()]
    entry = {
        "id": f"RB{len(st['rollback_queue']) + 1:02d}",
        "timestamp": now_iso(),
        "from_stage": args.from_stage,
        "to_stage": args.to_stage,
        "shots": shots,
        "reason": args.reason,
        "status": "open",
    }
    st["rollback_queue"].append(entry)
    save_state(ep_dir, st)
    print(f"[OK] 已登记跨阶段回退 {entry['id']}: {args.from_stage} -> {args.to_stage} ({shots})")


def cmd_resolve_rollback(args: argparse.Namespace) -> None:
    ep_dir = args.ep_dir.resolve()
    st = load_state(ep_dir)
    if not args.all and not args.id:
        sys.exit("[FAIL] 请通过 --id RBxx 指定待结案回退单，或使用 --all 全部结案")
    queue = st.get("rollback_queue", [])
    resolved_ids: list[str] = []
    ts = now_iso()
    if args.all:
        for item in queue:
            if item.get("status") != "resolved":
                item["status"] = "resolved"
                item["resolved_at"] = ts
                if args.note:
                    item["resolved_note"] = args.note
                resolved_ids.append(str(item.get("id", "?")))
    else:
        target_id = args.id.strip().upper()
        matched = [item for item in queue if str(item.get("id", "")).upper() == target_id]
        if not matched:
            sys.exit(f"[FAIL] 未找到回退单 `{args.id}`")
        for item in matched:
            item["status"] = "resolved"
            item["resolved_at"] = ts
            if args.note:
                item["resolved_note"] = args.note
            resolved_ids.append(str(item.get("id", target_id)))
    save_state(ep_dir, st)
    print(f"[OK] 已结案回退单 ({len(resolved_ids)}): {', '.join(resolved_ids) if resolved_ids else '(无未结案条目)'}")


def cmd_escalate(args: argparse.Namespace) -> None:
    ep_dir = args.ep_dir.resolve()
    st = load_state(ep_dir)
    esc_dir = ep_dir / "escalations"
    esc_dir.mkdir(parents=True, exist_ok=True)
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    md_path = esc_dir / f"{args.stage}_{ts}.md"
    body = args.details_file.read_text(encoding="utf-8") if args.details_file else args.summary
    md_path.write_text(
        f"# 熔断事故单 · {st['episode']} · {args.stage}\n\n"
        f"- **触发时间**：{now_iso()}\n"
        f"- **已耗轮次**：{args.rounds}\n"
        f"- **判定结论**：`CIRCUIT_BREAKER_OPEN`（连续返工仍未达标，请人工排查生产线/规范/上游资产）\n\n"
        f"## 缺陷与根因摘要\n\n{body}\n",
        encoding="utf-8",
    )
    rel = str(md_path.relative_to(ep_dir)).replace("\\", "/")
    st["stages"][args.stage] = {
        "status": "circuit_breaker", "rounds": args.rounds,
        "note": args.summary[:120], "report": rel, "updated_at": now_iso(),
    }
    st["escalations"].append({"timestamp": now_iso(), "stage": args.stage, "rounds": args.rounds, "report": rel})
    save_state(ep_dir, st)
    print(f"[CIRCUIT_BREAKER] 已生成事故单 -> {md_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description="红果 AI 短剧 v9.2 流水线状态机 CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("ep_dir", type=Path)
    p_init.add_argument("--episode", required=True)
    p_init.add_argument("--force", action="store_true")
    p_init.set_defaults(func=cmd_init)

    p_st = sub.add_parser("status")
    p_st.add_argument("ep_dir", type=Path)
    p_st.set_defaults(func=cmd_status)

    p_set = sub.add_parser("set-stage")
    p_set.add_argument("ep_dir", type=Path)
    p_set.add_argument("--stage", choices=STAGES, required=True)
    p_set.add_argument("--status", choices=["pending", "in_progress", "passed", "wait_director", "circuit_breaker", "blocked_upstream"], required=True)
    p_set.add_argument("--rounds", type=int, default=1)
    p_set.add_argument("--note", default="")
    p_set.add_argument("--report", default="")
    p_set.set_defaults(func=cmd_set_stage)

    p_app = sub.add_parser("approve")
    p_app.add_argument("ep_dir", type=Path)
    p_app.add_argument("--gate", choices=HITL_GATES, required=True)
    p_app.add_argument("--note", default="")
    p_app.add_argument("--artifact", type=Path, default=None)
    p_app.set_defaults(func=cmd_approve)

    p_rb = sub.add_parser("rollback")
    p_rb.add_argument("ep_dir", type=Path)
    p_rb.add_argument("--from-stage", choices=STAGES, required=True)
    p_rb.add_argument("--to-stage", choices=STAGES, required=True)
    p_rb.add_argument("--shots", required=True)
    p_rb.add_argument("--reason", required=True)
    p_rb.set_defaults(func=cmd_rollback)

    p_rrb = sub.add_parser("resolve-rollback")
    p_rrb.add_argument("ep_dir", type=Path)
    p_rrb.add_argument("--id", default="", help="指定结案的回退单号，如 RB01")
    p_rrb.add_argument("--all", action="store_true", help="结案全部未结案的回退单")
    p_rrb.add_argument("--note", default="", help="可选结案备注")
    p_rrb.set_defaults(func=cmd_resolve_rollback)

    p_esc = sub.add_parser("escalate")
    p_esc.add_argument("ep_dir", type=Path)
    p_esc.add_argument("--stage", choices=STAGES, required=True)
    p_esc.add_argument("--rounds", type=int, default=2)
    p_esc.add_argument("--summary", default="达到最大冷审轮次仍未通过")
    p_esc.add_argument("--details-file", type=Path, default=None)
    p_esc.set_defaults(func=cmd_escalate)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
