
<div align="center">

  ![logo](./358a14c5bcde634558d6a7f58b656744.png)

*WeChat Annual Report Generator @JTST*
  
![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)
![visitors](https://visitor-badge.laobi.icu/badge?page_id=Jintian-JTST/WeChat-Annual-Report-Generation)
[![GitHub Repo stars](https://img.shields.io/github/stars/Jintian-JTST/WeChat-Annual-Report-Generation?style=social)](https://github.com/Jintian-JTST/WeChat-Annual-Report-Generation/stargazers)
[![GitHub Code License](https://img.shields.io/github/license/Jintian-JTST/WeChat-Annual-Report-Generation)](LICENSE)
[![GitHub last commit](https://img.shields.io/github/last-commit/Jintian-JTST/WeChat-Annual-Report-Generation)](https://github.com/Jintian-JTST/WeChat-Annual-Report-Generation/commits/main)

</div>


> 把一整年的微信聊天记录，变成一份单文件、可分享的年度报告。

---

## 📌 项目说明（请务必阅读）

**本项目仅用于个人学习、数据分析与可视化研究用途。**  
**禁止用于任何商业用途、隐私泄露、数据贩卖等行为。**

使用本项目即代表你确认：
- 所有数据均来自你**本人可合法访问的聊天记录**
- 所有分析与渲染过程**仅在本地进行**
- 作者不对任何数据来源或使用后果承担责任

---

<div align="center">
  <img
    alt="Star History Chart"
    src="https://api.star-history.com/svg?repos=Jintian-JTST/WeChat-Annual-Report-Generation&type=Date&theme=dark"
  />
</div>

## ✨ 报告里有什么

- **先看你自己**：发出的消息、字数、说话天数单独统计，群里别人发的不会把数字撑大
- **节奏**：逐日热力图、星期 × 小时分布、逐月走势、和去年同期相比
- **人**：聊天天数、连续天数、谁先开场、双方回复时间、新认识的人、聊得少了的人
- **群**：你实际在说话的群、发言占比和排名
- **词**：相对其他年份特别爱说的词、口头禅、表情、和每个人的专属词
- **多年对比**：`--year 2022-2026`
- **可分享版本**：`--anonymize` 隐去名字和聊天用词

## 🚀 使用

```bash
pip install -r requirements.txt
python wechat_analysis.py messages.db --year 2026
```

报告写到 `reports/2026.html`，浏览器直接打开，不需要联网。

```bash
# 一次生成多份
python wechat_analysis.py messages.db --year 2025 2026 2022-2026
# 经常跨时区：按作息自动判断每段时间用哪个
python wechat_analysis.py messages.db --year 2026 --tz Asia/Shanghai Europe/London
# 先用虚构数据试一下
python tools/make_demo.py demo.db
python wechat_analysis.py demo.db --year 2026
```

## 📥 输入格式

本项目只做分析，**不包含聊天记录导出或解密工具**。支持两种输入：

**SQLite**（适用于微信 4.x 等任意导出方式），表结构：

```sql
messages(chat_id TEXT, chat TEXT, ts INTEGER, sender TEXT, type INTEGER, text TEXT)
```

| 列 | 含义 |
|---|---|
| `chat_id` | 会话 ID，群聊以 `@chatroom` 结尾 |
| `chat` | 显示名 |
| `ts` | Unix 时间戳（秒） |
| `sender` | 本人固定为 `我` |
| `type` | 微信消息类型：1 文本、3 图片、34 语音、43 视频、47 表情、49 链接/引用/文件、50 通话 |
| `text` | 内容 |

**CSV**（旧版 3.x 导出格式）：列 `TalkerId, Type, IsSender, CreateTime, StrContent, NickName, Sender`。

## 📂 结构

```text
wechat_analysis.py   命令行入口
load.py              读取、过滤系统消息、判断时区
analyze.py           指标计算
render.py            HTML 与内嵌 SVG 图表
tools/make_demo.py   虚构数据
tests/               python -m unittest discover tests
```

---

## 📜 License & Disclaimer

本项目不提供任何形式的担保。
请遵守当地法律法规，合理、合法使用。

**Made for reflection, not surveillance.**
