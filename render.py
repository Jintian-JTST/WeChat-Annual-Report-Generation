"""把 analyze.report() 的结果写成单文件 HTML：一页一屏、深色、滚动翻页。样式在 style.css。"""
import base64
import html
import platform
import random
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

from matplotlib import colormaps
from wordcloud import WordCloud

CSS = (Path(__file__).resolve().parent / "style.css").read_text(encoding="utf-8")
ME, OTHER, PANEL = "#00aba5", "#ff0050", "#1a1a1a"
GREENS = [(17, 17, 17), (13, 51, 13), (0, 255, 65)]
FONTS = {"Windows": "C:/Windows/Fonts/msyh.ttc", "Darwin": "/System/Library/Fonts/PingFang.ttc"}
FONT = FONTS.get(platform.system(), "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc")
WEEK = "一二三四五六日"

esc = lambda s: html.escape(str(s), quote=True)
panel = lambda body, cap="": f'<div class="panel">{f"<div class=cap>{cap}</div>" if cap else ""}{body}</div>'


def mask(name):
    return name if name == "我" else name[:1] + "＊＊"


# ===================== 图表 =====================

def green(v, cap):
    """按 95 分位封顶再开方：个别爆发日不会把其余日子压成全黑。"""
    x = min(v / cap, 1) ** 0.6 * 2
    a, b = (GREENS[0], GREENS[1]) if x < 1 else (GREENS[1], GREENS[2])
    f = x if x < 1 else x - 1
    return "#%02x%02x%02x" % tuple(round(p + (q - p) * f) for p, q in zip(a, b))


def heatmap(daily, years, cap_text):
    many = len(years) > 1
    if many:
        years = [y for y in years if any(d.year == y for d in daily)]
    values = sorted(v for v in daily.values() if v)
    cap = max(values[int(len(values) * 0.95)] if values else 1, 5)
    out = []
    # 多年时压扁格子，让所有年份放进一屏
    shape = f' preserveAspectRatio="none" style="height:clamp(42px,calc((100dvh - 250px)/{len(years)} - 62px),110px)"' if many else ""
    for year in years:
        first = date(year, 1, 1)
        cols = ((date(year, 12, 31) - first).days + first.weekday()) // 7 + 1
        cells, months = [], []
        for i in range((date(year + 1, 1, 1) - first).days):
            d = first + timedelta(days=i)
            x, y, n = (i + first.weekday()) // 7, d.weekday(), daily.get(d, 0)
            cells.append(f'<rect x="{x + .04}" y="{y + .04}" width=".92" height=".92" fill="{green(n, cap)}"><title>{d} · {n:,} 条</title></rect>')
            if d.day == 1:
                months.append(f'<span style="left:{x / cols:.1%}">{d.month}月</span>')
        days = "".join(f"<span>{'周' + WEEK[k] if k in (0, 3, 6) else ''}</span>" for k in range(7))
        out.append(panel(f'<div class="heat"><div class="days">{days}</div><svg viewBox="0 0 {cols} 7"{shape}>{"".join(cells)}</svg>'
                         f'<div class="months">{"".join(months)}</div></div>', str(year) if many else cap_text))
    return "".join(out)


def area(values, ticks, cap_text, tips):
    peak, n = max(max(values), 1), len(values)
    if n < 2:
        values, tips, n = values * 2, tips * 2, 2
    pts = " ".join(f"{i / (n - 1) * 1000:.1f},{200 - v / peak * 190:.1f}" for i, v in enumerate(values))
    hits = "".join(f'<rect x="{(i - .5) / (n - 1) * 1000:.1f}" width="{1000 / (n - 1):.1f}" height="200" fill="transparent"><title>{t}</title></rect>'
                   for i, t in enumerate(tips))
    return panel(f'<div class="area"><svg viewBox="0 0 1000 200" preserveAspectRatio="none" style="height:min(200px,26vh)">'
                 f'<polygon points="0,200 {pts} 1000,200" fill="{ME}" opacity=".2"/>'
                 f'<polyline points="{pts}" fill="none" stroke="{ME}" stroke-width="2" vector-effect="non-scaling-stroke"/>{hits}</svg>'
                 f'<div class="ticks">{"".join(f"<span>{t}</span>" for t in ticks)}</div></div>', cap_text)


def hourly(values):
    return area(values, ["0点", "6点", "12点", "18点", "23点"], "24小时活跃分布", [f"{h}点 · {v:,} 条" for h, v in enumerate(values)])


