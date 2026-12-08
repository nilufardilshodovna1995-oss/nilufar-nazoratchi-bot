import os, re, sqlite3, logging
from datetime import datetime, timezone
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
)

TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
DB_PATH = os.getenv("DB_PATH", "nazoratchi.sqlite3")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("nilufar-bot")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS students(
          user_id INTEGER PRIMARY KEY, name TEXT NOT NULL, username TEXT,
          joined_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS homework(
          id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
          instructions TEXT NOT NULL, deadline TEXT, answer_key TEXT,
          points REAL DEFAULT 10, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS submissions(
          id INTEGER PRIMARY KEY AUTOINCREMENT, homework_id INTEGER NOT NULL,
          user_id INTEGER NOT NULL, answer TEXT NOT NULL, score REAL,
          status TEXT NOT NULL DEFAULT 'pending', feedback TEXT,
          submitted_at TEXT NOT NULL,
          UNIQUE(homework_id,user_id)
        );
        CREATE TABLE IF NOT EXISTS attendance(
          lesson_id TEXT NOT NULL, user_id INTEGER NOT NULL,
          status TEXT NOT NULL, marked_at TEXT NOT NULL,
          PRIMARY KEY(lesson_id,user_id)
        );
        """)

def is_admin(user_id):
    return user_id in ADMIN_IDS

def now():
    return datetime.now().astimezone().isoformat(timespec="minutes")

def register_student(user):
    name = " ".join(x for x in [user.first_name, user.last_name] if x) or str(user.id)
    with db() as c:
        c.execute("""INSERT INTO students(user_id,name,username,joined_at)
        VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
        name=excluded.name, username=excluded.username""",
        (user.id, name, user.username or "", now()))

def menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📚 Uyga vazifalar", callback_data="hw_list"),
         InlineKeyboardButton("🗓 Davomat", callback_data="attendance")],
        [InlineKeyboardButton("📊 Mening natijam", callback_data="my_stats"),
         InlineKeyboardButton("🏆 Reyting", callback_data="leaderboard")],
        [InlineKeyboardButton("ℹ️ Yordam", callback_data="help")]
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    register_student(update.effective_user)
    await update.message.reply_text(
        "Assalomu alaykum! 👋\\nNilufar Turk Tili nazorat botiga xush kelibsiz.\\n"
        "Quyidagi menyudan foydalaning.", reply_markup=menu()
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
      "📌 O‘quvchilar: /start — menyu, /submit — vazifa javobini yuborish.\\n\\n"
      "👩‍🏫 O‘qituvchi buyruqlari:\\n"
      "/newhw Sarlavha | Ko‘rsatma | YYYY-MM-DD HH:MM | 1A 2B 3C | ball\\n"
      "/attendance YYYY-MM-DD — davomat ochish\\n"
      "/report — umumiy hisobot\\n"
      "/grade USER_ID BALL IZOH — yozma ishni baholash\\n"
      "/setadmin — bu buyruq faqat ADMIN_IDS sozlangan bo‘lsa ishlaydi."
    )
    await update.effective_message.reply_text(text)

async def newhw(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return await update.message.reply_text("Bu buyruq faqat o‘qituvchi uchun.")
    raw = update.message.text.partition(" ")[2]
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) < 2:
        return await update.message.reply_text(
          "Format: /newhw Sarlavha | Ko‘rsatma | YYYY-MM-DD HH:MM | 1A 2B 3C | ball"
        )
    title, instructions = parts[0], parts[1]
    deadline = parts[2] if len(parts) > 2 and parts[2] else None
    key = parts[3] if len(parts) > 3 and parts[3] else None
    try: points = float(parts[4]) if len(parts) > 4 and parts[4] else 10
    except ValueError: points = 10
    with db() as c:
        cur = c.execute("INSERT INTO homework(title,instructions,deadline,answer_key,points,created_at) VALUES(?,?,?,?,?,?)",
                        (title, instructions, deadline, key, points, now()))
        hw_id = cur.lastrowid
    msg = f"📚 Yangi uyga vazifa: {title}\\n\\n{instructions}\\n\\n"
    if deadline: msg += f"⏰ Muddat: {deadline}\\n"
    msg += f"Javobni botga shaxsiy chatda /submit {hw_id} javob ko‘rinishida yuboring."
    await update.message.reply_text(f"Vazifa #{hw_id} yaratildi.")
    await context.bot.send_message(update.effective_chat.id, msg)

async def submit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    register_student(update.effective_user)
    raw = update.message.text.partition(" ")[2].strip()
    m = re.match(r"^(\\d+)\\s+(.+)$", raw, re.S)
    if not m:
        return await update.message.reply_text("Format: /submit VAZIFA_ID javobingiz\\nMasalan: /submit 1 1A 2B 3C")
    hw_id, answer = int(m.group(1)), m.group(2).strip()
    with db() as c:
        hw = c.execute("SELECT * FROM homework WHERE id=?", (hw_id,)).fetchone()
        if not hw:
            return await update.message.reply_text("Bunday vazifa topilmadi.")
        if hw["deadline"]:
            try:
                deadline = datetime.fromisoformat(hw["deadline"])
                if datetime.now().astimezone() > deadline.astimezone():
                    return await update.message.reply_text("Topshirish muddati tugagan.")
            except Exception: pass
        score, status, feedback = None, "pending", "O‘qituvchi tekshiruvini kutmoqda."
        if hw["answer_key"]:
            key = dict(re.findall(r"(\\d+)\\s*([A-Za-zА-Яа-я])", hw["answer_key"].upper()))
            ans = dict(re.findall(r"(\\d+)\\s*([A-Za-zА-Яа-я])", answer.upper()))
            if key:
                correct = sum(1 for q,a in key.items() if ans.get(q) == a)
                score = round(hw["points"] * correct / len(key), 2)
                status = "checked"
                feedback = f"Avtomatik tekshirildi: {correct}/{len(key)} ta to‘g‘ri."
        c.execute("""INSERT INTO submissions(homework_id,user_id,answer,score,status,feedback,submitted_at)
          VALUES(?,?,?,?,?,?,?) ON CONFLICT(homework_id,user_id) DO UPDATE SET
          answer=excluded.answer, score=excluded.score, status=excluded.status,
          feedback=excluded.feedback, submitted_at=excluded.submitted_at""",
          (hw_id, update.effective_user.id, answer, score, status, feedback, now()))
    if score is not None:
        await update.message.reply_text(f"✅ Javobingiz tekshirildi.\\n{feedback}\\nBall: {score}/{hw['points']}")
    else:
        await update.message.reply_text("📩 Javobingiz qabul qilindi. Yozma ish o‘qituvchi tekshiruviga yuborildi.")
        for admin in ADMIN_IDS:
            await context.bot.send_message(admin, f"📝 Tekshirish kerak: {update.effective_user.full_name}\\nVazifa #{hw_id}: {hw['title']}\\nJavob: {answer}\\nUSER_ID: {update.effective_user.id}")

async def attendance_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return await update.message.reply_text("Bu buyruq faqat o‘qituvchi uchun.")
    lesson_id = context.args[0] if context.args else datetime.now().strftime("%Y-%m-%d")
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Darsdaman", callback_data=f"att:{lesson_id}")]])
    await update.message.reply_text(f"🗓 {lesson_id} darsi uchun davomat ochildi. O‘quvchilar tugmani bosing.", reply_markup=kb)

async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    uid = q.from_user.id
    register_student(q.from_user)
    if data.startswith("att:"):
        lesson_id = data.split(":",1)[1]
        with db() as c:
            c.execute("INSERT OR REPLACE INTO attendance VALUES(?,?,?,?)", (lesson_id,uid,"present",now()))
        return await q.edit_message_text(f"🗓 {lesson_id} davomatida qatnashganingiz qayd etildi.")
    if data == "hw_list":
        with db() as c: rows = c.execute("SELECT id,title,deadline FROM homework ORDER BY id DESC LIMIT 10").fetchall()
        if not rows: return await q.edit_message_text("Hozircha vazifa yo‘q.", reply_markup=menu())
        out = "📚 Oxirgi vazifalar:\\n" + "\\n".join(f"#{r['id']} — {r['title']}"+(f" (muddat: {r['deadline']})" if r['deadline'] else "") for r in rows)
        return await q.edit_message_text(out + "\\n\\nJavob: /submit ID javob", reply_markup=menu())
    if data == "attendance":
        return await q.edit_message_text("Davomat faqat o‘qituvchi ochgan dars tugmasi orqali belgilanadi.", reply_markup=menu())
    if data == "my_stats":
        with db() as c:
            h = c.execute("SELECT COUNT(*) n, SUM(CASE WHEN status='checked' THEN 1 ELSE 0 END) done, COALESCE(SUM(score),0) pts FROM submissions WHERE user_id=?", (uid,)).fetchone()
            a = c.execute("SELECT COUNT(*) n FROM attendance WHERE user_id=? AND status='present'", (uid,)).fetchone()
        return await q.edit_message_text(f"📊 Sizning natijangiz\\nTopshirilgan vazifalar: {h['n']}\\nTekshirilganlari: {h['done'] or 0}\\nJami ball: {h['pts']}\\nDavomat: {a['n']}", reply_markup=menu())
    if data == "leaderboard":
        with db() as c:
            rows = c.execute("""SELECT s.name,COALESCE(SUM(sub.score),0) pts,COUNT(sub.id) cnt
              FROM students s LEFT JOIN submissions sub ON s.user_id=sub.user_id
              GROUP BY s.user_id ORDER BY pts DESC,cnt DESC LIMIT 10""").fetchall()
        out = "🏆 Faollik reytingi\\n" + ("\\n".join(f"{i+1}. {r['name']} — {r['pts']} ball" for i,r in enumerate(rows)) or "Hali natijalar yo‘q.")
        return await q.edit_message_text(out, reply_markup=menu())
    if data == "help":
        return await q.edit_message_text("Vazifalar bo‘limidan vazifani ko‘ring. Javobni shaxsiy chatda /submit ID javob shaklida yuboring.", reply_markup=menu())

async def report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return await update.message.reply_text("Bu buyruq faqat o‘qituvchi uchun.")
    with db() as c:
        students = c.execute("SELECT COUNT(*) n FROM students").fetchone()["n"]
        hws = c.execute("SELECT COUNT(*) n FROM homework").fetchone()["n"]
        subs = c.execute("SELECT COUNT(*) n FROM submissions").fetchone()["n"]
        pending = c.execute("SELECT COUNT(*) n FROM submissions WHERE status='pending'").fetchone()["n"]
        no_sub = c.execute("""SELECT s.name FROM students s WHERE NOT EXISTS
          (SELECT 1 FROM submissions x WHERE x.user_id=s.user_id) ORDER BY s.name""").fetchall()
    text = f"📊 GURUH HISOBOTI\\nO‘quvchilar: {students}\\nVazifalar: {hws}\\nYuborilgan javoblar: {subs}\\nTekshiruv kutilmoqda: {pending}\\n"
    text += "\\nHali birorta vazifa yubormaganlar:\\n" + ("\\n".join(r["name"] for r in no_sub) or "Yo‘q")
    await update.message.reply_text(text)

async def grade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return await update.message.reply_text("Bu buyruq faqat o‘qituvchi uchun.")
    raw = update.message.text.partition(" ")[2]
    m = re.match(r"^(\\d+)\\s+(\\d+(?:\\.\\d+)?)\\s+(.+)$", raw, re.S)
    if not m: return await update.message.reply_text("Format: /grade USER_ID BALL IZOH")
    uid, score, note = int(m.group(1)), float(m.group(2)), m.group(3)
    with db() as c:
        row = c.execute("SELECT id FROM submissions WHERE user_id=? AND status='pending' ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
        if not row: return await update.message.reply_text("Bu o‘quvchi uchun kutilayotgan yozma ish topilmadi.")
        c.execute("UPDATE submissions SET score=?,status='checked',feedback=? WHERE id=?", (score,note,row["id"]))
    await context.bot.send_message(uid, f"📝 Yozma ishingiz baholandi.\\nBall: {score}\\nIzoh: {note}")
    await update.message.reply_text("Baholash saqlandi.")

async def unknown_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        await update.message.reply_text("Javob yuborish uchun /submit VAZIFA_ID javob shaklidan foydalaning.", reply_markup=menu())

def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN .env faylida ko‘rsatilmagan.")
    init_db()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("newhw", newhw))
    app.add_handler(CommandHandler("submit", submit))
    app.add_handler(CommandHandler("attendance", attendance_cmd))
    app.add_handler(CommandHandler("report", report))
    app.add_handler(CommandHandler("grade", grade))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown_text))
    log.info("Nilufar Nazoratchi Bot ishga tushdi")
    app.run_polling()

if __name__ == "__main__":
    main()
