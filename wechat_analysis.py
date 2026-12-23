"""微信年度报告生成器。

    python wechat_analysis.py messages.db --year 2026
    python wechat_analysis.py messages.db --year 2024 2025 2026 2022-2026 --tz Asia/Shanghai America/New_York
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import pandas as pd

from analyze import Corpus, report
from load import load
from render import render


def period(text):
    a, _, b = text.partition("-")
    return text, pd.Timestamp(datetime(int(a), 1, 1)), pd.Timestamp(datetime(int(b or a) + 1, 1, 1))


def main():
    ap = argparse.ArgumentParser(description="微信年度报告生成器")
    ap.add_argument("input", help="messages.db（SQLite）或 messages.csv")
    ap.add_argument("--year", nargs="+", type=period, default=[period(str(datetime.now().year))],
                    help="一个或多个年份，支持区间，如 2025 2022-2026")
    ap.add_argument("--tz", nargs="+", default=["Asia/Shanghai"],
                    help="时区；给多个时按作息自动判断每段时间在哪个时区")
    ap.add_argument("--out", default="reports", help="输出目录")
    ap.add_argument("--anonymize", action="store_true", help="隐去名字和聊天用词，生成可分享版本")
    a = ap.parse_args()

    print("读取并预处理……", flush=True)
    corpus = Corpus(load(a.input, a.tz))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = []
    with ProcessPoolExecutor(min(4, len(a.year))) as pool:   # 词云较慢，多份报告并行画
        for label, start, end in a.year:
            data = report(corpus, start, end)
            if data is None:
                print(f"{label}: 没有你发出的消息，跳过")
                continue
            jobs.append((label, pool.submit(render, data, a.anonymize)))
        for label, job in jobs:
            path = out / f"{label}{'-匿名' if a.anonymize else ''}.html"
            path.write_text(job.result(), encoding="utf-8")
            print(f"{label}: {path.resolve()}", flush=True)


if __name__ == "__main__":
    main()
