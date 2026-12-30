import os, time, asyncio, sqlite3, logging, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove, WebAppInfo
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
db.commit()

def hifadhi_user(uid):
    db.execute("INSERT OR IGNORE INTO users VALUES (?)", (uid,))
    db.commit()

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = ("How it works:\n1. Press /start\n2. Tap Unlock video and open the ad\n"
            "3. Get your video. It is deleted after 1 hour.")
    if update.effective_user.id == ADMIN_ID:
        text += "\n\nAdmin:\nSend a video to set it\n/stats\n/broadcast your message"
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
    db.execute("REPLACE INTO video VALUES (1, ?)", (update.message.video.file_id,))
    db.commit()
    await update.message.reply_text(
        "✅ Video saved. On Render, set this as VIDEO_ID:")
    await update.message.reply_text(update.message.video.file_id)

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
    row = db.execute("SELECT file_id FROM video WHERE id=1").fetchone()
    video = row[0] if row else os.environ.get("VIDEO_ID")
    if not video:
        await update.message.reply_text("No video available right now.")
        return
    m = await update.message.reply_video(
        video, caption="⏳ This video will be deleted after 1 hour.",
        protect_content=True, reply_markup=ReplyKeyboardRemove())
    db.execute("INSERT INTO futa VALUES (?,?,?)", (m.chat_id, m.message_id, time.time() + MUDA))
    db.commit()
    context.job_queue.run_once(futa_ujumbe, MUDA, data=(m.chat_id, m.message_id))
    await update.message.reply_text("To watch it again, press /start")

async def rejesha(app: Application):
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
app.add_handler(ChatJoinRequestHandler(karibisha))
app.add_handler(MessageHandler(filters.VIDEO & filters.ChatType.PRIVATE, pokea_video))
app.add_handler(MessageHandler(filters.StatusUpdate.WEB_APP_DATA, baada_ya_tangazo))
app.run_polling()
