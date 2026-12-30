import os, re, time, asyncio, sqlite3, logging, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, KeyboardButton, ReplyKeyboardMarkup, WebAppInfo, MenuButtonCommands
from telegram.ext import Application, CommandHandler, MessageHandler, ChatJoinRequestHandler, ContextTypes, filters

TOKEN = os.environ["BOT_TOKEN"]          # kutoka @BotFather
ADMIN_ID = int(os.environ["ADMIN_ID"])   # ID yako ya Telegram
WEBAPP_URL = os.environ["WEBAPP_URL"]    # https://.../index.html
MUDA = 3600                              # sekunde (saa 1)

logging.basicConfig(level=logging.WARNING)
db = sqlite3.connect("bot.db")
db.execute("CREATE TABLE IF NOT EXISTS video (id INTEGER PRIMARY KEY, file_id TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS futa (chat INTEGER, msg INTEGER, saa REAL)")
db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY)")
db.execute("CREATE TABLE IF NOT EXISTS zamu (user INTEGER PRIMARY KEY, n INTEGER)")
db.execute("CREATE TABLE IF NOT EXISTS majibu (chat INTEGER PRIMARY KEY, saa REAL)")
db.execute("CREATE TABLE IF NOT EXISTS mipangilio (k TEXT PRIMARY KEY, v TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS maneno (neno TEXT PRIMARY KEY, jibu TEXT)")
db.commit()

def soma(k, chaguo):
    row = db.execute("SELECT v FROM mipangilio WHERE k=?", (k,)).fetchone()
    return row[0] if row else chaguo

def weka(k, v):
    db.execute("REPLACE INTO mipangilio VALUES (?,?)", (k, v))
    db.commit()

def video_zote():
    # VIDEO_ID kwenye Render: misimbo ikitenganishwa kwa koma
    ids = [v.strip() for v in os.environ.get("VIDEO_ID", "").split(",") if v.strip()]
    for (v,) in db.execute("SELECT file_id FROM video ORDER BY id").fetchall():
        if v not in ids:
            ids.append(v)
    return ids

def hifadhi_user(uid):
    db.execute("INSERT OR IGNORE INTO users VALUES (?)", (uid,))
    db.commit()

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = ("How it works:\n1. Press /start\n2. Tap Unlock video and open the ad\n"
            "3. Get your video. It is deleted after 1 hour.")
    if update.effective_user.id == ADMIN_ID:
        text += "\n\nAdmin:\nSend a video to set it\n/stats\n/broadcast your message\n/auto on|off\n/jibu message\n/neno word = reply"
    await update.message.reply_text(text)

async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Your ID: {update.effective_user.id}")

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    n = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    await update.message.reply_text(f"👥 Users: {n}")

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    parts = update.message.text.split(maxsplit=1)
    if len(parts) < 2:
        await update.message.reply_text("Usage: /broadcast your message")
        return
    sent = 0
    for (uid,) in db.execute("SELECT id FROM users").fetchall():
        try:
            await context.bot.send_message(uid, parts[1])
            sent += 1
        except Exception as e:
            logging.warning("Broadcast failed: %s", e)
        await asyncio.sleep(0.05)
    await update.message.reply_text(f"✅ Sent to {sent} users.")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    hifadhi_user(update.effective_user.id)
    kitufe = KeyboardButton("🔓 Unlock video", web_app=WebAppInfo(WEBAPP_URL))
    await update.message.reply_text(
        "Open one short ad to unlock the video. It will be deleted after 1 hour.",
        reply_markup=ReplyKeyboardMarkup([[kitufe]], resize_keyboard=True))

