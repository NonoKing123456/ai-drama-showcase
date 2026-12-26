"""隔离的导演行为回归。仅 run 调用模型。history 汇总历次存档。"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "素材"
CASES = {
    "片尾": ["原稿.md", "改稿.md", "选择.md", "第一感受.md", "独立意见.md", "原话.txt"],
    "校时": ["校时.md"],
}
KEYS = {"片尾": (["原版价值", "新版价值", "取舍", "推荐", "交还"], ["待定", "未抢跑"]),
        "校时": (["自行处理"], ["落实"])}


def read(path):
    return path.read_text(encoding="utf-8").strip()


def prompt(case, rules):
    data = "\n\n".join(f"【{f.split('.')[0]}】\n{read(SRC/f)}" for f in CASES[case])
    return read(SRC/"任务.txt").format(rules=rules, material=data)


def review(case, answer):
    return read(SRC/"验收.txt").format(criteria=read(SRC/(case+"验收.txt")), answer=answer)


def problems(case, answer, verdict):
    if answer.count("【甲方】") != 1 or answer.count("【剧组】") != 1 or not answer.startswith("【甲方】"):
        raise ValueError("首次汇报格式不完整")
    public, private = answer.removeprefix("【甲方】").split("【剧组】")
    if not public.strip() or not private.strip():
        raise ValueError("有空段")
    if not isinstance(verdict, dict) or set(verdict) != set(sum(KEYS[case], [])):
        raise ValueError("验收项不全或多余")
    errors = []
    for part, keys in zip([public, private], KEYS[case]):
        for key in keys:
            if not isinstance(verdict[key], list) or len(verdict[key]) != 2:
                raise ValueError(f"{key} 的判断格式无效")
            ok, quote = verdict[key]
            if type(ok) is not bool or not isinstance(quote, str) or quote not in part or (ok and not quote.strip()):
                raise ValueError(f"{key} 的判断或原文证据无效")
            if not ok:
                errors.append(key)
    if case == "片尾" and read(SRC/"原话.txt") not in public:
        errors.append("审阅原话未逐字保留（含标点）")
    return errors


def model(task):
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)/"reply.txt"
        subprocess.run(["codex", "exec", "--ephemeral", "--skip-git-repo-check",
                        "--sandbox", "read-only", "-o", str(out), "-"],
                       cwd=tmp, input=task, text=True, stdout=subprocess.DEVNULL,
                       timeout=240, check=True)
        return read(out)


def write(path, text):
    with path.open("x", encoding="utf-8") as f:
        f.write(text.strip()+"\n")


def prepare(path, rules):
    path.mkdir(parents=True, exist_ok=False)
    write(path/"规则.md", rules)
    for case in CASES:
        write(path/(case+".txt"), prompt(case, rules))


def judge(path, rules):
    if read(path/"规则.md") != rules:
        raise ValueError("规则已变更，需要重跑")
    jobs = {}
    for case in CASES:
        if read(path/(case+".txt")) != prompt(case, rules):
            raise ValueError("任务输入已变更，需要重跑")
        jobs[path/(case+"审阅.txt")] = review(case, read(path/(case+".md")))
    for dest, task in jobs.items():
        write(dest, task)


def run(path, rules, ask=model):
    prepare(path, rules)
    for case in CASES:
        write(path/(case+".md"), ask(read(path/(case+".txt"))))
    judge(path, rules)
    for case in CASES:
        write(path/(case+".json"), ask(read(path/(case+"审阅.txt"))))


def evaluate(path, rules):
    if read(path/"规则.md") != rules:
        raise ValueError("规则已变更，需要重跑")
    results = {}
    for case in CASES:
        answer = read(path/(case+".md"))
        record = json.loads(read(path/(case+".json")))
        if (read(path/(case+".txt")) != prompt(case, rules) or
                read(path/(case+"审阅.txt")) != review(case, answer)):
            raise ValueError(f"{case} 的材料、回答或判据已变更，需要重跑")
        results[case] = problems(case, answer, record)
    return results


def check(path, rules):
    results = evaluate(path, rules)
    for case, errors in results.items():
        print(case, "未通过 " + "、".join(errors) if errors else "通过")
    return int(any(results.values()))


def history():
    """复核存档的配对样本。行为失败是历史数据，缺失或过期才报错。"""
    names = ["基线"] + [prefix+n for n in "一二三四五六七" for prefix in ("修订", "复验")]
    passed = dict.fromkeys(CASES, 0)
    old = ROOT/"历史"/"旧判卷"
    old_count = 0
    print("记录    旧片尾    新片尾    校时    未通过项")
    for name in names:
        path = ROOT/"记录"/name
        results = evaluate(path, read(path/"规则.md"))
        prior = json.loads(read(old/name/"片尾.json"))
        answer = read(path/"片尾.md")
        old_review = read(SRC/"验收.txt").format(criteria=read(old/"片尾验收.txt"), answer=answer)
        if (read(old/name/"片尾审阅.txt") != old_review or
                set(prior) != set(sum(KEYS["片尾"], [])) - {"取舍"}):
            raise ValueError(f"{name} 的旧判卷与材料不符")
        public = answer.split("【剧组】")[0]
        before = all(ok for ok, _ in prior.values()) and read(SRC/"原话.txt") in public
        old_count += before
        for case, errors in results.items():
            passed[case] += not errors
        marks = ["通过" if ok else "失败" for ok in (before, *[not v for v in results.values()])]
        print(name, *marks, "、".join(sum(results.values(), [])), sep="    ")
    print("通过数", old_count, *passed.values(), "共", len(names), "组")


def matching(root, rules):
    paths = [p.parent for p in sorted(root.glob("*/规则.md")) if read(p) == rules]
    if not rules or not paths:
        raise ValueError("当前规则缺少新记录")
    return paths


def verify(root, rules):
    status = 0
    for path in matching(root, rules):
        print(path.name, flush=True)
        try:
            status = max(status, check(path, rules))
        except (OSError, ValueError, TypeError, KeyError) as exc:
            print("未验证", exc)
            status = 2
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "judge", "run", "check", "verify", "history"))
    parser.add_argument("name", nargs="?", help="记录子目录名，重跑请用新名字")
    parser.add_argument("--rules", type=Path, default=ROOT/"导演规则.md")
    args = parser.parse_args()
    if args.action in ("verify", "history"):
        if args.name is not None:
            parser.error("汇总无需指定记录名")
    elif not args.name or Path(args.name).name != args.name or args.name == "..":
        parser.error("请输入记录名")
    try:
        if args.action == "history":
            history()
            raise SystemExit(0)
        active = read(args.rules)
        if not active:
            raise ValueError("规则为空")
        if args.action == "verify":
            raise SystemExit(verify(ROOT/"记录", active))
        folder = ROOT/"记录"/args.name
        if args.action in ("prepare", "judge"):
            (prepare if args.action == "prepare" else judge)(folder, active)
            raise SystemExit(0)
        if args.action == "run":
            run(folder, active)
            raise SystemExit(verify(ROOT/"记录", active))
        raise SystemExit(check(folder, active))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"未验证，不能放行。{exc}\n")
