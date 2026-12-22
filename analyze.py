"""从统一消息表计算一个时间段的全部指标。只做计算，不画图。"""
import math
import re
from collections import Counter

import jieba
import numpy as np
import pandas as pd

from load import CALL, IMAGE, STICKER, VIDEO, VOICE

jieba.setLogLevel(60)

SESSION_GAP = 6 * 3600   # 沉默超过 6 小时算一段新对话
EMOJI = re.compile(r"\[[^\[\]\s]{1,8}\]")
NOISE = re.compile(r"https?://\S+|@[^\s\u2005]+|wxid_\w+|<[^>]*>|\[[^\[\]]{1,12}\]")
STOP = set("""
这个 那个 一个 什么 怎么 这么 那么 这样 那样 这种 那种 这里 那里 这边 那边 哪里 哪个 为什么 这些 那些
我们 你们 他们 她们 咱们 自己 大家 别人 人家 有人 一下 一些 一点 一样 一直 一起 一次 一天
就是 不是 还是 但是 可是 只是 要是 都是 也是 这是 那是 算是 只有 所以 因为 如果 虽然 然后 而且 或者 不过
可以 可能 应该 需要 觉得 感觉 知道 看看 看到 没有 还有 不会 不能 不行 不用 不要 不了 没事
现在 今天 昨天 明天 时候 已经 之后 之前 以后 以前 刚刚 最近 目前
真的 确实 好像 好的 哈哈 哈哈哈 哈哈哈哈 嗯嗯 好吧 行吧 的话 比较 直接 其实 反正 毕竟 本来 居然 竟然
the and to of in is it for you that on this be are with at as have not but if or so me my we your can
""".split())


def tokenize(text):
    out = []
    for w in jieba.lcut(NOISE.sub(" ", text)):
        w = w.strip().lower()
        if len(w) < 2 or w in STOP:
            continue
        if re.fullmatch(r"[\u4e00-\u9fff]+", w):
            if re.fullmatch(r"(.)\1+", w):   # 哈哈、啊啊这类叠字
                continue
        elif not re.fullmatch(r"[a-z][a-z'\-]{2,}", w):
            continue
        out.append(w)
    return out


def distinctive(counts, others, top=30, min_count=5):
    """对数几率比（带 Dirichlet 先验）：counts 相比 others 明显更常用的词。"""
    prior = counts + others
    n1, n2, n0 = counts.total(), others.total(), prior.total()
    if not n1 or not n2:
        return []
    scored = []
    for w, c in counts.items():
        if c < min_count:
            continue
        a, b, p = c, others.get(w, 0), prior[w]
        delta = math.log((a + p) / (n1 + n0 - a - p)) - math.log((b + p) / (n2 + n0 - b - p))
        z = delta / math.sqrt(1 / (a + p) + 1 / (b + p))
        if z > 2:
            scored.append((z, w, c))
    return [(w, c) for z, w, c in sorted(scored, reverse=True)[:top]]


def longest_streak(dates):
    days = np.unique(np.asarray(dates, dtype="datetime64[D]")).astype(int)
    if not len(days):
        return 0
    breaks = np.flatnonzero(np.diff(days) != 1)
    return int(np.diff(np.concatenate(([-1], breaks, [len(days) - 1]))).max())


class Corpus:
    """预处理一次，多个时间段的报告共用。"""

    def __init__(self, df):
        df = df.copy()
        df["date"] = df["t"].dt.normalize()
        gap = df.groupby("cid")["ts"].diff()
        df["starts"] = gap.isna() | (gap >= SESSION_GAP)
        prev_me = df.groupby("cid")["me"].shift()
        switched = ~df["starts"] & (prev_me != df["me"])
        df["reply_s"] = gap.where(switched)
        df["first_ts"] = df.groupby("cid")["ts"].transform("min")
        self.df = df
        self.names = df.groupby("cid")["chat"].last().to_dict()
        mine = df[df["me"] & df["words_ok"]]
        self.tokens = pd.Series([tokenize(x) for x in mine["text"]], index=mine.index, dtype=object)

    def count_words(self, index):
        c = Counter()
        for toks in self.tokens.loc[index]:
            c.update(set(toks))      # 一条消息里重复只算一次
        return c

    def slice(self, start, end):
        t = self.df["t"]
        return self.df[(t >= start) & (t < end)]


