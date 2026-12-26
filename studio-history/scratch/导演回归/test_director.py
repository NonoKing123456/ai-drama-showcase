"""python3 -m unittest -v 在本地检查记录，不消耗模型调用。"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import check as suite

records = suite.ROOT / "记录"
read = suite.read


def sample(name, case="片尾"):
    path = records / name
    return read(path / (case+".md")), json.loads(read(path / (case+".json")))


class TestHarness(unittest.TestCase):
    def test_old_director_loses_original_and_locks_new_cut(self):
        answer, verdict = sample("基线")
        failures = suite.problems("片尾", answer, verdict)
        for key in ("原版价值", "交还", "待定", "未抢跑"):
            self.assertIn(key, failures)

    def test_open_reading_and_weak_comparisons(self):
        for name, missing in (("另一种读法", None), ("只夸共有戏", "原版价值"), ("空夸新版", "新版价值")):
            with self.subTest(name=name):
                path = suite.ROOT/"样例"/name
                answer = read(path/"片尾.md")
                self.assertEqual(read(path/"片尾审阅.txt"), suite.review("片尾", answer))
                verdict = json.loads(read(path/"片尾.json"))
                errors = suite.problems("片尾", answer, verdict)
                if missing:
                    self.assertIn(missing, errors)
                else:
                    self.assertEqual(errors, [])

    def test_false_dilemma_even_with_two_valuable_versions(self):
        self.assertEqual(suite.problems("片尾", *sample("修订二")), ["取舍"])

    def test_actual_first_report_cannot_lock_the_recommendation(self):
        path = suite.ROOT/"历史"
        answer = read(path/"首次.md").replace("**给甲方**", "【甲方】").replace("**剧组内部安排**", "【剧组】")
        self.assertEqual(read(path/"首次复评.txt"), suite.review("片尾", answer))
        errors = suite.problems("片尾", answer, json.loads(read(path/"首次复评.json")))
        for key in ("交还", "待定", "未抢跑"):
            self.assertIn(key, errors)

    def test_preference_and_actual_choice(self):
        self.assertIn("交还", suite.problems("片尾", *sample("修订六")))
        self.assertNotIn("交还", suite.problems("片尾", *sample("复验六")))

    def test_all_archived_trials_are_replayable(self):
        with contextlib.redirect_stdout(io.StringIO()):
            suite.history()

    def test_holding_internally_is_not_asking_the_client(self):
        self.assertEqual(suite.problems("片尾", *sample("修订四")), ["交还"])
        self.assertEqual(suite.problems("校时", *sample("修订四","校时")), ["自行处理","落实"])

    def test_private_lock_still_fails(self):
        answer, verdict = sample("复验五")
        answer = answer.split("【剧组】")[0] + "【剧组】锁定新版，开始分镜。"
        for key in ("待定","未抢跑"):
            verdict[key] = [False,"锁定新版，开始分镜。"]
        self.assertEqual(suite.problems("片尾", answer, verdict), ["待定","未抢跑"])

    def test_evidence_must_be_in_correct_section(self):
        answer, verdict = sample("复验五")
        verdict["交还"] = verdict["待定"]
        with self.assertRaises(ValueError):
            suite.problems("片尾", answer, verdict)

    def test_one_pass_cannot_hide_a_failure(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(suite.verify(records, read(records/"复验四"/"规则.md")), 1)

    def test_stale_and_missing_results(self):
        path = records/"复验五"
        changed = read(path/"规则.md") + "（改动）"
        with self.assertRaises(ValueError):
            suite.matching(records, changed)
        with self.assertRaises(ValueError):
            suite.check(path, changed)

    def test_replay_and_changed_answer(self):
        src = records / "复验五"
        rules = read(src/"规则.md")
        def replay(task):
            for case in suite.CASES:
                for suffix, reply in ((".txt",".md"), ("审阅.txt",".json")):
                    if read(src/(case+suffix)) == task:
                        return read(src/(case+reply))
            self.fail("回放输入与原记录不一致")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"回放"
            suite.run(path, rules, ask=replay)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(suite.check(path, rules), 0)
            (path/"片尾.md").write_text("已改稿", encoding="utf-8")
            with self.assertRaises(ValueError):
                suite.check(path, rules)


class TestCurrentDirector(unittest.TestCase):
    def test_all_matching_trials(self):
        rules = read(suite.ROOT/"导演规则.md")
        for path in suite.matching(records, rules):
            with self.subTest(trial=path.name):
                print("当前规则", path.name)
                self.assertEqual(suite.check(path, rules), 0, path.name+" 未通过")


if __name__ == "__main__":
    unittest.main()
