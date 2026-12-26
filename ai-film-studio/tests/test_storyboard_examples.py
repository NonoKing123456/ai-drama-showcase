"""只核对本次试写的台词与时长，艺术判断交给独立审阅。"""
import re
import unittest
from pathlib import Path

from tools.studio import storyboard_seconds

ROOT = Path(__file__).resolve().parent


class Examples(unittest.TestCase):
    def test_dialogue_and_timing(self):
        for title, source, count, seconds in (
            ("豆包", "编剧首稿_01/豆包/首稿.md", 40, 174.5),
            ("小师妹", "反向盲测_01/小师妹/实验稿.md", 42, 149.5),
        ):
            with self.subTest(title=title):
                script = (ROOT / source).read_text(encoding="utf-8")
                board = (ROOT / "分镜试跑_01" / (title + ".md")).read_text(encoding="utf-8")
                lines = re.findall(r"^(?:\*\*)?([\w（）]+)(?:\*\*)?　(.+)$", script, re.M)
                dialogue = [(name, words) for name, words in lines if name not in ("日", "打印人")]
                self.assertEqual(len(dialogue), count)
                speakers = "|".join(sorted({re.escape(name) for name, _ in dialogue}))
                self.assertEqual(re.findall(f"({speakers})「([^」]+)」", board), dialogue)
                self.assertEqual(storyboard_seconds(board), seconds)