def donut(mine, theirs, title):
    total = mine + theirs or 1
    c, p = 2 * 3.14159265 * 70, mine / total
    # 和原图一致：从正上方起，“我”逆时针在左，“对方”在右
    return (f'<svg viewBox="0 0 240 220"><text x="120" y="16" text-anchor="middle" fill="#888" font-size="12">{title}</text>'
            f'<g transform="translate(120 120) rotate(-90)" fill="none" stroke-width="24"><circle r="70" stroke="{OTHER}"/>'
            f'<circle r="70" stroke="{ME}" stroke-dasharray="{c * p:.2f} {c:.2f}" transform="scale(1 -1)"/></g>'
            f'<text x="120" y="125" text-anchor="middle" fill="#fff" font-size="15" font-weight="bold">{mine + theirs:,}</text>'
            f'<text x="30" y="212" text-anchor="middle" fill="{ME}" font-size="12">我 {p:.1%}</text>'
            f'<text x="205" y="212" text-anchor="middle" fill="{OTHER}" font-size="12">对方 {1 - p:.1%}</text></svg>')


def bars(items, name=esc, two_color=False):
    peak = max((v for _, v in items), default=1)
    return '<div class="bars">' + "".join(
        f'<div class="n" title="{name(k)}">{name(k)}</div><div class="b"><i{" class=other" if two_color and k != "我" else ""} '
        f'style="width:{v / peak * 82:.1f}%"></i>{v:,}</div>' for k, v in items) + "</div>"


def cloud(freq):
    """词云，配色和底色与原版一致。"""
    if not freq:
        return ""
    rng = random.Random(1)
    wc = WordCloud(font_path=FONT, width=900, height=350, scale=1.5, background_color=PANEL, colormap=colormaps["summer"],
                   max_words=50, random_state=rng).generate_from_frequencies(dict(freq))
    buf = BytesIO()
    wc.to_image().quantize(64).save(buf, "PNG", optimize=True)
    return f'<img alt="词云" src="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}">'


# ===================== 页面 =====================

def page(body, extra="", arrow=True):
    return f'<section class="section {extra}">{body}{"<div class=arrow>﹀</div>" if arrow else ""}</section>'


def stat(color, label, value, desc, unit="", name=False):
    return page(f'<div class="floating-stat {color} anim-scale"><div class="stat-label">{label}</div>'
                f'<div class="stat-val{" name" if name else ""}">{value}{f"<span class=unit>{unit}</span>" if unit else ""}</div>'
                f'<div class="stat-desc">{desc}</div></div>')


def chart(title, body):
    return page(f'<div class="page-title anim-fade">{title}</div><div class="chart-box anim-scale" style="transition-delay:0.1s">{body}</div>')


def split(title, left, right):
    return page(f'<div class="page-title anim-fade" style="margin-bottom:60px">{title}</div><div class="text-split-container">'
                f'<div class="text-col right anim-fade">{left}</div><div class="divider-line anim-scale"></div>'
                f'<div class="text-col anim-fade" style="transition-delay:0.1s">{right}</div></div>')


def seconds(s):
    return "–" if s is None else f"{s:.0f} 秒" if s < 90 else f"{s / 60:.0f} 分钟" if s < 5400 else f"{s / 3600:.0f} 小时"


def card(i, r, years, name, hide_words):
    if "members" in r:
        facts = [("我的发言", f'{r["mine"]:,}'), ("我占比", f'{r["mine"] / r["total"]:.0%}'), ("话痨排名", f'{r["rank"]} / {r["speakers"]}')]
        members = f'<div class="viz-row-full"><div class="viz-label">🏆 群内话痨排行榜 (Top 10)</div>{panel(bars(r["members"], name, True))}</div>'
    else:
        start = "–" if r["i_start"] is None else f'{r["i_start"]:.0%}'
        facts = [("聊了", f'{r["days"]} 天'), ("最长连续", f'{r["streak"]} 天'), ("我先开口", start),
                 ("我回得", seconds(r["my_reply"])), ("TA 回得", seconds(r["their_reply"]))]
        members = ""
    words = "" if hide_words else cloud(r["words"])
    hour = f'<div class="viz-half"><div class="viz-label">24小时作息</div>{hourly(r["hourly"])}</div>'
    last = f'<div class="viz-half"><div class="viz-label">专属关键词</div>{words}</div>' if words else ""
    return f'''<div class="detail-card">
        <div class="d-header"><span class="d-rank">#{i}</span><span class="d-name">{name(r["name"])}</span><span class="d-count">{r["total"]:,} 条</span></div>
        <div class="facts">{"".join(f"<div><b>{v}</b>{k}</div>" for k, v in facts)}</div>
        <div class="viz-row-full"><div class="viz-label">收发对比</div>{panel(f'<div class="donuts">{donut(r["mine"], r["total"] - r["mine"], "消息条数")}{donut(r["my_chars"], r["their_chars"], "总字符数")}</div>')}</div>
        {members}
        <div class="viz-row-full"><div class="viz-label">全年活跃热力图</div>{heatmap(r["daily"], years, "活跃热力图")}</div>
        <div class="viz-row-split">{hour}{last}</div></div>'''


