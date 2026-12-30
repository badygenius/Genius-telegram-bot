import re, time, logging
from telegram import Update, ChatPermissions
from telegram.ext import (ApplicationHandlerStop, CommandHandler, MessageHandler,
                          ContextTypes, filters)

LINK = re.compile(r"(https?://|www\.|t\.me/|telegram\.me/|\b[a-z0-9-]+\.(com|net|org|me|io|xyz|info|co|tz|ly|app|link|site|online)\b)", re.I)
NGONO = re.compile(r"(?<![a-z])(sex|sexy|porn\w*|xxx+|xnxx|xvideos|nude\w*|naked|horny|pussy|dick|boobs?|blowjob|onlyfans|escorts?|"
                   r"ngono|uchi|kutombana|kutomba|kutombwa|tomba|mboo|kuma|matako|malaya|utamu)(?![a-z])", re.I)
WATOTO = re.compile(r"(?<![a-z])(child\w*|kids?|minors?|underage|teens?|schoolgirl|schoolboy|mtoto|watoto|mwanafunzi|wanafunzi|"
                    r"(miaka|umri)\s*(wa\s*)?(1[0-7]|[1-9])|(1[0-7]|[1-9])\s*(yrs?|years?|yo))(?![a-z0-9])", re.I)
RUHUSA_AMRI = ("/sheria", "/mimi")

