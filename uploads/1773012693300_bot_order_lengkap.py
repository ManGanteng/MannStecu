from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
import sqlite3
import random
import time

# ================= CONFIG =================
TOKEN = "ISI_TOKEN_BOT_KAMU"
HARGA_NOMOR = 5000
ADMIN_IDS = [123456789]  # GANTI dengan Telegram user_id admin
# =========================================

# ============== DATABASE ==================
db = sqlite3.connect("orderbot.db", check_same_thread=False)
cur = db.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    saldo INTEGER DEFAULT 0,
    total_order INTEGER DEFAULT 0,
    banned INTEGER DEFAULT 0
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    nomor TEXT,
    otp TEXT,
    status TEXT,
    created_at INTEGER
)
""")
db.commit()
# =========================================


# ============ HELPERS =====================
def is_admin(user_id):
    return user_id in ADMIN_IDS

def get_user(user_id):
    cur.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    user = cur.fetchone()
    if not user:
        cur.execute("INSERT INTO users (user_id) VALUES (?)", (user_id,))
        db.commit()
        return (user_id, 0, 0, 0)
    return user

def provider_nomor():
    # SIMULASI PROVIDER NOMOR (GANTI DENGAN API RESMI)
    return "628" + str(random.randint(1000000000, 9999999999))

def provider_otp():
    # SIMULASI OTP (GANTI DENGAN API RESMI)
    return str(random.randint(100000, 999999))
# =========================================


# ============== START =====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = get_user(update.effective_user.id)
    if user[3] == 1:
        await update.message.reply_text("❌ Akun kamu dibanned.")
        return

    menu = [
        ["🛒 Order Nomor"],
        ["🔑 Ambil OTP"],
        ["💳 Top Up"],
        ["📊 Riwayat"],
        ["💬 Admin"]
    ]

    text = f"""
🤖 BOT ORDER NOMOR TELEGRAM

💰 Saldo : Rp {user[1]}
🛍 Total Order : {user[2]}

Pilih menu di bawah:
"""

    await update.message.reply_text(
        text,
        reply_markup=ReplyKeyboardMarkup(menu, resize_keyboard=True)
    )
# =========================================


# ============ ORDER NOMOR =================
async def order_nomor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = get_user(user_id)

    if user[3] == 1:
        await update.message.reply_text("❌ Akun kamu dibanned.")
        return

    if user[1] < HARGA_NOMOR:
        await update.message.reply_text("❌ Saldo tidak cukup")
        return

    nomor = provider_nomor()

    cur.execute(
        "UPDATE users SET saldo=saldo-?, total_order=total_order+1 WHERE user_id=?",
        (HARGA_NOMOR, user_id)
    )
    cur.execute(
        "INSERT INTO orders (user_id, nomor, status, created_at) VALUES (?, ?, ?, ?)",
        (user_id, nomor, "WAITING_OTP", int(time.time()))
    )
    db.commit()

    await update.message.reply_text(f"""
✅ ORDER BERHASIL

📱 Nomor : {nomor}
⏳ Status : Menunggu OTP
""")
# =========================================


# =============== OTP ======================
async def ambil_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    cur.execute(
        "SELECT id, nomor, created_at FROM orders WHERE user_id=? AND status='WAITING_OTP'",
        (user_id,)
    )
    order = cur.fetchone()

    if not order:
        await update.message.reply_text("❌ Tidak ada OTP aktif")
        return

    # Timeout OTP 5 menit
    if int(time.time()) - order[2] > 300:
        cur.execute("UPDATE orders SET status='EXPIRED' WHERE id=?", (order[0],))
        db.commit()
        await update.message.reply_text("⏱ OTP kadaluarsa")
        return

    otp = provider_otp()

    cur.execute(
        "UPDATE orders SET otp=?, status='DONE' WHERE id=?",
        (otp, order[0])
    )
    db.commit()

    await update.message.reply_text(f"""
🔑 OTP DITERIMA

📱 Nomor : {order[1]}
🔐 OTP : {otp}
""")
# =========================================


# ============== RIWAYAT ===================
async def riwayat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cur.execute("SELECT nomor, status FROM orders WHERE user_id=?", (user_id,))
    data = cur.fetchall()

    if not data:
        await update.message.reply_text("📭 Belum ada order")
        return

    text = "📊 RIWAYAT ORDER\n\n"
    for d in data:
        text += f"📱 {d[0]} | {d[1]}\n"

    await update.message.reply_text(text)
# =========================================


# ============== TOP UP ====================
async def topup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("""
💳 TOP UP SALDO

Transfer ke:
DANA / QRIS

Setelah transfer, kirim bukti ke admin.
""")
# =========================================


# ============== ADMIN =====================
async def addsaldo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return

    try:
        user_id = int(context.args[0])
        amount = int(context.args[1])
        cur.execute("UPDATE users SET saldo=saldo+? WHERE user_id=?", (amount, user_id))
        db.commit()
        await update.message.reply_text("✅ Saldo berhasil ditambahkan")
    except:
        await update.message.reply_text("Format: /addsaldo user_id jumlah")

async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    try:
        user_id = int(context.args[0])
        cur.execute("UPDATE users SET banned=1 WHERE user_id=?", (user_id,))
        db.commit()
        await update.message.reply_text("🚫 User dibanned")
    except:
        await update.message.reply_text("Format: /ban user_id")
# =========================================


# =============== MENU =====================
async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    t = update.message.text

    if t == "🛒 Order Nomor":
        await order_nomor(update, context)
    elif t == "🔑 Ambil OTP":
        await ambil_otp(update, context)
    elif t == "📊 Riwayat":
        await riwayat(update, context)
    elif t == "💳 Top Up":
        await topup(update, context)
    elif t == "💬 Admin":
        await update.message.reply_text("Hubungi admin")
# =========================================


# =============== RUN ======================
app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("addsaldo", addsaldo))
app.add_handler(CommandHandler("ban", ban))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, menu_handler))
app.run_polling()
# =========================================