def render(r, anonymize=False):
    name = (lambda s: esc(mask(s))) if anonymize else esc
    o, prev, mo, w, years = r["overview"], r["previous"], r["moments"], r["words"], r["years"]
    many = len(years) > 1
    span = max((r["last"].normalize() - r["first"].normalize()).days + 1, 1)
    heading = f"{years[0]} - {years[-1]}<br>微信数据报告" if many else f"{years[0]}<br>微信年度报告"
    title = heading.replace("<br>", " ")
    word = "" if many else "年度"

    def vs(key):
        if not prev or not prev[key]:
            return ""
        c = o[key] / prev[key] - 1
        return f'，比去年同期<span class="{"up" if c >= 0 else "down"}"> {"多" if c >= 0 else "少"} {abs(c):.0%}</span>'

    P = [page(f'<div class="intro-title anim-scale">{heading}</div><div class="stat-desc anim-fade" style="transition-delay:0.2s">'
              f'{r["first"]:%Y.%m.%d} - {r["last"]:%Y.%m.%d}</div>')]
    P.append(stat("c-blue", f"{word}总消息", f'{o["total"]:,}', f'无论废话还是情话，都是回忆<br>其中 <b>{o["sent"]:,}</b> 条是你说的{vs("sent")}', "条"))
    P.append(stat("c-green", "平均每天发送", f'{o["sent"] / span:,.0f}', f'这就是你生活的节奏<br>最长连续 <b>{o["streak"]}</b> 天没有断过', "条"))
    P.append(split("文字产出量",
        f'<div class="col-label">📤 我发送的</div><div class="col-num" style="color:var(--accent-purple)">{o["chars"]:,}<span class="unit">字</span></div>'
        f'<div class="col-desc">相当于写了<br><span class="col-highlight">{o["chars"] / 253000:.1f}</span> 本《围城》</div>',
        f'<div class="col-label">📥 我接收的</div><div class="col-num" style="color:var(--accent-blue)">{o["recv_chars"]:,}<span class="unit">字</span></div>'
        f'<div class="col-desc">相当于读了<br><span class="col-highlight">{o["recv_chars"] / 200000:.1f}</span> 本《三体》</div>'))
    b = mo["busiest_day"]
    P.append(page(f'<div class="floating-stat c-fire anim-scale"><div class="stat-label">🔥 消息最爆炸的一天</div>'
                  f'<div class="stat-val" style="font-size:7rem">{mo["busiest_count"]:,}<span class="unit">条</span></div>'
                  f'<div class="stat-label" style="font-size:1.5rem;margin-top:0">{f"{b.year}年" if many else ""}{b.month}月{b.day}日</div>'
                  f'<div class="stat-desc" style="margin-top:20px">这一天，你的手指一定很累吧</div></div>'))
    if mo["latest"]:
        t = mo["latest"]["t"]
        P.append(stat("c-purple", "🌙 睡得最晚的一次", f"{t:%H:%M}",
                      f'{f"{t.year}年" if many else ""}{t.month}月{t.day}日，最后一条发给了 <b>{name(mo["latest"]["name"])}</b><br>有 <b>{mo["nights"]}</b> 天，过了零点你还在聊'))
    if r["people"]:
        top = r["people"][0]
        P.append(stat("c-gold", f"❤️ {word}最亲密", name(top["name"]),
                      f'你们一共互动了 <b>{top["total"]:,}</b> 条消息<br>聊了 <b>{top["days"]}</b> 天，最长连续 <b>{top["streak"]}</b> 天', name=True))
    P.append(chart("全年活跃热力图", heatmap(r["daily"], years, "年度活跃热力图")))
    ms = r["months"]
    trend = [a + c for a, c in zip(*r["monthly"].values())]
    step = max(1, len(ms) // 8)
    P.append(chart("你的发言趋势", area(trend, [f"{int(m[5:])}月" if not many else m for m in ms[::step]], "每月发送", [f"{m} · {v:,} 条" for m, v in zip(ms, trend)])))
    P.append(chart("你的作息规律", hourly(r["mine"]["hourly"])))
    if not anonymize:
        P.append(chart(f"你的{word}关键词", cloud(w["top"])))
        if len(w["distinctive"]) >= 10:
            P.append(chart(f"{years[0]} 年才爱说的词", cloud(w["distinctive"])))
        if w["phrases"] and w["emoji"]:
            P.append(chart("你的口头禅", f'<div class="two">{panel(bars(w["phrases"][:10]), "整条消息 Top 10")}{panel(bars(w["emoji"][:10]), "表情 Top 10")}</div>'))
    if r["people"]:
        P.append(chart("Top 10 好友排行", panel(bars([(x["name"], x["total"]) for x in r["people"]], name), "好友 Top 10")))
    if r["groups"]:
        P.append(chart("Top 10 群聊排行", panel(bars([(x["name"], x["total"]) for x in r["groups"]], name), "群聊 Top 10")))
    if r["new_friends"] and r["faded"]:
        P.append(split("来来往往",
            '<div class="col-label" style="color:var(--accent-green)">🌱 今年认识的</div><div class="list">'
            + "<br>".join(f'<small>{x["total"]:,} 条</small>{name(x["name"])}' for x in r["new_friends"]) + "</div>",
            '<div class="col-label" style="color:var(--accent-red)">🍂 聊得少了的</div><div class="list">'
            + "<br>".join(f'{name(x["name"])}<small>{x["before"]:,} → {x["now"]:,}</small>' for x in r["faded"]) + "</div>"))
    if r["by_year"]:
        rows = "".join(f'<tr><td>{y["year"]}</td><td>{y["total"]:,}</td><td>{y["sent"]:,}</td><td class="opt">{y["chars"]:,}</td>'
                       f'<td class="opt">{y["active_days"]}</td><td class="who">{name(y["friends"][0]) if y["friends"] else "–"}</td></tr>' for y in r["by_year"])
        P.append(chart("一年又一年", panel('<table class="years"><tr><th></th><th>总消息</th><th>我发的</th><th class="opt">我打的字</th>'
                                          f'<th class="opt">说话天数</th><th>最亲密</th></tr>{rows}</table>')))
    cards = lambda rows: "".join(card(i, x, years, name, anonymize) for i, x in enumerate(rows, 1)) or "<p style='text-align:center;color:#666'>无数据</p>"
    P.append(page(f'''<div style="text-align:center;margin-bottom:40px"><div class="page-title anim-fade">📋 深度分析报告</div>
        <div class="stat-desc anim-fade">向下滚动查看所有人详情</div></div><div class="anim-fade" style="transition-delay:0.2s">
        <h3 style="text-align:center;color:var(--accent-blue)">👤 好友详情</h3>{cards(r["people"])}
        <h3 style="text-align:center;color:var(--accent-green);margin-top:80px">👥 群聊详情</h3>{cards(r["groups"])}</div>''', "scrollable", arrow=False))
    P.append(page('''<div class="intro-title" style="font-size:3rem">关于本项目</div>
        <div class="floating-stat" style="margin-top:30px"><div class="stat-label" style="font-size:1.2rem;color:#888">作者</div>
        <div class="stat-val" style="font-size:2.5rem;margin:10px 0">JTST</div>
        <div class="stat-label" style="font-size:1.2rem;color:#888;margin-top:20px">开发时间</div>
        <div class="stat-val" style="font-size:2.5rem;margin:10px 0">3 天</div></div>
        <div style="text-align:center;margin-top:30px"><a href="https://github.com/Jintian-JTST/WeChat-Annual-Report-Generation" target="_blank" class="github-btn">🔗 Jintian-JTST / WeChat-Annual-Report-Generation</a></div>
        <div class="disclaimer-box" style="margin:30px auto"><div style="font-weight:bold;margin-bottom:10px;color:#666">免责声明</div>
        <p style="color:#ff0000">本项目为开源工具，仅供个人娱乐与数据回顾使用。<br>所有数据分析均在本地设备运行，不涉及任何云端上传。</p></div>''', arrow=False))
    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title><style>{CSS}</style></head><body><div class="snap-container" tabindex="0">{"".join(P)}</div>
<script>
const box = document.querySelector('.snap-container'), pages = [...document.querySelectorAll('.section')];
const seen = new IntersectionObserver(es => es.forEach(e => e.isIntersecting && e.target.classList.add('active')), {{threshold: 0.5}});
pages.forEach(p => seen.observe(p));
// 方向键 / 空格翻页；详情页里保留正常滚动
addEventListener('keydown', e => {{
  const step = {{ArrowDown: 1, PageDown: 1, ' ': 1, ArrowUp: -1, PageUp: -1}}[e.key];
  if (!step) return;
  const i = Math.round(box.scrollTop / innerHeight), p = pages[i];
  if (p.classList.contains('scrollable')) {{
    const end = step > 0 ? p.scrollTop + p.clientHeight >= p.scrollHeight - 2 : p.scrollTop <= 0;
    if (!end) {{ e.preventDefault(); p.scrollBy({{top: step * (e.key.startsWith('Arrow') ? 120 : innerHeight * .85), behavior: 'smooth'}}); return; }}
  }}
  e.preventDefault(); pages[i + step]?.scrollIntoView({{behavior: 'smooth'}});
}});
</script></body></html>'''
