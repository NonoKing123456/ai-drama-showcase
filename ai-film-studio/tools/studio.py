"""仅维护项目原件、流转和决定。没有模型、网络或付费调用。"""
import argparse
import json
import os
import re
import secrets
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

PROJECTS = Path(__file__).resolve().parents[1] / "projects"
ROLES = PROJECTS.parent / "studio"
STAGES = ("剧本", "美术", "分镜", "提示词")
STOP = "样片"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    require(value.strip(), "请提供非空内容")
    return value.strip()


def original(path):
    text = Path(path).read_bytes().decode("utf-8")
    nonempty(text)
    return text


def storyboard_seconds(text, declared=None):
    """逐镜累加，旧式自由稿仍可手报总时长。"""
    lines = text.splitlines()
    headers = [i for i, line in enumerate(lines) if re.match(r"\s*(?:###|#{1,2}\s*\d+\s*·\s*\d+(?:\.\d+)?秒)", line)]
    if not headers:
        require(declared, "分镜请逐镜标时，或用 --seconds 附估时")
        return declared
    total = Decimal(0)
    for n, (i, end) in enumerate(zip(headers, headers[1:] + [len(lines)]), 1):
        shot = re.fullmatch(r"###\s+([0-9]+)\s*·\s*([0-9]+(?:\.[0-9]+)?)秒", lines[i].strip())
        require(shot and int(shot[1]) == n, f"第 {i+1} 行应为连续镜号和时长，如 ### {n:02} · 4.5秒")
        seconds = Decimal(shot[2])
        require(seconds > 0, f"镜 {n} 时长应大于零")
        require(any(x.strip() and not x.lstrip().startswith("#") for x in lines[i+1:end]),
                f"镜 {n} 缺正文")
        total += seconds
    require(declared is None or declared == total, f"分镜合计 {total} 秒，与手报不符，可省略 --seconds")
    return int(total) if total == int(total) else float(total)


def packet(s, a, content):
    if not a.role:
        return content
    role = {"brief": "创作", "blind": "初读", "impression": "复读"}[a.cmd]
    path = ROLES / current(s) / (role + ".md")
    require(path.is_file(), f"{current(s)}暂无岗位说明，请省略 --role")
    return original(path).strip() + "\n\n" + content


def current(s):
    return next((stage for stage in STAGES if stage not in s["selected"]), STOP)


def brief(s):
    require(s["consensus"], "创作共识待用户确认")
    parts = ["创作共识\n" + s["consensus"][-1]["text"]]
    for key in ("target", "limit"):
        if s[key]:
            parts.append(("目标" if key == "target" else "硬上限") + f' {s[key]} 秒')
    for stage, vid in s["selected"].items():
        draft = s["drafts"][vid]
        duration = f'（估时 {draft["seconds"]} 秒）' if draft["seconds"] else ""
        parts.append(f'{stage} {vid}{duration}\n{draft["text"]}')
    return "\n\n".join(parts)


def over_limit(s, draft):
    return s["limit"] and draft["seconds"] and draft["seconds"] > s["limit"]


def usable(s, draft):
    return draft.get("review", {}).get("result") == "ok" and not over_limit(s, draft)


def passing(s):
    return [v for v in s["active"] if usable(s, s["drafts"][v])]


def status(s):
    stage = current(s)
    lines = [f'共识 c{len(s["consensus"])} · 当前环节 {stage}' if s["consensus"] else "探索中 · 待冻结共识"]
    target = f'{s["target"]} 秒' if s["target"] else "未设"
    limit = f'{s["limit"]} 秒' if s["limit"] else "未设"
    lines.append(f"目标 {target} · 硬上限 {limit}")
    for vid in [*s["selected"].values(), *s["active"]]:
        d = s["drafts"][vid]
        action = "已选" if vid in s["selected"].values() else {
            None: "待审", "ok": "可选", "return": "底线打回"
        }[d.get("review", {}).get("result")]
        seconds = d["seconds"]
        duration = f" · 估时 {seconds} 秒" if seconds else ""
        if seconds and s["target"] and seconds > s["target"]:
            duration += f'（超目标 {seconds - s["target"]:g} 秒）'
        if over_limit(s, d):
            if "review" in d:
                action = "需修复"
            duration += "（超硬上限）"
        lines.append(f'{d["stage"]} {vid} {action}{duration}')
    if s["delegated"]:
        lines.append("已托管 " + "、".join(s["delegated"]))
    if stage == STOP:
        lines.append("文字交接完成，停在样片前。试验与生产需另行安排。")
    elif s["consensus"]:
        if s["active"] and "review" not in s["drafts"][s["active"][-1]]:
            pending = s["drafts"][s["active"][-1]].get("blind", {})
            lines.append("下一步 " + ("匿名初读" if not pending else
                         "补充审阅" if "impression" in pending else "记录第一感受"))
        elif s["failures"] >= 2:
            lines.append("连续打回，暂停重复修复，需换思路或回查上游")
        elif passing(s):
            lines.append("可由搭档选择" if stage == "提示词" or stage in s["delegated"] else "待用户选择")
        else:
            lines.append("下一步 修复底线问题" if s["active"] else "下一步 交稿")
    return "\n".join(lines)