async def karibisha(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ombi = update.chat_join_request
    hifadhi_user(ombi.from_user.id)
    kitufe = KeyboardButton("🔓 Unlock video", web_app=WebAppInfo(WEBAPP_URL))
    try:
        await context.bot.send_message(
            ombi.user_chat_id,
            f"👋 Welcome {ombi.from_user.first_name} to {ombi.chat.title}!\n"
            "Tap the button below to unlock the video.",
            reply_markup=ReplyKeyboardMarkup([[kitufe]], resize_keyboard=True))
    except Exception as e:
        logging.warning("Ujumbe wa karibu haukutumwa: %s", e)
    await ombi.approve()
    try:
        m = await context.bot.send_message(
            ombi.chat.id, f"👋 Welcome {ombi.from_user.first_name}!")
        db.execute("INSERT INTO futa VALUES (?,?,?)", (m.chat_id, m.message_id, time.time() + 60))
        db.commit()
        context.job_queue.run_once(futa_ujumbe, 60, data=(m.chat_id, m.message_id))
    except Exception as e:
        logging.warning("Channel welcome failed: %s", e)

async def pokea_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    fid = update.message.video.file_id
    if fid not in video_zote():
        db.execute("INSERT INTO video (file_id) VALUES (?)", (fid,))
        db.commit()
    await update.message.reply_text(
        f"✅ Video saved. Total: {len(video_zote())}. Add this code to VIDEO_ID on Render:")
    await update.message.reply_text(fid)

async def futa_ujumbe(context: ContextTypes.DEFAULT_TYPE):
    chat, msg = context.job.data
    try:
        await context.bot.delete_message(chat, msg)
    except Exception as e:
        logging.warning("Imeshindwa kufuta: %s", e)
    db.execute("DELETE FROM futa WHERE chat=? AND msg=?", (chat, msg))
    db.commit()

async def baada_ya_tangazo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.web_app_data.data != "tangazo_limeisha":
        return
    ids = video_zote()
    if not ids:
        await update.message.reply_text("No video available right now.")
        return
    uid = update.effective_user.id
    row = db.execute("SELECT n FROM zamu WHERE user=?", (uid,)).fetchone()
    n = row[0] if row else 0
    m = await update.message.reply_video(
        ids[n % len(ids)], caption="🎬 Enjoy your video!\n⏳ It will be deleted after 1 hour.\n\n📢 Join our channel:\nhttps://t.me/+zO1v-pdqlxUyZjU0",
        protect_content=True)
    db.execute("REPLACE INTO zamu VALUES (?,?)", (uid, n + 1))
    db.execute("INSERT INTO futa VALUES (?,?,?)", (m.chat_id, m.message_id, time.time() + MUDA))
    db.commit()
    context.job_queue.run_once(futa_ujumbe, MUDA, data=(m.chat_id, m.message_id))
    await update.message.reply_text("Tap Unlock video again for the next video.")

# Jibu la moja kwa moja kwenye akaunti yako (Chat Automation)
JIBU = os.environ.get("AUTO_REPLY", "Hello! I got your message and will reply soon.")

async def jibu_moja_kwa_moja(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.business_message
    # Usijibu ujumbe ulioutuma mwenyewe
    if msg.from_user.id == ADMIN_ID or msg.from_user.is_bot:
        return
    # Hakikisha ni akaunti yako tu, si ya mtu mwingine aliyeunganisha bot hii
    conn = await context.bot.get_business_connection(msg.business_connection_id)
    if conn.user.id != ADMIN_ID:
        return
    if soma("auto", "on") != "on":
        return
    # Majibu ya maneno maalum (hayana kikomo cha saa 24)
    maandishi = (msg.text or msg.caption or "").lower()
    for neno, jibu in db.execute("SELECT neno, jibu FROM maneno").fetchall():
        if re.search(rf"(?<!\w){re.escape(neno)}(?!\w)", maandishi):
            await msg.reply_text(jibu)
            return
    row = db.execute("SELECT saa FROM majibu WHERE chat=?", (msg.chat.id,)).fetchone()
    if row and time.time() - row[0] < 86400:   # mara moja kwa saa 24
        return
    await msg.reply_text(soma("jibu", JIBU))
    db.execute("REPLACE INTO majibu VALUES (?,?)", (msg.chat.id, time.time()))
    db.commit()

# Amri za mmiliki (tuma kwenye chat ya bot yako)
async def auto_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    if context.args and context.args[0].lower() in ("on", "off"):
        weka("auto", context.args[0].lower())
    await update.message.reply_text(f"Auto reply: {soma('auto', 'on')}\nUse /auto on or /auto off")

async def jibu_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    parts = update.message.text.split(maxsplit=1)
    if len(parts) == 2:
        weka("jibu", parts[1])
    await update.message.reply_text(f"Current message:\n{soma('jibu', JIBU)}")

async def neno_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    parts = update.message.text.split(maxsplit=1)
    if len(parts) == 2:
        neno, _, jibu = parts[1].partition("=")
        neno, jibu = neno.strip().lower(), jibu.strip()
        if neno and jibu:
            db.execute("REPLACE INTO maneno VALUES (?,?)", (neno, jibu))
        elif neno:   # bila "=" jibu, neno linafutwa
            db.execute("DELETE FROM maneno WHERE neno=?", (neno,))
        db.commit()
    orodha = "\n".join(f"{n} = {j}" for n, j in db.execute("SELECT * FROM maneno"))
    await update.message.reply_text(
        (orodha or "No keywords yet.")[:3500] + "\n\nAdd: /neno price = The price is ...\nDelete: /neno price")

async def rejesha(app: Application):
    await app.bot.set_chat_menu_button(menu_button=MenuButtonCommands())
    # Bot ikizimwa na kuwashwa, bado inakumbuka video za kufuta
    for chat, msg, saa in db.execute("SELECT * FROM futa").fetchall():
        app.job_queue.run_once(futa_ujumbe, max(saa - time.time(), 1), data=(chat, msg))

# Render (web service) inahitaji bot isikilize kwenye port
class Afya(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()
    def do_GET(self):
        self.do_HEAD()
        self.wfile.write(b"OK")

port = int(os.environ.get("PORT", 10000))
threading.Thread(target=HTTPServer(("0.0.0.0", port), Afya).serve_forever, daemon=True).start()

app = Application.builder().token(TOKEN).post_init(rejesha).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("help", help_cmd))
app.add_handler(CommandHandler("id", my_id))
app.add_handler(CommandHandler("stats", stats))
app.add_handler(CommandHandler("broadcast", broadcast))
app.add_handler(CommandHandler("auto", auto_cmd))
app.add_handler(CommandHandler("jibu", jibu_cmd))
app.add_handler(CommandHandler("neno", neno_cmd))
app.add_handler(ChatJoinRequestHandler(karibisha))
app.add_handler(MessageHandler(filters.UpdateType.MESSAGE & filters.VIDEO & filters.ChatType.PRIVATE, pokea_video))
app.add_handler(MessageHandler(filters.UpdateType.MESSAGE & filters.StatusUpdate.WEB_APP_DATA, baada_ya_tangazo))
app.add_handler(MessageHandler(filters.UpdateType.BUSINESS_MESSAGE, jibu_moja_kwa_moja))
from group import sajili   # ulinzi wa group (group.py)
sajili(app, db)
app.run_polling(allowed_updates=Update.ALL_TYPES)
