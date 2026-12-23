"""读取聊天记录并统一成一张表。

支持两种输入：
  * SQLite：表 messages(account, chat_id, chat, ts, time, sender_id, sender, type, text)，本人消息 sender 为 "我"
  * CSV：列 TalkerId, Type, IsSender, CreateTime, StrContent, NickName, Sender（旧版导出格式）
"""
import re
import sqlite3
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ME = "我"
SYSTEM_CHATS = {
    "filehelper", "weixin", "newsapp", "fmessage", "medianote", "notifymessage",
    "qqmail", "floatbottle", "notification_messages",
}
TEXT, IMAGE, VOICE, VIDEO, STICKER, LINK, CALL = 1, 3, 34, 43, 47, 49, 50
NOT_CHAT = {10000, 10002, 11000}   # 系统提示、撤回、拍一拍
LINK_PREFIX = "[链接/文件] "
FILE_EXT = r"\.(?:pdf|docx?|xlsx?|pptx?|zip|rar|7z|txt|md|csv|png|jpe?g|mp[34]|apk|exe)\s*$"


def _read_sqlite(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=60)
    df = pd.read_sql("SELECT chat_id, chat, ts, sender, type, text FROM messages", db)
    db.close()
    return df


def _read_csv(path):
    raw = pd.read_csv(path, dtype=str, on_bad_lines="skip").fillna("")
    raw = raw[raw["CreateTime"].str.isdigit() & raw["Type"].str.isdigit()]
    me = raw["IsSender"] == "1"
    other = raw["Sender"] if "Sender" in raw else raw["NickName"]
    group = raw[~me].assign(s=other[~me]).groupby("NickName")["s"].nunique()
    is_group = raw["NickName"].isin(group[group > 1].index)
    return pd.DataFrame({
        "chat_id": raw["NickName"] + np.where(is_group, "@chatroom", ""),
        "chat": raw["NickName"],
        "ts": raw["CreateTime"].astype("int64"),
        "sender": np.where(me, ME, other),
        "type": raw["Type"].astype(int),
        "text": raw["StrContent"],
    })


def _local_time(ts, me, zones):
    """把时间戳转成本地时间。给了两个时区时，按周自动判断当时人在哪里。"""
    utc = pd.to_datetime(ts, unit="s", utc=True)
    local = [utc.dt.tz_convert(z).dt.tz_localize(None) for z in zones]
    if len(zones) == 1:
        return local[0], pd.Series(False, index=ts.index)
    day = utc.dt.floor("D").dt.tz_localize(None)
    days = pd.date_range(day.min(), day.max())
    # 每个时区下，本人消息落在凌晨 3-8 点的条数；前后 7 天里哪个时区最“睡得着”就用哪个
    score = pd.DataFrame({
        i: day[me & t.dt.hour.between(3, 7)].value_counts().reindex(days, fill_value=0)
        for i, t in enumerate(local)
    }).rolling(15, center=True, min_periods=1).sum()
    total = day[me].value_counts().reindex(days, fill_value=0).rolling(15, center=True, min_periods=1).sum()
    choice = score.idxmin(axis=1).where(total >= 40).ffill().bfill().fillna(0).astype(int)
    picked = day.map(choice)
    out = local[0].copy()
    for i in range(1, len(zones)):
        out = out.where(picked != i, local[i])
    moved = choice.diff().fillna(0).ne(0).astype(int).rolling(17, center=True, min_periods=1).max().astype(bool)
    return out, day.map(moved)


def load(path, zones=("Asia/Shanghai",)):
    """返回按时间排序的 DataFrame，含列 cid, chat, ts, t(本地时间), sender, me, group, type, text, words_ok。"""
    path = Path(path)
    df = _read_csv(path) if path.suffix.lower() == ".csv" else _read_sqlite(path)
    df["text"] = df["text"].fillna("")
    df["sender"] = df["sender"].fillna("")

    cid = df["chat_id"]
    system = cid.isin(SYSTEM_CHATS) | cid.str.startswith("gh_") | cid.str.endswith(("@kefu.openim", "@weclaw"))
    df = df[~system & ~df["type"].isin(NOT_CHAT) & (df["ts"] > 1_300_000_000)]
    df = df.sort_values("ts", kind="stable").reset_index(drop=True)

    df["me"] = df["sender"] == ME
    df["group"] = df["chat_id"].str.endswith("@chatroom")
    df["t"], df["tz_unsure"] = _local_time(df["ts"], df["me"], zones)

    # 引用回复在导出里记为 49 类、标题就是回复内容；没有网址、不像文件名的按文字处理
    link = (df["type"] == LINK) & df["text"].str.startswith(LINK_PREFIX)
    title = df["text"].where(~link, df["text"].str.slice(len(LINK_PREFIX)))
    reply = link & ~title.str.contains("http", regex=False) & ~title.str.contains(FILE_EXT, flags=re.I) & (title.str.len() > 0)
    df["words_ok"] = (df["type"] == TEXT) | reply
    df.loc[reply, "text"] = title[reply]
    # “拍了拍”也以这类消息存储，不是聊天
    pat = df["words_ok"] & df["text"].str.match(r'^.{0,40}拍了拍') & (reply | (df["type"] == TEXT) & df["text"].str.contains('拍了拍 "', regex=False))
    df = df[~pat].reset_index(drop=True)
    df["me"] = df["sender"] == ME

    df["cid"] = df["chat_id"].astype("category").cat.codes
    df["chat"] = df["chat"].fillna(df["chat_id"])
    return df.drop(columns="chat_id")