def sajili(app, db):
    db.execute("CREATE TABLE IF NOT EXISTS ongezo (chat INTEGER, mtu INTEGER, aliyemuongeza INTEGER, PRIMARY KEY (chat, mtu))")
    db.execute("CREATE TABLE IF NOT EXISTS huru (chat INTEGER, mtu INTEGER, PRIMARY KEY (chat, mtu))")
    db.execute("CREATE TABLE IF NOT EXISTS onyo (chat INTEGER, mtu INTEGER, n INTEGER, PRIMARY KEY (chat, mtu))")
    db.execute("CREATE TABLE IF NOT EXISTS idadi (chat INTEGER PRIMARY KEY, n INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS matusi (chat INTEGER, neno TEXT, PRIMARY KEY (chat, neno))")
    db.commit()
    bios, admins = {}, {}

    def inahitajika(chat):
        r = db.execute("SELECT n FROM idadi WHERE chat=?", (chat,)).fetchone()
        return r[0] if r else 3

    def ameongeza(chat, mtu):
        return db.execute("SELECT COUNT(*) FROM ongezo WHERE chat=? AND aliyemuongeza=?", (chat, mtu)).fetchone()[0]

    async def ni_admin(context, msg):
        if msg.sender_chat and msg.sender_chat.id == msg.chat.id:   # admin asiyejulikana
            return True
        saa, ids = admins.get(msg.chat.id, (0, set()))
        if time.time() - saa > 300:
            ids = {a.user.id for a in await context.bot.get_chat_administrators(msg.chat.id)}
            admins[msg.chat.id] = (time.time(), ids)
        return msg.from_user.id in ids

    async def futa(context):
        try:
            await context.bot.delete_message(*context.job.data)
        except Exception as e:
            logging.warning("Kufuta kumeshindikana: %s", e)

    async def tuma(context, chat, text, sekunde=30):
        m = await context.bot.send_message(chat, text, parse_mode="HTML")
        context.job_queue.run_once(futa, sekunde, data=(chat, m.message_id))

    async def nyamazisha(context, chat, mtu, sekunde):
        try:
            await context.bot.restrict_chat_member(
                chat, mtu, ChatPermissions.no_permissions(), until_date=int(time.time()) + sekunde)
        except Exception as e:
            logging.warning("Kunyamazisha kumeshindikana: %s", e)

    async def bio_ina_link(context, mtu):
        saa, ina = bios.get(mtu, (0, False))
        if time.time() - saa > 600:
            try:
                bio = (await context.bot.get_chat(mtu)).bio or ""
                ina = bool(LINK.search(bio) or re.search(r"@\w{4,}", bio))
            except Exception as e:
                logging.warning("Bio haikusomeka: %s", e)
                ina = False
            bios[mtu] = (time.time(), ina)
        return ina

    async def wapya(update: Update, context: ContextTypes.DEFAULT_TYPE):
        msg = update.message
        for mtu in msg.new_chat_members:
            if mtu.is_bot:
                continue
            mwongezaji = msg.from_user
            if mwongezaji and mwongezaji.id != mtu.id:
                db.execute("INSERT OR IGNORE INTO ongezo VALUES (?,?,?)", (msg.chat.id, mtu.id, mwongezaji.id))
                db.commit()
            n = inahitajika(msg.chat.id)
            await tuma(context, msg.chat.id,
                f"👋 Welcome {mtu.mention_html()}!\n\n📌 To send messages, add {n} people.\n"
                "🚫 No links (not even in your bio).\n🔞 Nothing sexual involving under-18s. No photos or videos.\n🤝 Respect others.\n\nType /mimi to see your count.", 120)

    async def linda(update: Update, context: ContextTypes.DEFAULT_TYPE):
        msg = update.effective_message
        chat = msg.chat.id
        if msg.is_automatic_forward or await ni_admin(context, msg):
            return
        if msg.sender_chat:                      # anayetuma kwa jina la channel
            await msg.delete()
            raise ApplicationHandlerStop
        mtu = msg.from_user
        if mtu.is_bot:
            return
        jina = mtu.mention_html()
        maandishi = msg.text or msg.caption or ""
        huru = db.execute("SELECT 1 FROM huru WHERE chat=? AND mtu=?", (chat, mtu.id)).fetchone()
        entities = list(msg.entities) + list(msg.caption_entities)
        ina_link = bool(LINK.search(maandishi)) or any(e.type in ("url", "text_link") for e in entities)
        matusi = any(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", maandishi.lower())
                     for (n,) in db.execute("SELECT neno FROM matusi WHERE chat=?", (chat,)))

        async def kataa(sababu):
            await msg.delete()
            await tuma(context, chat, f"{jina}, {sababu}")
            raise ApplicationHandlerStop

        # Picha, video, GIF, stika na mafaili haviruhusiwi (bot haiwezi kukagua ndani yake)
        if (msg.photo or msg.video or msg.video_note or msg.animation or msg.sticker
                or msg.document or msg.story or msg.paid_media):
            await kataa("photos, videos, GIFs, stickers and files are not allowed.")

        # Mazungumzo ya kikubwa yanaruhusiwa, ila chochote cha kingono kinachotaja watoto kinafutwa
        yote = f"{maandishi} {mtu.full_name} {mtu.username or ''}"
        ngono = bool(NGONO.search(yote) and WATOTO.search(yote))
        if ina_link or matusi or ngono:
            r = db.execute("SELECT n FROM onyo WHERE chat=? AND mtu=?", (chat, mtu.id)).fetchone()
            n = (r[0] if r else 0) + 1
            db.execute("REPLACE INTO onyo VALUES (?,?,?)", (chat, mtu.id, n % 3))
            db.commit()
            if n >= 3:
                await nyamazisha(context, chat, mtu.id, 3600)
                await kataa("you are muted for 1 hour after 3 warnings.")
            await kataa(f"{'sexual content involving children is' if ngono else 'links are' if ina_link else 'that language is'} not allowed. Warning {n}/3.")

        if not huru:
            if await bio_ina_link(context, mtu.id):
                await kataa("remove the link/username from your bio to send messages.")
            amri = maandishi.split()[0].split("@")[0] if maandishi else ""
            baki = inahitajika(chat) - ameongeza(chat, mtu.id)
            if baki > 0 and amri not in RUHUSA_AMRI:
                await kataa(f"add {baki} more people to send messages.")

    async def sheria(update: Update, context: ContextTypes.DEFAULT_TYPE):
        n = inahitajika(update.effective_chat.id)
        await tuma(context, update.effective_chat.id,
            f"📋 <b>Rules</b>\n1. Add {n} people before sending messages\n2. No links (not even in your bio)\n"
            "3. No insults\n4. Nothing sexual involving anyone under 18\n5. No photos, videos, GIFs, stickers or files", 90)

    async def mimi(update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat, mtu = update.effective_chat.id, update.effective_user
        await tuma(context, chat, f"{mtu.mention_html()}, you have added {ameongeza(chat, mtu.id)}/{inahitajika(chat)} people.")

    async def idadi(update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat.id
        if not await ni_admin(context, update.effective_message):
            return
        if context.args and context.args[0].isdecimal():
            db.execute("REPLACE INTO idadi VALUES (?,?)", (chat, min(int(context.args[0]), 100)))
            db.commit()
        await tuma(context, chat, f"People to add: {inahitajika(chat)}")

    async def ruhusu(update: Update, context: ContextTypes.DEFAULT_TYPE):
        msg = update.effective_message
        if not await ni_admin(context, msg):
            return
        if not msg.reply_to_message:
            await tuma(context, msg.chat.id, "Reply to a person's message with /ruhusu")
            return
        mtu = msg.reply_to_message.from_user
        db.execute("INSERT OR IGNORE INTO huru VALUES (?,?)", (msg.chat.id, mtu.id))
        db.commit()
        await tuma(context, msg.chat.id, f"✅ {mtu.mention_html()} is now allowed.")

    async def zuia(update: Update, context: ContextTypes.DEFAULT_TYPE):
        msg = update.effective_message
        if not await ni_admin(context, msg) or not context.args:
            return
        db.execute("INSERT OR IGNORE INTO matusi VALUES (?,?)", (msg.chat.id, " ".join(context.args).lower()))
        db.commit()
        await msg.delete()
        await tuma(context, msg.chat.id, "✅ Word blocked.")

    g = filters.ChatType.GROUPS
    app.add_handler(MessageHandler(g & ~filters.StatusUpdate.ALL, linda), group=-1)
    app.add_handler(MessageHandler(g & filters.StatusUpdate.NEW_CHAT_MEMBERS, wapya), group=-1)
    for jina, kazi in (("sheria", sheria), ("mimi", mimi), ("idadi", idadi), ("ruhusu", ruhusu), ("zuia", zuia)):
        app.add_handler(CommandHandler(jina, kazi, filters=g))