def reset(s):
    s.update(active=[], failures=0, revisions=0)


def submit(s, a):
    stage = current(s)
    previous = s["drafts"][s["active"][-1]] if s["active"] else None
    kind = "首稿"
    if previous:
        require("review" in previous, "上一稿仍待独立审阅")
        if not usable(s, previous):
            kind = "修复"
            if s["failures"] >= 2:
                require(a.recovery, "连续打回，先说明如何换写手、重开上下文或回查上游")
                s["failures"] = 0
        else:
            kind = "改稿"
            require(s["revisions"] < 2, "已改两轮，请选现有稿或回查上游")
            require(not s["revisions"] or a.idea, "第二轮需说明遗留问题与新思路")
            s["revisions"] += 1
    require(stage != "剧本" or a.seconds, "剧本请附估时 --seconds")
    text = original(a.file)
    seconds = storyboard_seconds(text, a.seconds) if stage == "分镜" else a.seconds
    vid = f'v{len(s["drafts"]) + 1}'
    s["drafts"][vid] = dict(stage=stage, author=a.author, text=text,
                            seconds=seconds, kind=kind, idea=a.idea, recovery=a.recovery,
                            consensus=len(s["consensus"]), upstream=s["selected"].copy(),
                            previous=s["active"][-1] if previous else None)
    s["active"].append(vid)
    timing = f" · 合计估时 {seconds} 秒" if stage == "分镜" else ""
    return f"{stage} {vid} {kind}已存，待独立审阅{timing}"


def examine(s, a):
    require(s["active"], "当前环节没有稿件")
    vid = s["active"][-1]
    d = s["drafts"][vid]
    require("review" not in d, "这版已有独立审阅")
    session = d.get("blind")
    if a.cmd == "blind" and not session:
        for other in s["drafts"].values():
            require(a.reviewer != other["author"], "创作者不能署名为独立审阅者")
            require(a.reviewer != other.get("blind", {}).get("reviewer"), "请使用新的审阅上下文")
        pool = list(dict.fromkeys(passing(s) + s["active"][-2:]))
        secrets.SystemRandom().shuffle(pool)
        session = d["blind"] = dict(reviewer=a.reviewer, order=pool)
    require(session and session["reviewer"] == a.reviewer, "请由本轮匿名初读者继续")
    works = [s["drafts"][v] for v in session["order"]]
    if a.cmd == "blind":
        content = "\n\n".join(f'作品 {i}\n{work["text"]}' for i, work in enumerate(works, 1))
        return packet(s, a, content)
    if a.cmd == "impression":
        require("impression" not in session, "已记录第一感受")
        session["impression"] = a.text
        parts = []
        if len(works) > 1:
            parts.append("请按匿名编号分别判断各稿是否成立，再比较整场得失。可以并列或都不采用。")
        parts.extend(f'作品 {i} · 估时 {work["seconds"]} 秒'
                     for i, work in enumerate(works, 1) if work["seconds"])
        parts.append(brief(s))
        return packet(s, a, "\n\n".join(parts))
    require("impression" in session, "先记录第一感受")
    d["review"] = dict(result=a.result, text=original(a.file))
    s["failures"] = 0 if usable(s, d) else s["failures"] + 1
    return status(s)


def advance(s, a):
    stage = current(s)
    if a.cmd == "freeze":
        if s["consensus"]:
            require(a.reason, "更新共识需说明变更理由")
        s["consensus"].append(dict(text=original(a.file), user=a.user, reason=a.reason))
        s["selected"].clear()
        s["delegated"].clear()
        reset(s)
        return status(s)
    require(s["consensus"], "创作共识待用户确认")
    if a.cmd == "reopen":
        require(a.stage in s["selected"], "只能回到已采用的上游环节")
        for name in STAGES[STAGES.index(a.stage):]:
            s["selected"].pop(name, None)
            s["delegated"].pop(name, None)
        reset(s)
    elif a.cmd == "delegate":
        require(a.stage not in s["selected"], "该环节已经定稿")
        if a.mode == "on":
            s["delegated"][a.stage] = a.user
        else:
            s["delegated"].pop(a.stage, None)
    else:
        require(stage != STOP, "已停在样片前")
        if a.cmd == "submit":
            return submit(s, a)
        if a.cmd in ("blind", "impression", "review"):
            return examine(s, a)
        require(a.cmd == "choose" and a.version in passing(s), "只能选择本轮底线成立的版本")
        require(a.user or stage in s["delegated"] or stage == "提示词", "待用户选择或明确托管")
        s["selected"][stage] = a.version
        s["delegated"].pop(stage, None)
        reset(s)
    return status(s)


