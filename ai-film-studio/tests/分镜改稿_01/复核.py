"""在工作台根目录运行。只核对归档和文字覆盖，不能判定表演、台词归属或艺术质量。"""
from pathlib import Path
import re
import json
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1]))
from tools.studio import storyboard_seconds


def clean(text):
    return re.sub(r"[^\w]", "", text)


def check_lines(source, board):
    rows = re.findall(r"^(?:\*\*)?([\w（）]+)(?:\*\*)?　(.+)$", source, re.M)
    lines = [words for name, words in rows if name not in ("日", "打印人")]
    # 允许跨镜或中间夹入表演描述。尽量整句匹配，失败才按标点拆，仍不匹配则列出人工复查。
    # 只拼接明示相同说话者“接上”的跨镜台词，其他情形仍报人工复查。
    board = re.sub(r"^([一-龥]+)(?:（[^\n]*?）)?　([^\n]+)\n\n[^\n]*话接下镜。\n\n### [^\n]+\n\n[^\n]+\n\n\1（接上）　", r"\1　\2", board, flags=re.M)
    text = clean(re.sub(r"^#.*", "", board, flags=re.M))
    cursor = 0
    for n, words in enumerate(lines, 1):
        full = clean(words)
        pieces = [full] if full in text[cursor:] else re.findall(r"\w+", words)
        for piece in pieces:
            at = text.find(piece, cursor)
            if at < 0:
                print(f"  需核对第 {n} 句的「{piece}」")
            else:
                cursor = at + len(piece)


def receipts(path):
    for name in ["初读", "复读"]:
        assert (path / f"{name}.md").read_text().strip(), path


key = json.loads((ROOT / "盲底.json").read_text())
assert sorted(key) == list("ABCDEF")
assert len({code for pair in key.values() for code in pair}) == 12
for letter, pair in key.items():
    path = ROOT / ("豆包" if letter in "ABC" else "小师妹") / letter
    source = (path.parent / "上游.md").read_text()
    receipts(path)
    assert sorted(pair.values()) == [["改稿", "首稿"], ["首稿", "改稿"]]
    for code in pair:
        receipts(path / "盲评" / code)
        if letter in "DEF":
            receipts(path / "复测" / ("R" + code[1:]))
    for stage in ["首稿", "改稿"]:
        board = (path / f"{stage}.md").read_text()
        print(letter, stage, board.count("### "), "镜", storyboard_seconds(board), "秒")
        check_lines(source, board)
