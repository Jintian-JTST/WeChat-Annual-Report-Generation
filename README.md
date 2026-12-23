
<div align="center">

  ![logo](./358a14c5bcde634558d6a7f58b656744.png)

*WeChat Annual Report Generator @JTST*
  
![Python](https://img.shields.io/badge/Python-3.9%2B-blue?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)
![visitors](https://visitor-badge.laobi.icu/badge?page_id=Jintian-JTST/WeChat-Annual-Report-Generation)
[![GitHub Repo stars](https://img.shields.io/github/stars/Jintian-JTST/WeChat-Annual-Report-Generation?style=social)](https://github.com/Jintian-JTST/WeChat-Annual-Report-Generation/stargazers)
[![GitHub Code License](https://img.shields.io/github/license/Jintian-JTST/WeChat-Annual-Report-Generation)](LICENSE)
[![GitHub last commit](https://img.shields.io/github/last-commit/Jintian-JTST/WeChat-Annual-Report-Generation)](https://github.com/Jintian-JTST/WeChat-Annual-Report-Generation/commits/main)

</div>

> 把一整年的微信聊天记录，变成一份可滚动、可分享的年度报告。支持微信 4.x，全程在自己电脑上完成。

![报告预览](docs/preview.png)

<div align="center"><sub>截图由虚构数据生成</sub></div>

```text
微信 4.x ──▶ exporter/export.mjs ──▶ messages.db ──▶ wechat_analysis.py ──▶ reports/2026.html
```

## ✨ 报告里有什么

| | |
|---|---|
| **数字** | 总消息、平均每天发送、文字产出量、消息最爆炸的一天、睡得最晚的一次、和去年同期相比 |
| **节奏** | 全年活跃热力图、发言趋势、24 小时作息 |
| **词** | 年度关键词、今年才爱说的词、口头禅、常用表情 |
| **人和群** | 好友与群聊 Top 10、今年认识的人、聊得少了的人 |
| **详情卡** | 每个会话一张：收发对比、聊天天数、谁先开口、回复时间、热力图、专属关键词；群聊另有话痨排行榜 |

报告是单个 HTML 文件，离线可开，手机和电脑都能看，滚轮、方向键和空格翻页。

## 🚀 先用虚构数据试一下

需要 Python ≥ 3.9。

```bash
git clone https://github.com/Jintian-JTST/WeChat-Annual-Report-Generation.git
cd WeChat-Annual-Report-Generation
pip install -r requirements.txt

python tools/make_demo.py demo.db
python wechat_analysis.py demo.db --year 2026
```

用浏览器打开 `reports/2026.html`。

## 📥 第一步：导出聊天记录（微信 4.x，Windows）

需要 Node.js ≥ 22.13，以及已登录的微信 4.x 电脑版。电脑上只有同步过的消息；想要完整的一年，先在手机微信里把聊天记录迁移到电脑。

**1. 安装 wechat-cli**（只需一次）

取密钥和解密由第三方项目 wechat-cli 完成，本仓库不包含它的代码：

```bash
git clone https://github.com/shisisishi/wechat-agent-bridge.git
cd wechat-agent-bridge
git checkout df7f364a99abe8c607db325bbc1a6ca0e5d7d6a7
cd third_party/wechat-cli
npm install
npm run build
```

上面固定的是测试过的版本。

**2. 导出**

保持微信登录，回到本仓库目录运行：

```bash
node exporter/export.mjs --cli <wechat-agent-bridge 目录>/third_party/wechat-cli
```

| 参数 | 说明 |
|---|---|
| `--cli` | wechat-cli 所在目录，必填 |
| `--data` | `xwechat_files` 目录，默认在“文档”下；改过位置的话在微信的存储设置里查看 |
| `--account` | 电脑上登录过多个账号时用来选择，不填会列出可选项 |
| `--out` | 输出文件，默认 `messages.db` |

导出是全量的，重复运行会用新结果替换同名文件。160 万条消息约需 1 分钟，临时占用的磁盘空间和微信消息库差不多大。

<details>
<summary>导出时发生了什么</summary>

微信 4.x 的本地数据库是加密的。脚本以只读方式从正在运行的微信进程里取得数据库密钥，把数据库解密到输出目录旁的临时文件夹，读出联系人和消息写入 `messages.db`，再删除临时文件夹。密钥不写入磁盘，原数据库不会被修改，全程不联网。

</details>

## 📊 第二步：生成报告

```bash
python wechat_analysis.py messages.db --year 2026
```

| 参数 | 说明 |
|---|---|
| `--year` | 一个或多个年份，支持区间：`--year 2025 2026 2022-2026` |
| `--anonymize` | 名字只留首字，并去掉词云和口头禅，适合分享 |
| `--tz` | 时区，默认 `Asia/Shanghai`；给多个时按作息自动判断每段时间在哪个时区：`--tz Asia/Shanghai America/New_York` |
| `--out` | 输出目录，默认 `reports` |

## 🔌 用其他工具导出的数据

只要能整理成下面任一格式，就可以跳过第一步。

**SQLite**，一张 `messages` 表：

| 列 | 类型 | 含义 |
|---|---|---|
| `chat_id` | TEXT | 会话 ID，群聊以 `@chatroom` 结尾 |
| `chat` | TEXT | 显示名 |
| `ts` | INTEGER | Unix 时间戳（秒） |
| `sender` | TEXT | 发送人，本人固定为 `我` |
| `type` | INTEGER | 1 文本、3 图片、34 语音、43 视频、47 表情、49 链接/引用/文件、50 通话、10000 系统提示 |
| `text` | TEXT | 内容；49 类写成 `[链接/文件] 标题 网址` |

**CSV**（微信 3.x 时代的导出格式，UTF-8）：需要 `Type`、`IsSender`、`CreateTime`、`StrContent`、`NickName`、`Sender` 这几列。

## 🧮 统计口径

- 公众号、文件传输助手、系统提示和“拍了拍”不计入。
- 引用回复按文字计算。
- “平均每天发送”只算自己发的；“总消息”是收发合计。
- “我先开口”指沉默超过 6 小时后由你发出第一条的比例；回复时间取中位数。
- “专属关键词”是和这个会话相比其他会话明显更常用的词，不是单纯的高频词。
- 群聊排行只包含你发言满 100 条的群；都不满时放宽。

## 📂 项目结构

```text
exporter/export.mjs   微信 4.x → messages.db
wechat_analysis.py    报告入口
load.py               读取数据、过滤、判断时区
analyze.py            指标计算
render.py, style.css  页面与样式
tools/make_demo.py    生成虚构数据
tests/                python -m unittest discover tests
```

## 🔒 隐私与使用范围

- `messages.db` 是**未加密的全部聊天记录**，报告里也有联系人名字和聊天用词，请妥善保存。`.gitignore` 已排除 `*.db`、`*.csv`、`*.json`、`*.html`。
- 只用于导出和分析你本人账号的聊天记录。禁止用于商业用途、获取他人数据或数据贩卖。
- 分享报告前先用 `--anonymize`，再自己翻一遍。群名和昵称的首字仍会显示。
- 本项目与腾讯无关，不提供任何形式的担保，请遵守当地法律法规。

## 🙏 致谢

- [wechat-cli](https://gitee.com/wyler_admin/wechat-cli)（wyler，MIT）：微信 4.x 密钥提取与解密
- [wechat-agent-bridge](https://github.com/shisisishi/wechat-agent-bridge)（MIT）：上面使用的 wechat-cli 版本来自这里
- [MemoTrace](https://github.com/LC044/WeChatMsg)（LC044）：本项目早期版本使用的 3.x 导出工具

<div align="center">
  <img
    alt="Star History Chart"
    src="https://api.star-history.com/svg?repos=Jintian-JTST/WeChat-Annual-Report-Generation&type=Date&theme=dark"
  />
</div>

## 📜 License

[MIT](LICENSE)

**Made for reflection, not surveillance.**
