"""生成虚构的聊天记录库，用来试跑和测试：python tools/make_demo.py demo.db"""
import random
import sqlite3
import sys
from datetime import datetime, timedelta

FRIENDS = ["阿一", "阿二", "阿三", "阿四", "阿五", "阿六"]
GROUPS = ["读书会", "球友群"]
LINES = ["哈哈哈", "今晚吃什么", "图书馆见", "这道题你做了吗", "周末打球去", "好的", "收到", "太困了",
         "电影不错[偷笑]", "论文写完了没", "明天考试[流泪]", "ok"]


def make(path, start_year=2025, end_year=2026, per_day=40, seed=1):
    rng = random.Random(seed)
    db = sqlite3.connect(path)
    db.execute("DROP TABLE IF EXISTS messages")
    db.execute("CREATE TABLE messages(account TEXT, chat_id TEXT, chat TEXT, ts INTEGER, time TEXT,"
               " sender_id TEXT, sender TEXT, type INTEGER, text TEXT)")
    day, rows = datetime(start_year, 1, 1), []
    while day.year <= end_year:
        for _ in range(rng.randint(per_day // 2, per_day)):
            group = rng.random() < 0.4
            chat = rng.choice(GROUPS if group else FRIENDS)
            cid = f"{chat}@chatroom" if group else f"wxid_{FRIENDS.index(chat)}"
            t = day + timedelta(hours=rng.triangular(8, 25, 21), minutes=rng.random() * 30)
            for i in range(rng.randint(1, 6)):
                sender = "我" if rng.random() < 0.45 else (rng.choice(FRIENDS) if group else chat)
                kind = rng.choice([1] * 9 + [3, 47])
                text = rng.choice(LINES) if kind == 1 else ""
                ts = t + timedelta(seconds=i * rng.randint(5, 90))
                rows.append(("demo", cid, chat, int(ts.timestamp()), str(ts), "", sender, kind, text))
        day += timedelta(days=1)
    db.executemany("INSERT INTO messages VALUES(?,?,?,?,?,?,?,?,?)", rows)
    db.commit()
    db.close()
    return len(rows)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "demo.db"
    print(f"{make(out)} 条虚构消息 -> {out}")