def positive(value):
    number = int(value)
    require(number > 0, "秒数应为正整数")
    return number


def parse(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    commands = parser.add_subparsers(dest="cmd", required=True)
    init = commands.add_parser("init")
    init.add_argument("--target", type=positive)
    init.add_argument("--limit", type=positive)
    for name in ("status", "log"):
        commands.add_parser(name)
    show = commands.add_parser("show")
    show.add_argument("version")
    show.add_argument("--text", action="store_true")
    freeze = commands.add_parser("freeze")
    freeze.add_argument("file")
    freeze.add_argument("--reason", type=nonempty)
    reopen = commands.add_parser("reopen")
    reopen.add_argument("stage", choices=STAGES)
    reopen.add_argument("--reason", required=True, type=nonempty)
    delegate = commands.add_parser("delegate")
    delegate.add_argument("stage", choices=STAGES[:3])
    delegate.add_argument("mode", choices=("on", "off"))
    for action in (freeze, reopen, delegate):
        action.add_argument("--user", required=True, type=nonempty)
    send = commands.add_parser("submit")
    send.add_argument("file")
    send.add_argument("--author", required=True, type=nonempty)
    send.add_argument("--seconds", type=positive)
    send.add_argument("--idea", type=nonempty)
    send.add_argument("--recovery", type=nonempty)
    impression = commands.add_parser("impression")
    review = commands.add_parser("review")
    blind = commands.add_parser("blind")
    for action in (commands.add_parser("brief"), blind, impression):
        action.add_argument("--role", action="store_true", help="随材料附当前岗位说明")
    for action in (blind, impression, review):
        action.add_argument("reviewer", type=nonempty)
    impression.add_argument("text", type=nonempty)
    review.add_argument("result", choices=("ok", "return"))
    review.add_argument("file")
    choose = commands.add_parser("choose")
    choose.add_argument("version")
    choose.add_argument("--reason", required=True, type=nonempty)
    choose.add_argument("--user", type=nonempty)
    return parser.parse_args(argv)


def run(argv=None, root=PROJECTS):
    a = parse(argv)
    name = nonempty(a.project)
    require(Path(name).name == name and name != "..", "项目名只能是一层目录名")
    folder = root / name
    require(not root.is_symlink() and not folder.is_symlink(), "项目目录不能是链接")
    path = folder / "state.json"
    if a.cmd == "init":
        folder.mkdir()
        s = dict(target=a.target, limit=a.limit, drafts={}, consensus=[], selected={},
                 delegated={}, log=[])
        reset(s)
        (folder / "探索.md").write_text("# 探索中的想法和备选方案\n", encoding="utf-8")
        output = status(s)
    else:
        require(path.is_file() and not path.is_symlink(), "找不到有效项目，请先 init")
        s = json.loads(path.read_text(encoding="utf-8"))
        if a.cmd == "status":
            return status(s)
        if a.cmd == "brief":
            return packet(s, a, brief(s))
        if a.cmd == "log":
            return json.dumps(s["log"], ensure_ascii=False, indent=2)
        if a.cmd == "show":
            if a.version.startswith("c") and a.version[1:].isdecimal():
                number = int(a.version[1:])
                require(0 < number <= len(s["consensus"]), "找不到该共识")
                record = s["consensus"][number - 1]
            else:
                require(a.version in s["drafts"], "找不到该稿")
                record = s["drafts"][a.version]
            return record["text"] if a.text else json.dumps(record, ensure_ascii=False, indent=2)
        output = advance(s, a)
    event = dict(vars(a), time=datetime.now(timezone.utc).isoformat(),
                 consensus=len(s["consensus"]), selected=s["selected"].copy())
    if a.cmd in ("submit", "blind", "impression", "review"):
        event["version"] = s["active"][-1]
    s["log"].append(event)
    with tempfile.NamedTemporaryFile("w", dir=folder, delete=False, encoding="utf-8") as tmp:
        json.dump(s, tmp, ensure_ascii=False, indent=2)
    os.replace(tmp.name, path)
    return output


if __name__ == "__main__":
    try:
        print(run())
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
