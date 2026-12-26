"""只用虚构的短句测试流程。所有写入都在独立临时项目里。"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools.studio import run


class Project(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.call("init", "--target", "120")
        self.file = self.root / "输入.md"
        self.file.write_text("共识原句 · 双方都想先道歉")
        self.call("freeze", self.file, "--user", "就守住这一点")

    def call(self, *args):
        return run(["样例", *map(str, args)], root=self.root)

    def send(self, text="他把第二把伞藏在门后。", *args):
        self.file.write_text(text)
        self.call("submit", self.file, "--author", "创作会话", "--seconds", 156, *args)

    def review(self, who="初读", result="ok"):
        blind = self.call("blind", who)
        self.call("impression", who, "第一感受留档")
        self.file.write_text("审阅原文 · 仍有保留")
        self.call("review", who, result, self.file)
        return blind

    def choose(self, version):
        self.call("choose", version, "--reason", "保留停顿", "--user", "用这稿")

    def test_exploration_and_confirmation(self):
        run(["另一个", "init"], self.root)
        with self.assertRaisesRegex(ValueError, "待用户确认"):
            run(["另一个", "brief"], self.root)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            run(["另一个", "freeze", str(self.file), "--user", "  "], self.root)
        self.assertEqual(error.exception.code, 2)
        self.assertTrue((self.root / "另一个" / "探索.md").exists())

    def test_initial_read(self):
        self.send()
        with self.assertRaisesRegex(ValueError, "创作者"):
            self.call("blind", "创作会话")
        result = self.call("blind", "甲")
        self.assertEqual(result, "作品 1\n他把第二把伞藏在门后。")
        with self.assertRaisesRegex(ValueError, "第一感受"):
            self.call("review", "甲", "ok", self.file)
        with self.assertRaisesRegex(ValueError, "本轮"):
            self.call("impression", "乙", "代写")
        self.assertIn("共识原句", self.call("impression", "甲", "很静"))
        with self.assertRaisesRegex(ValueError, "已记录"):
            self.call("impression", "甲", "篡改")

    def test_original_can_win(self):
        self.send()
        self.review()
        self.send("两人共撑一把伞。")
        with self.assertRaisesRegex(ValueError, "新的审阅上下文"):
            self.call("blind", "初读")
        with self.assertRaises(ValueError):
            self.choose("v2")
        pair = self.review("第二读者")
        for text in ("共撑", "门后"):
            self.assertIn(text, pair)
        for text in ("共识", "审阅原文", "创作会话", "v1", "v2"):
            self.assertNotIn(text, pair)
        self.choose("v1")
        brief = self.call("brief")
        self.assertIn("门后", brief)
        self.assertNotIn("共撑", brief)
        self.assertNotIn("审阅原文", brief)
        self.assertIn("审阅原文", self.call("show", "v2"))
        self.assertEqual(self.call("show", "v2", "--text"), "两人共撑一把伞。")
        self.assertIn("用这稿", self.call("log"))

    def test_delegation(self):
        self.send()
        self.review()
        self.call("delegate", "剧本", "on", "--user", "你选剧本")
        self.call("delegate", "剧本", "off", "--user", "还是我来")
        with self.assertRaisesRegex(ValueError, "托管"):
            self.call("choose", "v1", "--reason", "偏好")
        self.call("delegate", "剧本", "on", "--user", "交给你")
        self.call("choose", "v1", "--reason", "更克制")
        self.send("美术原稿")
        self.review("另一位")
        with self.assertRaisesRegex(ValueError, "托管"):
            self.call("choose", "v2", "--reason", "很合适")

    def test_duration(self):
        self.send()
        self.review()
        self.assertIn("超目标 36 秒", self.call("status"))
        self.choose("v1")
        self.assertIn("156 秒", self.call("brief"))
        def limited(*args):
            return run(["硬上限项目", *map(str, args)], self.root)
        limited("init", "--limit", 120)
        limited("freeze", self.file, "--user", "确定")
        limited("submit", self.file, "--author", "甲", "--seconds", 121)
        limited("blind", "乙")
        limited("impression", "乙", "有张力")
        self.assertIn("超硬上限", limited("review", "乙", "ok", self.file))
        self.assertEqual(json.loads(limited("show", "v1"))["review"]["result"], "ok")
        with self.assertRaises(ValueError):
            limited("choose", "v1", "--reason", "满意", "--user", "采用")

    def test_repair_is_separate(self):
        self.send()
        self.review("一", "return")
        with self.assertRaises(ValueError):
            self.choose("v1")
        self.send("修复稿")
        self.review("二", "return")
        with self.assertRaisesRegex(ValueError, "连续打回"):
            self.send()
        self.send("另起", "--recovery", "换上下文重做")
        self.review("三")
        self.send("改一次")
        self.review("四")
        with self.assertRaisesRegex(ValueError, "新思路"):
            self.send()
        self.send("改两次", "--idea", "动机仍不清楚，试着用道具表达")
        self.review("五")
        with self.assertRaisesRegex(ValueError, "已改两轮"):
            self.send()
        self.choose("v3")

    def test_change_consensus(self):
        self.send()
        self.review()
        self.choose("v1")
        self.call("delegate", "美术", "on", "--user", "你决定")
        self.send("美术旧稿")
        self.review("美术审阅")
        self.file.write_text("方向改变")
        with self.assertRaisesRegex(ValueError, "理由"):
            self.call("freeze", self.file, "--user", "确定改")
        self.call("freeze", self.file, "--user", "确定改", "--reason", "人物关系变了")
        self.assertIn("共识原句", self.call("show", "c1"))
        self.assertNotIn("已托管", self.call("status"))
        self.assertNotIn("门后", self.call("brief"))
        self.assertIn("方向改变", self.call("brief"))
        self.assertIn("门后", self.call("show", "v1"))
        for v in ("v1", "v2"):
            with self.assertRaises(ValueError):
                self.choose(v)

    def test_handoff_and_stop(self):
        for i, step in enumerate(["剧本", "美术", "分镜", "提示词"], 1):
            self.assertIn("当前环节 " + step, self.call("status"))
            self.send(step + "的原文")
            self.review(str(i))
            if i < 4:
                self.choose(f"v{i}")
            else:
                self.call("choose", "v4", "--reason", "按既定分镜执行")
        self.assertEqual(self.call("brief").count("的原文"), 4)
        self.assertEqual(json.loads(self.call("show", "v4"))["upstream"]["分镜"], "v3")
        with self.assertRaisesRegex(ValueError, "样片前"):
            self.send("样片")
        self.call("reopen", "美术", "--reason", "画风调整", "--user", "重做美术")
        self.assertIn("剧本的原文", self.call("brief"))
        self.assertNotIn("分镜的原文", self.call("brief"))
        with self.assertRaises(ValueError):
            self.choose("v2")

    def enter_storyboard(self):
        for i, text in enumerate(["剧本原件", "美术原件"], 1):
            self.send(text)
            self.review("上游" + str(i))
            self.choose(f"v{i}")

    def test_storyboard_roles_and_blind_order(self):
        self.enter_storyboard()
        packet = self.call("brief", "--role")
        for word in ("分镜导演", "共识原句", "剧本原件", "美术原件"):
            self.assertIn(word, packet)
        self.assertNotIn("审阅原文", packet)
        self.file.write_text("### 01 · 4.5秒\n她推开门。")
        self.call("submit", self.file, "--author", "镜头甲")
        self.review("试读")
        self.file.write_text("### 01 · 3秒\n他收起伞。")
        self.call("submit", self.file, "--author", "镜头乙")
        first = self.call("blind", "看片", "--role")
        self.assertEqual(first, self.call("blind", "看片", "--role"))
        self.assertIn("独立审片", first)
        for word in ("共识原句", "剧本原件", "美术原件", "目标 120"):
            self.assertNotIn(word, first)
        second = self.call("impression", "看片", "有些意外", "--role")
        for word in ("按标时排演", "共识原句", "剧本原件", "美术原件", "目标 120"):
            self.assertIn(word, second)
        for word in ("镜头甲", "镜头乙", "审阅原文", "v3", "v4", "新稿", "试读"):
            self.assertNotIn(word, first + second)
        order = json.loads(self.call("show", "v4"))["blind"]["order"]
        self.assertCountEqual(order, ["v3", "v4"])
        for i, vid in enumerate(order, 1):
            work = json.loads(self.call("show", vid))
            self.assertIn(f'作品 {i}\n{work["text"]}', first)
            self.assertIn(f'作品 {i} · 估时 {work["seconds"]} 秒', second)
        self.file.write_text("两稿都成立")
        self.call("review", "看片", "ok", self.file)
        self.choose("v3")
        self.assertIn("她推开门", self.call("brief"))
        self.assertNotIn("他收起伞", self.call("brief"))

    def test_storyboard_duration(self):
        self.enter_storyboard()
        self.file.write_text("### 01 · 58.1秒\n追车\n## 门口\n### 02 · 62.4秒\n等待")
        with self.assertRaisesRegex(ValueError, "手报不符"):
            self.call("submit", self.file, "--author", "甲", "--seconds", 120)
        self.assertIn("120.5 秒", self.call("submit", self.file, "--author", "甲"))
        self.assertIn("超目标 0.5 秒", self.call("status"))
        self.assertEqual(json.loads(self.call("show", "v3"))["seconds"], 120.5)

    def test_incomplete_shots(self):
        self.enter_storyboard()
        for draft in ("自由稿", "### 01 · 0秒\n无声", "### 01 · 1秒\n## 第二场",
                      "### 02 · 1秒\n走", "### 01 · 1秒\n走\n## 02 · 2秒\n停",
                      "### 01 · 1秒\n走\n### 02\n停"):
            with self.subTest(draft=draft), self.assertRaises(ValueError):
                self.file.write_text(draft)
                self.call("submit", self.file, "--author", "甲")

    def test_path_safety(self):
        (self.root / "链接").symlink_to(self.root / "样例")
        for name in ("..", "../越界", "/tmp", "链接", "."):
            with self.assertRaises(ValueError):
                run([name, "status"], self.root)
        with self.assertRaises(FileExistsError):
            self.call("init")


if __name__ == "__main__":
    unittest.main()
