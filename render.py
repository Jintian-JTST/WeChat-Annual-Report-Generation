"""把 analyze.report() 的结果画成一个不依赖网络的单文件 HTML（图表是内嵌 SVG）。"""
import html
from datetime import date, timedelta

# 配色：蓝 / 橙两个分类色 + 蓝色单色阶（深浅表示多少）
CSS = """
:root{color-scheme:light;--page:#f9f9f9;--card:#fff;--ink:#191919;--ink2:#666;--grid:#e7e7e7;
--s1:#257de0;--s2:#f47230;--h0:#efefef;--h1:#b6d5f8;--h2:#6aabf1;--h3:#257de0;--h4:#0f4a96}
@media(prefers-color-scheme:dark){:root{color-scheme:dark;--page:#0b0b0b;--card:#191919;--ink:#efefef;--ink2:#9c9c9c;--grid:#303030;
--s1:#338ced;--s2:#e76624;--h0:#262626;--h1:#0f4a96;--h2:#2370cd;--h3:#519ced;--h4:#b6d5f8}}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--ink);font:15px/1.6 system-ui,-apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
main{max-width:880px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:30px;margin:0}h2{font-size:18px;margin:0 0 4px}h3{font-size:14px;margin:18px 0 6px}
section{background:var(--card);border-radius:12px;padding:20px;margin-top:16px}
.sub{color:var(--ink2);font-size:13px;margin:0 0 12px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.tile b{display:block;font-size:28px;line-height:1.25}.tile span{color:var(--ink2);font-size:13px;display:block}
.scroll{overflow-x:auto}svg{display:block;max-width:100%;height:auto}.wide svg{min-width:640px}
svg text{fill:var(--ink2);font-size:10px}
table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}
th,td{padding:6px 8px;border-bottom:1px solid var(--grid);text-align:right;white-space:nowrap}
th{color:var(--ink2);font-weight:500}th:first-child,td:first-child{text-align:left;white-space:normal;min-width:110px}
.chips{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:baseline}.chips small{color:var(--ink2);font-size:11px;margin-left:2px}
.legend{display:flex;gap:16px;font-size:13px;color:var(--ink2);margin-bottom:8px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:4px 24px}
"""

esc = lambda s: html.escape(str(s), quote=True)
WEEK = "一二三四五六日"


def mask(name):
    return name[:1] + "＊＊"


def level(v, cuts):
    return 0 if v <= 0 else 1 + sum(v > c for c in cuts)


def quantile_cuts(values):
    v = sorted(x for x in values if x > 0)
    return [v[int(len(v) * q)] for q in (0.25, 0.5, 0.8)] if v else [0, 0, 0]


def calendar(daily, year, cuts):
    start, step = date(year, 1, 1), 14
    cells, months = [], []
    for i in range((date(year + 1, 1, 1) - start).days):
        d = start + timedelta(days=i)
        col, row = (i + start.weekday()) // 7, d.weekday()
        n = daily.get(d, 0)
        cells.append(f'<rect x="{24 + col * step}" y="{16 + row * step}" width="12" height="12" rx="3" '
                     f'fill="var(--h{level(n, cuts)})"><title>{d} · {n} 条</title></rect>')
        if d.day == 1:
            months.append(f'<text x="{24 + col * step}" y="11">{d.month}月</text>')
    rows = "".join(f'<text x="0" y="{26 + r * step}">周{WEEK[r]}</text>' for r in (0, 3, 6))
    return f'<svg viewBox="0 0 {24 + 54 * step} {16 + 7 * step}" width="{24 + 54 * step}">{"".join(months)}{rows}{"".join(cells)}</svg>'


def hour_grid(grid):
    cuts = quantile_cuts(v for row in grid for v in row)
    out = [f'<text x="{32 + h * 26}" y="11">{h}时</text>' for h in range(0, 24, 3)]
    for r, row in enumerate(grid):
        out.append(f'<text x="0" y="{29 + r * 22}">周{WEEK[r]}</text>')
        out += [f'<rect x="{32 + h * 26}" y="{16 + r * 22}" width="24" height="20" rx="4" fill="var(--h{level(v, cuts)})">'
                f'<title>周{WEEK[r]} {h}:00 · {v} 条</title></rect>' for h, v in enumerate(row)]
    return f'<svg viewBox="0 0 656 172" width="656">{"".join(out)}</svg>'


