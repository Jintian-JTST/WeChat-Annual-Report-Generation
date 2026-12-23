// 把本机微信 4.x 的聊天记录导出成 messages.db，供 wechat_analysis.py 使用。
//
//   node exporter/export.mjs --cli <wechat-cli 目录> [--data <xwechat_files 目录>] [--account <名称>] [--out messages.db]
//
// 取密钥、解密、解压由第三方项目 wechat-cli（MIT）完成，安装方法见 README。
// 密钥只在内存里使用；解密出的临时文件在结束时删除；不联网。
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { DatabaseSync } from "node:sqlite";
import { parseArgs } from "node:util";

const { values: opt } = parseArgs({
  options: {
    cli: { type: "string" },
    data: { type: "string", default: path.join(os.homedir(), "Documents", "xwechat_files") },
    account: { type: "string" },
    out: { type: "string", default: "messages.db" },
  },
});
const fail = (m) => { console.error(m); process.exit(1); };

if (!opt.cli) fail("请用 --cli 指定 wechat-cli 目录，安装方法见 README");
const lib = path.resolve(opt.cli, "dist", "db");
if (!fs.existsSync(path.join(lib, "key-extractor.js"))) fail(`${lib} 里没有构建产物，请先在 wechat-cli 目录运行 npm install 和 npm run build`);
if (!fs.existsSync(opt.data)) fail(`找不到 ${opt.data}，请用 --data 指定（微信 设置 → 存储位置 里的 xwechat_files 目录）`);

const accounts = fs.readdirSync(opt.data).filter((n) => fs.existsSync(path.join(opt.data, n, "db_storage", "message")));
if (!accounts.length) fail(`${opt.data} 里没有微信 4.x 的账号数据`);
if (!opt.account && accounts.length > 1) fail(`有多个账号，请用 --account 选一个：\n  ${accounts.join("\n  ")}`);
const account = opt.account ?? accounts[0];
if (!accounts.includes(account)) fail(`没有账号 ${account}，可选：\n  ${accounts.join("\n  ")}`);

const load = (f) => import(pathToFileURL(path.join(lib, f)).href);
const { extractDbKeys } = await load("key-extractor.js");
const { decryptDatabase } = await load("db-decrypt.js");
const { decodeMessageContent } = await load("codec.js");

const LABEL = { 3: "[图片]", 34: "[语音]", 42: "[名片]", 43: "[视频]", 47: "[表情]", 48: "[位置]", 50: "[通话]" };
const md5 = (s) => crypto.createHash("md5").update(s).digest("hex");
const localTime = (t) => new Date(t * 1000).toLocaleString("sv-SE");

function render(type, text) {
  if (type === 1) return text;
  if (type === 10000) return "[系统] " + text.replace(/<[^>]+>/g, "").trim();
  if (type === 49) {
    const tag = (n) => text.match(new RegExp(`<${n}>(?:<!\\[CDATA\\[)?([\\s\\S]*?)(?:\\]\\]>)?</${n}>`))?.[1]?.trim() ?? "";
    return `[链接/文件] ${tag("title")}${tag("url") ? " " + tag("url") : ""}`;
  }
  return LABEL[type] ?? `[类型${type}]`;
}

const dbDir = path.join(opt.data, account, "db_storage");
const self = account.replace(/_[0-9a-z]{4}$/i, "");
const out = path.resolve(opt.out);
const partial = out + ".partial";
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.rmSync(partial, { force: true });
const tmp = fs.mkdtempSync(path.join(path.dirname(out), ".wx-decrypted-"));
let store;

try {
  console.log("读取密钥……（微信需要保持登录）");
  const { keys } = extractDbKeys(dbDir);
  const wanted = Object.keys(keys).filter((r) => /^(contact[\\/]contact|message[\\/]message_\d+)\.db$/.test(r));
  const shards = fs.readdirSync(path.join(dbDir, "message")).filter((n) => /^message_\d+\.db$/.test(n));
  if (!wanted.some((r) => r.startsWith("message"))) throw new Error("没有取到密钥：请确认微信 4.x 已登录这个账号，并且和本脚本以同样的权限运行");

  const files = [];
  for (const rel of wanted) {
    const file = path.join(tmp, rel);
    if (decryptDatabase(path.join(dbDir, rel), file, keys[rel].enc_key)) files.push([rel, file]);
  }
  const done = files.filter(([r]) => r.startsWith("message")).length;
  if (done < shards.length) console.warn(`注意：${shards.length} 个消息库里只解开了 ${done} 个，导出会不完整`);

  const names = new Map();
  for (const [, file] of files.filter(([r]) => r.startsWith("contact"))) {
    const db = new DatabaseSync(file);
    for (const c of db.prepare("SELECT username, remark, nick_name FROM contact").all()) names.set(c.username, c.remark || c.nick_name || c.username);
    db.close();
  }
  const nameOf = (id) => (id === self ? "我" : names.get(id) || id);

  store = new DatabaseSync(partial);
  store.exec("CREATE TABLE messages(account TEXT, chat_id TEXT, chat TEXT, ts INTEGER, time TEXT, sender_id TEXT, sender TEXT, type INTEGER, text TEXT); BEGIN");
  const insert = store.prepare("INSERT INTO messages VALUES(?,?,?,?,?,?,?,?,?)");
  for (const [rel, file] of files.filter(([r]) => r.startsWith("message"))) {
    const db = new DatabaseSync(file);
    const ids = new Map(db.prepare("SELECT rowid AS id, user_name FROM Name2Id").all().map((r) => [Number(r.id), r.user_name]));
    const byTable = new Map([...ids.values()].map((u) => [`Msg_${md5(u)}`, u]));
    let n = 0;
    for (const { name: table } of db.prepare("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'Msg\\_%' ESCAPE '\\'").all()) {
      const chatId = byTable.get(table) ?? table;
      for (const r of db.prepare(`SELECT create_time, local_type, real_sender_id, message_content FROM "${table}" ORDER BY sort_seq`).all()) {
        const raw = r.message_content;
        let text = raw == null ? "" : typeof raw === "string" ? raw : await decodeMessageContent(raw);
        const type = Number(BigInt(r.local_type) & 0xffffn);
        let sender = ids.get(Number(r.real_sender_id)) ?? "";
        const prefix = chatId.endsWith("@chatroom") && text.match(/^([^\s:<]{1,60}):\n/);
        if (prefix) { sender ||= prefix[1]; text = text.slice(prefix[0].length); }
        const ts = Number(r.create_time);
        insert.run(account, chatId, names.get(chatId) || chatId, ts, localTime(ts), sender, nameOf(sender), type, render(type, text));
        n++;
      }
    }
    db.close();
    console.log(`${rel}: ${n} 条`);
  }
  store.exec("COMMIT; CREATE INDEX idx_chat_ts ON messages(chat_id, ts); CREATE INDEX idx_ts ON messages(ts)");
  const s = store.prepare("SELECT count(*) n, count(DISTINCT chat_id) c, sum(sender='我') me FROM messages").get();
  store.close(); store = null;
  if (!s.me) console.warn("注意：没有识别出你自己发的消息，报告会是空的");
  fs.renameSync(partial, out);
  console.log(`完成：${s.c} 个会话，${s.n} 条消息 -> ${out}`);
} catch (e) {
  console.error("导出失败：" + (e?.message || e));
  process.exitCode = 1;
} finally {
  store?.close();
  fs.rmSync(partial, { force: true });
  fs.rmSync(tmp, { recursive: true, force: true });
}
