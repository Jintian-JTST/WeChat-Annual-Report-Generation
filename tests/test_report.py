import sqlite3
import sys
import tempfile
import unittest
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from analyze import Corpus, distinctive, longest_streak, report  # noqa: E402
from load import load  # noqa: E402
from make_demo import make  # noqa: E402
from render import render  # noqa: E402

YEAR_2026 = (pd.Timestamp("2026-01-01"), pd.Timestamp("2027-01-01"))


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "demo.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_load_filters_noise_and_keeps_quote_replies(self):
        ts = int(datetime(2026, 3, 1, 12).timestamp())
        rows = [("wxid_a", "我", 1, "你好"),
                ("wxid_a", "我", 49, "[链接/文件] 这是引用回复"),
                ("wxid_a", "我", 49, "[链接/文件] 文章 https://example.com"),
                ("wxid_a", "我", 49, "[链接/文件] 报告.pdf"),
                ("wxid_a", "我", 49, '[链接/文件] 我拍了拍 "甲"'),
                ("wxid_a", "", 10000, "[系统] 撤回"),
                ("filehelper", "我", 1, "备忘"),
                ("gh_news", "公众号", 49, "推送")]
        db = sqlite3.connect(self.db)
        db.execute("CREATE TABLE messages(chat_id, chat, ts, sender, type, text)")
        db.executemany("INSERT INTO messages VALUES(?,?,?,?,?,?)", [(c, "甲", ts, s, k, x) for c, s, k, x in rows])
        db.commit()
        db.close()
        df = load(self.db)
        self.assertEqual(len(df), 4)
        self.assertEqual(sorted(df.loc[df["words_ok"], "text"]), ["你好", "这是引用回复"])

    def test_streak_and_distinctive(self):
        days = pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-02", "2026-01-03", "2026-01-05"])
        self.assertEqual(longest_streak(days), 3)
        found = distinctive(Counter({"论坛": 50, "吃饭": 50}), Counter({"吃饭": 500, "上课": 500}))
        self.assertEqual([w for w, _ in found], ["论坛"])

    def test_end_to_end(self):
        make(self.db)
        data = report(Corpus(load(self.db)), *YEAR_2026)
        sql = sqlite3.connect(self.db)
        sent = sql.execute("SELECT count(*) FROM messages WHERE sender='我' AND ts>=? AND ts<?",
                           [t.tz_localize("Asia/Shanghai").timestamp() for t in YEAR_2026]).fetchone()[0]
        sql.close()
        self.assertEqual(data["overview"]["sent"], sent)
        self.assertIsNotNone(data["previous"])
        page = render(data)
        self.assertIn("2026 微信年度报告", page)
        hidden = render(data, anonymize=True)
        for name in ["阿一", "阿二", "读书会", "球友群", "图书馆"]:
            self.assertNotIn(name, hidden)


if __name__ == "__main__":
    unittest.main()