def monthly_bars(months, series):
    names = list(series)
    totals = [sum(series[n][i] for n in names) for i in range(len(months))]
    peak = max(totals) or 1
    W, H, left = 820, 180, 44
    slot = (W - left) / len(months)
    bw = max(2, min(28, slot - 3))
    out = []
    for frac in (0.5, 1):
        y = H - H * frac + 8
        out.append(f'<line x1="{left}" x2="{W}" y1="{y}" y2="{y}" stroke="var(--grid)"/>'
                   f'<text x="0" y="{y + 3}">{int(peak * frac):,}</text>')
    for i, m in enumerate(months):
        x, y = left + i * slot, H + 8
        for k, n in enumerate(names):
            h = series[n][i] / peak * H
            y -= h
            if h > 0.5:
                out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{max(h - 1, 0.5):.1f}" rx="2" '
                           f'fill="var(--s{k + 1})"><title>{m} {n} {series[n][i]:,} 条</title></rect>')
        if m.endswith("-01") or (len(months) <= 14):
            out.append(f'<text x="{x:.1f}" y="{H + 22}">{m if m.endswith("-01") else str(int(m[5:])) + "月"}</text>')
    legend = "".join(f'<span><i style="background:var(--s{k + 1})"></i>{n}</span>' for k, n in enumerate(names))
    return f'<div class="legend">{legend}</div><div class="scroll wide"><svg viewBox="0 0 {W} {H + 28}" width="{W}">{"".join(out)}</svg></div>'


def spark(values):
    if len(values) < 2:
        return ""
    peak = max(values) or 1
    pts = " ".join(f"{i * 90 / (len(values) - 1):.1f},{20 - v / peak * 18:.1f}" for i, v in enumerate(values))
    return (f'<svg width="92" height="22" viewBox="-1 0 92 22"><polyline points="{pts}" fill="none" '
            f'stroke="var(--s1)" stroke-width="1.5" stroke-linejoin="round"/></svg>')