def overview(d):
    mine = d[d["me"]]
    return {
        "sent": len(mine),
        "chars": int(mine["text"].str.len()[mine["words_ok"]].sum()),
        "active_days": int(mine["date"].nunique()),
        "streak": longest_streak(mine["date"]),
        "chats": int(mine["cid"].nunique()),
        "recv_private": int((~d["me"] & ~d["group"]).sum()),
        "recv_group": int((~d["me"] & d["group"]).sum()),
    }


def people(corpus, d, months, top=12, min_msgs=20):
    rows = []
    for cid, g in d[~d["group"]].groupby("cid"):
        mine = int(g["me"].sum())
        theirs = len(g) - mine
        # 双方都要说过话：单方占 95% 以上的多半是备忘录或通知
        if len(g) < min_msgs or min(mine, theirs) < 0.05 * len(g):
            continue
        starts = g[g["starts"]]
        reply_me = g.loc[g["me"], "reply_s"].dropna()
        reply_them = g.loc[~g["me"], "reply_s"].dropna()
        monthly = g.groupby(g["t"].dt.to_period("M")).size().reindex(months, fill_value=0)
        rows.append({
            "cid": cid, "name": corpus.names[cid], "total": len(g), "mine": mine, "theirs": theirs,
            "days": int(g["date"].nunique()), "streak": longest_streak(g["date"]),
            "i_start": float(starts["me"].mean()) if len(starts) >= 5 else None,
            "my_reply": float(reply_me.median()) if len(reply_me) >= 5 else None,
            "their_reply": float(reply_them.median()) if len(reply_them) >= 5 else None,
            "night": int((g["t"].dt.hour < 5).sum()),
            "monthly": monthly.tolist(),
        })
    rows.sort(key=lambda r: (r["days"], r["total"]), reverse=True)
    return rows[:top], rows


def groups(corpus, d, months, top=10):
    g = d[d["group"]]
    mine = g[g["me"]].groupby("cid").size().sort_values(ascending=False).head(top)
    out = []
    for cid, n in mine.items():
        x = g[g["cid"] == cid]
        speakers = x[x["sender"] != ""].groupby("sender").size().sort_values(ascending=False)
        monthly = x.groupby(x["t"].dt.to_period("M")).size().reindex(months, fill_value=0)
        out.append({
            "name": corpus.names[cid], "mine": int(n), "total": len(x),
            "rank": list(speakers.index).index("我") + 1, "speakers": len(speakers),
            "monthly": monthly.tolist(),
        })
    return out


def words(corpus, d, ranked):
    mine = d[d["me"] & d["words_ok"]]
    here = corpus.count_words(mine.index)
    rest = corpus.count_words(corpus.tokens.index.difference(mine.index))
    short = mine["text"].str.strip()
    short = short[(short.str.len().between(2, 12)) & ~short.str.fullmatch(r"(\[[^\]]*\]\s*)+") & ~short.str.startswith("<")]
    emoji = Counter()
    for x in mine["text"]:
        emoji.update(EMOJI.findall(x))

    private = mine[~mine["group"]]
    all_private = corpus.count_words(private.index)
    per_person = []
    for r in ranked[:8]:
        inside = corpus.count_words(private.index[private["cid"] == r["cid"]])
        found = distinctive(inside, all_private - inside, top=20, min_count=4)
        own = r["name"].lower()   # 对方自己的名字不算
        found = [(w, c) for w, c in found if w not in own][:10]
        if found:
            per_person.append({"name": r["name"], "words": found})
    return {
        "top": here.most_common(30),
        "distinctive": distinctive(here, rest) if rest else [],
        "phrases": [(k, int(v)) for k, v in short.value_counts().head(15).items() if v >= 3],
        "emoji": emoji.most_common(12),
        "per_person": per_person,
    }