def table(head, rows):
    h = "".join(f"<th>{c}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="scroll"><table><tr>{h}</tr>{b}</table></div>'


def chips(items):
    if not items:
        return '<p class="sub">样本不够</p>'
    top = max(c for _, c in items)
    return '<div class="chips">' + "".join(
        f'<span style="font-size:{13 + 15 * (c / top) ** 0.5:.0f}px">{esc(w)}<small>{c}</small></span>' for w, c in items) + "</div>"


def minutes(seconds):
    if seconds is None:
        return "–"
    return f"{seconds:.0f} 秒" if seconds < 90 else f"{seconds / 60:.0f} 分钟"


def tile(label, value, note=""):
    return f'<div class="tile"><span>{label}</span><b>{value}</b><span>{note}</span></div>'


def section(title, sub, body):
    return f'<section><h2>{title}</h2><p class="sub">{sub}</p>{body}</section>'


def render(r, anonymize=False):
    name = (lambda s: esc(mask(s))) if anonymize else esc
    o, p, mo = r["overview"], r["previous"], r["moments"]
    years = r["years"]
    title = str(years[0]) if len(years) == 1 else f"{years[0]}–{years[-1]}"

    def vs(key):
        if not p or not p[key]:
            return ""
        change = (o[key] - p[key]) / p[key]
        return f"比去年同期 {'+' if change >= 0 else '−'}{abs(change):.0%}"

    parts = [f'<h1>{title} 微信年度报告</h1><p class="sub">{r["first"]:%Y.%m.%d} – {r["last"]:%Y.%m.%d}</p>']
    parts.append(section("你自己做了什么", "只算你发出的消息；收到的单独列出，避免被群消息淹没。", '<div class="tiles">' + "".join([
        tile("发出消息", f'{o["sent"]:,}', vs("sent")),
        tile("打了多少字", f'{o["chars"]:,}', vs("chars")),
        tile("说话的天数", f'{o["active_days"]:,}', f'最长连续 {o["streak"]} 天'),
        tile("开口过的会话", f'{o["chats"]:,}', vs("chats")),
        tile("收到的私聊", f'{o["recv_private"]:,}', vs("recv_private")),
        tile("群里别人发的", f'{o["recv_group"]:,}', vs("recv_group")),
    ]) + "</div>"))

    cuts = quantile_cuts(r["daily"].values())
    cal = "".join((f"<h3>{y}</h3>" if len(years) > 1 else "") + f'<div class="scroll wide">{calendar(r["daily"], y, cuts)}</div>' for y in years)
    parts.append(section("每一天", "颜色越突出，当天你发得越多。悬停看具体条数。", cal))
    parts.append(section("什么时候在说话", "按星期和小时统计你发出的消息（当地时间）。", f'<div class="scroll wide">{hour_grid(r["grid"])}</div>'))
    parts.append(section("逐月", "你发到哪里。", monthly_bars(r["months"], r["monthly"])))

    latest = mo["latest"]
    moments = [tile("话最多的一天", f'{mo["busiest_day"]:%m-%d}', f'{mo["busiest_day"]:%Y} 年，{mo["busiest_count"]:,} 条'),
               tile("过了零点还在聊", f'{mo["nights"]} 天', "0–5 点发过消息的天数")]
    if latest:
        moments.append(tile("睡得最晚的一次", f'{latest["t"]:%H:%M}', f'{latest["t"]:%Y-%m-%d} · 最后一条发给 {name(latest["name"])}'))
    nf = r["night_friend"]
    if nf and nf["night"]:
        moments.append(tile("深夜聊得最多", name(nf["name"]), f'0–5 点共 {nf["night"]:,} 条'))
    moments += [tile(f"发出的{k}", f"{v:,}") for k, v in mo["kinds"].items() if v]
    parts.append(section("一些时刻", "", '<div class="tiles">' + "".join(moments) + "</div>"))

    pct = lambda x: "–" if x is None else f"{x:.0%}"
    parts.append(section("走得最近的人", "按聊天天数排序。“我开场”是沉默 6 小时后由你先开口的比例；回复时间取中位数。", table(
        ["对象", "天数", "最长连续", "消息", "我占比", "我开场", "我回得", "对方回得", "走势"],
        [[name(x["name"]), x["days"], x["streak"], f'{x["total"]:,}', pct(x["mine"] / x["total"]), pct(x["i_start"]),
          minutes(x["my_reply"]), minutes(x["their_reply"]), spark(x["monthly"])] for x in r["people"]])))

    change = ""
    if r["new_friends"]:
        change += "<div><h3>新认识的</h3>" + table(["对象", "开始于", "消息"],
            [[name(x["name"]), f'{x["since"]:%m-%d}', f'{x["total"]:,}'] for x in r["new_friends"]]) + "</div>"
    if r["faded"]:
        change += "<div><h3>聊得少了的</h3>" + table(["对象", "去年", "今年"],
            [[name(x["name"]), f'{x["before"]:,}', f'{x["now"]:,}'] for x in r["faded"]]) + "</div>"
    if change:
        parts.append(section("来来往往", "新认识：第一条消息在今年。聊得少了：去年前 15 位里今年不到原来两成的。", f'<div class="cols">{change}</div>'))

    parts.append(section("你在哪些群里说话", "按你的发言数排序。", table(
        ["群", "我发了", "全群", "我占比", "发言排名", "群热度走势"],
        [[name(x["name"]), f'{x["mine"]:,}', f'{x["total"]:,}', pct(x["mine"] / x["total"]),
          f'{x["rank"]} / {x["speakers"]}', spark(x["monthly"])] for x in r["groups"]])))

    if r["by_year"]:
        parts.append(section("一年又一年", "", table(
            ["年份", "发出", "字数", "说话天数", "收到私聊", "群里别人发的", "当年聊得最多"],
            [[y["year"], f'{y["sent"]:,}', f'{y["chars"]:,}', y["active_days"], f'{y["recv_private"]:,}', f'{y["recv_group"]:,}',
              "<br>".join(name(n) for n in y["friends"][:3])] for y in r["by_year"]])))

    w = r["words"]
    if not anonymize:
        body = ""
        if w["distinctive"]:
            body += "<h3>这段时间特别爱说的</h3>" + chips(w["distinctive"])
        body += "<h3>说得最多的</h3>" + chips(w["top"])
        parts.append(section("你的词", "数字是出现过该词的消息条数。“特别爱说”指相对其他年份明显更常用。", body))
        cols = ""
        if w["phrases"]:
            cols += "<div><h3>口头禅（整条消息）</h3>" + table(["内容", "次数"], [[esc(a), b] for a, b in w["phrases"]]) + "</div>"
        if w["emoji"]:
            cols += "<div><h3>常用表情</h3>" + table(["表情", "次数"], [[esc(a), b] for a, b in w["emoji"]]) + "</div>"
        if cols:
            parts.append(section("说话习惯", "", f'<div class="cols">{cols}</div>'))
        if w["per_person"]:
            parts.append(section("和每个人的专属词", "你对这个人说、却很少对别人说的词。",
                "".join(f'<h3>{esc(x["name"])}</h3>' + chips(x["words"]) for x in w["per_person"])))

    parts.append('<p class="sub">全部在本机计算。系统提示、公众号和文件传输助手不计入。引用回复按文字计算（导出数据里用“无网址、非文件的链接消息”识别）。</p>')
    return (f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{title} 微信年度报告</title><style>{CSS}</style></head><body><main>{"".join(parts)}</main></body></html>')