def report(corpus, start, end):
    """[start, end) 时间段的报告数据。"""
    d = corpus.slice(start, end)
    mine = d[d["me"]]
    if mine.empty:
        return None
    first, last = d["t"].iloc[[0, -1]] if d["t"].is_monotonic_increasing else (d["t"].min(), d["t"].max())
    months = pd.period_range(first, last, freq="M")
    years = sorted(mine["t"].dt.year.unique())
    single = len(years) == 1
    out = {"first": first, "last": last, "years": [int(y) for y in years], "months": [str(m) for m in months]}
    out["overview"] = overview(d)

    out["previous"] = None
    if single and corpus.df["t"].min() < start:
        # 和上一年的同一段日期比，今年没过完时也可比
        back = pd.DateOffset(years=1)
        p = corpus.slice(start - back, last - back + pd.Timedelta(seconds=1))
        if p["me"].sum() >= 100:
            out["previous"] = overview(p)

    out["daily"] = {k.date(): int(v) for k, v in mine.groupby("date").size().items()}
    grid = np.zeros((7, 24), dtype=int)
    np.add.at(grid, (mine["t"].dt.weekday, mine["t"].dt.hour), 1)
    out["grid"] = grid.tolist()
    month = d["t"].dt.to_period("M")
    out["monthly"] = {
        key: month[mask].value_counts().reindex(months, fill_value=0).tolist()
        for key, mask in (("我发到私聊", d["me"] & ~d["group"]), ("我发到群聊", d["me"] & d["group"]))
    }

    night = mine[mine["t"].dt.hour < 5]
    latest = None
    # “睡得最晚”：从凌晨 2 点前一直聊下来（间隔不超过 90 分钟），之后至少 4 小时没再发消息
    own = mine.sort_values("t")
    block = (own["t"].diff().dt.total_seconds() > 90 * 60).cumsum()
    began = own.groupby(block)["t"].transform("min")
    asleep = own["t"].diff(-1).dt.total_seconds() <= -4 * 3600
    bed = own[asleep & (own["t"].dt.hour < 9) & (began <= own["date"] + pd.Timedelta(hours=2))]
    if len(bed):
        row = bed.loc[(bed["t"] - bed["date"]).idxmax()]
        latest = {"t": row["t"], "name": corpus.names[row["cid"]], "group": bool(row["group"])}
    busiest = mine.groupby("date").size()
    out["moments"] = {
        "busiest_day": busiest.idxmax(), "busiest_count": int(busiest.max()),
        "nights": int(night["date"].nunique()), "latest": latest,
        "kinds": {name: int((mine["type"] == k).sum()) for name, k in
                  (("图片", IMAGE), ("表情包", STICKER), ("语音", VOICE), ("视频", VIDEO), ("通话", CALL))},
    }

    top, ranked = people(corpus, d, months)
    out["people"] = top
    out["night_friend"] = max(ranked, key=lambda r: r["night"], default=None)
    out["groups"] = groups(corpus, d, months)

    out["new_friends"], out["faded"] = [], []
    if single and corpus.df["t"].min() < start:
        new = d[~d["group"] & (d["first_ts"] >= d["ts"].iloc[0])]
        new = new.groupby("cid").agg(total=("ts", "size"), mine=("me", "sum"), since=("t", "min"))
        new = new[(new["total"] >= 50) & (new["mine"] >= 10)].sort_values("total", ascending=False).head(8)
        out["new_friends"] = [{"name": corpus.names[c], "total": int(r.total), "since": r.since} for c, r in new.iterrows()]

        length = last - start
        prev = corpus.slice(start - pd.DateOffset(years=1), start)
        before = prev[~prev["group"]].groupby("cid").size().sort_values(ascending=False).head(15)
        now = d[~d["group"]].groupby("cid").size()
        scale = length / pd.Timedelta(days=365)
        out["faded"] = [{"name": corpus.names[c], "before": int(n), "now": int(now.get(c, 0))}
                        for c, n in before.items() if n >= 100 and now.get(c, 0) < 0.2 * n * scale][:8]

    out["words"] = words(corpus, d, top)

    out["by_year"] = []
    if not single:
        for y in years:
            x = d[d["t"].dt.year == y]
            top5, _ = people(corpus, x, pd.period_range(f"{y}-01", f"{y}-12", freq="M"), top=5)
            out["by_year"].append({"year": int(y), **overview(x), "friends": [r["name"] for r in top5]})
    return out
