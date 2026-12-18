import os, time, asyncio, aiosqlite, json, hmac, hashlib, random, string
from urllib.parse import parse_qsl
from datetime import datetime, timedelta
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

BOT_TOKEN = os.getenv("BOT_TOKEN", "SIZNING_BOT_TOKENINGIZ")
ADMIN_ID = int(os.getenv("ADMIN_ID", "SIZNING_TELEGRAM_IDINGIZ"))
WEBAPP_URL = "https://abzalbeksomidov.github.io/Legend_Games/"
DB_PATH = "legend_arena.db"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class AdminStates(StatesGroup):
    set_card = State()
    add_promo = State()
    add_channel = State()
    give_coin = State()

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY, name TEXT, username TEXT,
            coins INTEGER DEFAULT 1200, weekly_pts INTEGER DEFAULT 0, total_pts INTEGER DEFAULT 0,
            wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0, streak INTEGER DEFAULT 0, max_streak INTEGER DEFAULT 0,
            play_seconds INTEGER DEFAULT 0, game_stats TEXT DEFAULT '{}',
            owned_cards TEXT DEFAULT '["std"]', eq_card TEXT DEFAULT 'std',
            ads_today INTEGER DEFAULT 0, last_ad_day TEXT DEFAULT '', ref_by INTEGER DEFAULT 0
        )""")
        await db.execute("CREATE TABLE IF NOT EXISTS settings (k TEXT PRIMARY KEY, v TEXT)")
        await db.execute("CREATE TABLE IF NOT EXISTS promos (code TEXT PRIMARY KEY, reward INTEGER, uses_left INTEGER)")
        await db.execute("CREATE TABLE IF NOT EXISTS promo_used (user_id INTEGER, code TEXT, PRIMARY KEY(user_id, code))")
        await db.execute("CREATE TABLE IF NOT EXISTS channels (chat_id TEXT PRIMARY KEY, title TEXT, url TEXT, reward INTEGER)")
        await db.execute("CREATE TABLE IF NOT EXISTS ch_claimed (user_id INTEGER, chat_id TEXT, PRIMARY KEY(user_id, chat_id))")
        await db.execute("CREATE TABLE IF NOT EXISTS tx_history (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, title TEXT, amount TEXT, ts TEXT)")
        await db.execute("INSERT OR IGNORE INTO settings VALUES ('card', '8600 0000 0000 0000 (Admin)')")
        await db.execute("INSERT OR IGNORE INTO promos VALUES ('FILMORA2026', 500, 999)")
        await db.commit()

async def log_tx(db, uid: int, title: str, amount: str):
    ts = datetime.now().strftime("%d.%m %H:%M")
    await db.execute("INSERT INTO tx_history (user_id, title, amount, ts) VALUES (?, ?, ?, ?)", (uid, title, amount, ts))
def admin_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Karta raqamini o‘zgartirish", callback_data="adm_card")],
        [InlineKeyboardButton(text="🎟 Promokod qo‘shish", callback_data="adm_promo"),
         InlineKeyboardButton(text="📢 Kanal qo‘shish", callback_data="adm_ch")],
        [InlineKeyboardButton(text="🪙 Coin berish (ID)", callback_data="adm_give"),
         InlineKeyboardButton(text="📊 Statistika", callback_data="adm_stat")],
        [InlineKeyboardButton(text="🏆 Haftani yakunlash (Top-5 sovg‘a)", callback_data="adm_weekly_end")]
    ])

@dp.message(Command("start"))
async def cmd_start(msg: types.Message):
    uid = msg.from_user.id
    name = msg.from_user.first_name or "O‘yinchi"
    uname = msg.from_user.username or ""
    args = msg.text.split()
    room = args[1][5:] if len(args) > 1 and args[1].startswith("room_") and args[1][5:].isalnum() else ""
    ref_id = int(args[1]) if len(args) > 1 and args[1].isdigit() and int(args[1]) != uid else 0

    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM users WHERE user_id = ?", (uid,))
        exists = await cur.fetchone()
        if not exists:
            await db.execute("INSERT INTO users (user_id, name, username, ref_by) VALUES (?, ?, ?, ?)", (uid, name, uname, ref_id))
            await log_tx(db, uid, "🎁 Boshlang‘ich bonus", "+1 200 🪙")
            if ref_id:
                await db.execute("UPDATE users SET coins = coins + 300 WHERE user_id = ?", (ref_id,))
                await log_tx(db, ref_id, f"🤝 Do‘st taklifi ({name})", "+300 🪙")
                try: await bot.send_message(ref_id, f"🎉 Do‘stingiz <b>{name}</b> botga kirdi! Sizga <b>+300 Coin</b> berildi.", parse_mode="HTML")
                except: pass
        await db.commit()

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎮 O‘yinlar Arenasini Ochish", web_app=WebAppInfo(url=WEBAPP_URL + (f"?room={room}" if room else "")))],
        [InlineKeyboardButton(text="💳 To‘lov chekini yuborish", callback_data="send_receipt")]
    ])
    await msg.answer(
        f"🔥 <b>Salom, {name}! Legend Arenaga xush kelibsiz!</b>\n\n"
        f"⚽ 14 ta legenda o‘yinlar, haftalik Top-5 reyting va yulduzli kartalar sizni kutmoqda!\n"
        f"👇 O‘ynash uchun tugmani bosing:",
        reply_markup=kb, parse_mode="HTML"
    )

@dp.callback_query(F.data == "send_receipt")
async def ask_receipt(call: types.CallbackQuery):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT v FROM settings WHERE k = 'card'")
        card = (await cur.fetchone())[0]
    await call.message.answer(
        f"💳 <b>To‘lov kartasi:</b> <code>{card}</code>\n\n"
        f"📦 <b>Tariflar:</b>\n"
        f"• 5 000 so‘m = 3 000 🪙\n"
        f"• 15 000 so‘m = 10 000 🪙\n"
        f"• 40 000 so‘m = 30 000 🪙\n"
        f"• 100 000 so‘m = 85 000 🪙\n\n"
        f"📸 To‘lov qilgach, <b>chek skrinshotini shu yerga rasm qilib yuboring!</b>",
        parse_mode="HTML"
    )
    await call.answer()

@dp.message(F.photo)
async def handle_receipt_photo(msg: types.Message):
    uid = msg.from_user.id
    name = msg.from_user.first_name
    photo_id = msg.photo[-1].file_id
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ +3 000 🪙", callback_data=f"pay_{uid}_3000"),
         InlineKeyboardButton(text="✅ +10 000 🪙", callback_data=f"pay_{uid}_10000")],
        [InlineKeyboardButton(text="✅ +30 000 🪙", callback_data=f"pay_{uid}_30000"),
         InlineKeyboardButton(text="✅ +85 000 🪙", callback_data=f"pay_{uid}_85000")],
        [InlineKeyboardButton(text="❌ Rad etish", callback_data=f"pay_{uid}_0")]
    ])
    await bot.send_photo(
        ADMIN_ID, photo_id,
        caption=f"🧾 <b>Yangi to‘lov cheki!</b>\n👤 O‘yinchi: {name} (<code>{uid}</code>)\n👇 Qancha Coin o‘tkazamiz?",
        reply_markup=kb, parse_mode="HTML"
    )
    await msg.answer("✅ <b>Chekingiz adminga yuborildi!</b> 1-5 daqiqa ichida tasdiqlanadi.", parse_mode="HTML")

@dp.callback_query(F.data.startswith("pay_"))
async def approve_payment(call: types.CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    _, uid_s, amt_s = call.data.split("_")
    uid, amt = int(uid_s), int(amt_s)
    if amt == 0:
        await call.message.edit_caption(caption=call.message.caption + "\n\n❌ <b>RAD ETILDI</b>", parse_mode="HTML")
        try: await bot.send_message(uid, "❌ To‘lov chekingiz admin tomonidan rad etildi.")
        except: pass
        return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (amt, uid))
        await log_tx(db, uid, "💳 Karta orqali to‘ldirish", f"+{amt:,} 🪙")
        await db.commit()
    await call.message.edit_caption(caption=call.message.caption + f"\n\n✅ <b>TASDIQLANDI (+{amt:,} 🪙)</b>", parse_mode="HTML")
    try: await bot.send_message(uid, f"🎉 To‘lovingiz tasdiqlandi! Balansingizga <b>+{amt:,} Coin</b> qo‘shildi!", parse_mode="HTML")
    except: pass

@dp.message(Command("admin"))
async def cmd_admin(msg: types.Message):
    if msg.from_user.id != ADMIN_ID: return
    await msg.answer("🛠 <b>LEGEND ARENA — ADMIN PANEL</b>", reply_markup=admin_kb(), parse_mode="HTML")

@dp.callback_query(F.data == "adm_card")
async def adm_card_start(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    await state.set_state(AdminStates.set_card)
    await call.message.answer("💳 Yangi karta raqami va egasi ismini yuboring (Masalan: `8600 1234 5678 9010 — Afzalbek`):")
    await call.answer()

@dp.message(AdminStates.set_card)
async def adm_card_save(msg: types.Message, state: FSMContext):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE settings SET v = ? WHERE k = 'card'", (msg.text.strip(),))
        await db.commit()
    await state.clear()
    await msg.answer("✅ Karta raqami yangilandi!", reply_markup=admin_kb())

@dp.callback_query(F.data == "adm_promo")
async def adm_promo_start(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    await state.set_state(AdminStates.add_promo)
    await call.message.answer("🎟 Format: `KOD MIQDOR SONI`\nMasalan: `UZBEK2026 1000 50` (50 kishiga 1000 coindan)")
    await call.answer()

@dp.message(AdminStates.add_promo)
async def adm_promo_save(msg: types.Message, state: FSMContext):
    try:
        code, rew, cnt = msg.text.strip().split()
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT OR REPLACE INTO promos VALUES (?, ?, ?)", (code.upper(), int(rew), int(cnt)))
            await db.commit()
        await state.clear()
        await msg.answer(f"✅ Promokod <b>{code.upper()}</b> (+{rew} 🪙, {cnt} ta) qo‘shildi!", parse_mode="HTML", reply_markup=admin_kb())
    except:
        await msg.answer("❌ Xato format! Qaytadan `KOD MIQDOR SONI` ko‘rinishida yozing.")

@dp.callback_query(F.data == "adm_ch")
async def adm_ch_start(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    await state.set_state(AdminStates.add_channel)
    await call.message.answer("📢 Botni kanalga admin qiling va formatda yuboring:\n`@kanal_username | Kanal Nomi | Mukofot_Coin`\nMasalan: `@filmora_kinolar | Filmora Kinolar | 300`")
    await call.answer()

@dp.message(AdminStates.add_channel)
async def adm_ch_save(msg: types.Message, state: FSMContext):
    try:
        cid, title, rew = [x.strip() for x in msg.text.split("|")]
        url = f"https://t.me/{cid.lstrip('@')}"
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT OR REPLACE INTO channels VALUES (?, ?, ?, ?)", (cid, title, url, int(rew)))
            await db.commit()
        await state.clear()
        await msg.answer(f"✅ Kanal <b>{title}</b> (+{rew} 🪙) qo‘shildi!", parse_mode="HTML", reply_markup=admin_kb())
    except:
        await msg.answer("❌ Format xato! `@username | Nomi | 300` ko‘rinishida yuboring.")

@dp.callback_query(F.data == "adm_give")
async def adm_give_start(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    await state.set_state(AdminStates.give_coin)
    await call.message.answer("🪙 Format: `USER_ID MIQDOR`\nMasalan: `123456789 5000` (ayirish uchun `-5000`)")
    await call.answer()

@dp.message(AdminStates.give_coin)
async def adm_give_save(msg: types.Message, state: FSMContext):
    try:
        uid, amt = map(int, msg.text.strip().split())
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE users SET coins = MAX(0, coins + ?) WHERE user_id = ?", (amt, uid))
            await log_tx(db, uid, "👑 Admin o‘tkazmasi", f"{amt:+} 🪙")
            await db.commit()
        await state.clear()
        await msg.answer(f"✅ Foydalanuvchi <code>{uid}</code> balansiga {amt:+} 🪙 yozildi!", parse_mode="HTML", reply_markup=admin_kb())
    except:
        await msg.answer("❌ Format xato!")

@dp.callback_query(F.data == "adm_stat")
async def adm_stat(call: types.CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    async with aiosqlite.connect(DB_PATH) as db:
        u_cnt = (await (await db.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
        c_sum = (await (await db.execute("SELECT SUM(coins) FROM users")).fetchone())[0] or 0
    await call.message.answer(f"📊 <b>Statistika:</b>\n👥 Jami o‘yinchilar: <b>{u_cnt}</b>\n🪙 Aylanmadagi Coinlar: <b>{c_sum:,}</b>", parse_mode="HTML")
    await call.answer()
async def distribute_weekly_prizes():
    prizes = [15000, 10000, 5000, 2500, 1000]
    medals = ["🥇 1-o‘rin", "🥈 2-o‘rin", "🥉 3-o‘rin", "🏅 4-o‘rin", "🏅 5-o‘rin"]
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id, name, weekly_pts FROM users WHERE weekly_pts > 0 ORDER BY weekly_pts DESC LIMIT 5")
        top5 = await cur.fetchall()
        for idx, (uid, name, pts) in enumerate(top5):
            rew = prizes[idx]
            await db.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (rew, uid))
            await log_tx(db, uid, f"🏆 Haftalik Top-5 ({medals[idx]})", f"+{rew:,} 🪙")
            try:
                await bot.send_message(uid, f"🎉 <b>TABRIKLAYMIZ, {name}!</b>\nSiz haftalik reytingda <b>{medals[idx]}</b>ni egalladingiz va <b>+{rew:,} Coin</b> yutib oldingiz!", parse_mode="HTML")
            except: pass
        await db.execute("UPDATE users SET weekly_pts = 0")
        await db.commit()
    return len(top5)

@dp.callback_query(F.data == "adm_weekly_end")
async def adm_weekly_end(call: types.CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    cnt = await distribute_weekly_prizes()
    await call.message.answer(f"🏆 Haftalik reyting yakunlandi! Top-{cnt} g‘oliblarga sovg‘alar avtomatik berildi va haftalik ochkolar nollandi.")
    await call.answer()

@app.get("/api/init/{user_id}")
async def api_init(user_id: int, name: str = "O‘yinchi", username: str = ""):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        u = await cur.fetchone()
        if not u:
            await db.execute("INSERT INTO users (user_id, name, username) VALUES (?, ?, ?)", (user_id, name, username))
            await log_tx(db, user_id, "🎁 Boshlang‘ich bonus", "+1 200 🪙")
            await db.commit()
            u = await (await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))).fetchone()
        card = (await (await db.execute("SELECT v FROM settings WHERE k = 'card'")).fetchone())[0]
        chs = [dict(r) for r in await (await db.execute("SELECT * FROM channels")).fetchall()]
        claimed = [r[0] for r in await (await db.execute("SELECT chat_id FROM ch_claimed WHERE user_id = ?", (user_id,))).fetchall()]
        weekly = [dict(r) for r in await (await db.execute("SELECT user_id, name, weekly_pts, eq_card FROM users ORDER BY weekly_pts DESC LIMIT 20")).fetchall()]
        alltime = [dict(r) for r in await (await db.execute("SELECT user_id, name, total_pts, eq_card FROM users ORDER BY total_pts DESC LIMIT 20")).fetchall()]
        txs = [dict(r) for r in await (await db.execute("SELECT title, amount, ts FROM tx_history WHERE user_id = ? ORDER BY id DESC LIMIT 15", (user_id,))).fetchall()]
        return {"user": dict(u), "card": card, "channels": chs, "claimed": claimed, "weekly": weekly, "alltime": alltime, "txs": txs}

@app.post("/api/sync")
async def api_sync(req: Request):
    # Xavfsizlik: avval klient coins/g'alabalarni o'zi yozardi (soxtalashtirish mumkin edi).
    # Endi balans va statistikani faqat server (/ws) boshqaradi.
    return {"ok": True}

@app.post("/api/promo")
async def api_promo(req: Request):
    data = await req.json()
    uid, code = int(data["user_id"]), data["code"].strip().upper()
    async with aiosqlite.connect(DB_PATH) as db:
        p = await (await db.execute("SELECT reward, uses_left FROM promos WHERE code = ?", (code,))).fetchone()
        if not p or p[1] <= 0:
            return {"ok": False, "msg": "Promokod topilmadi yoki tugagan!"}
        used = await (await db.execute("SELECT 1 FROM promo_used WHERE user_id = ? AND code = ?", (uid, code))).fetchone()
        if used:
            return {"ok": False, "msg": "Siz bu kodni ishlatgansiz!"}
        await db.execute("INSERT INTO promo_used VALUES (?, ?)", (uid, code))
        await db.execute("UPDATE promos SET uses_left = uses_left - 1 WHERE code = ?", (code,))
        await db.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (p[0], uid))
        await log_tx(db, uid, f"🎟 Promokod ({code})", f"+{p[0]:,} 🪙")
        await db.commit()
        return {"ok": True, "reward": p[0]}

@app.post("/api/check_channel")
async def api_check_channel(req: Request):
    data = await req.json()
    uid, cid = int(data["user_id"]), data["chat_id"]
    async with aiosqlite.connect(DB_PATH) as db:
        ch = await (await db.execute("SELECT title, reward FROM channels WHERE chat_id = ?", (cid,))).fetchone()
        if not ch: return {"ok": False, "msg": "Kanal topilmadi"}
        done = await (await db.execute("SELECT 1 FROM ch_claimed WHERE user_id = ? AND chat_id = ?", (uid, cid))).fetchone()
        if done: return {"ok": False, "msg": "Mukofot olingan!"}
        try:
            m = await bot.get_chat_member(cid, uid)
            if m.status in ["left", "kicked"]:
                return {"ok": False, "msg": "Avval kanalga obuna bo‘ling!"}
        except:
            return {"ok": False, "msg": "Obuna tasdiqlanmadi (bot kanalda admin bo‘lishi kerak)"}
        await db.execute("INSERT INTO ch_claimed VALUES (?, ?)", (uid, cid))
        await db.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (ch[1], uid))
        await log_tx(db, uid, f"📢 Obuna: {ch[0]}", f"+{ch[1]} 🪙")
        await db.commit()
        return {"ok": True, "reward": ch[1]}

# ================= O'YIN SERVERI (WebSocket /ws) =================
BETS = {100, 500, 1000}
NET_GAMES = {"xo", "chess", "shash"}
PRICES = {"frsilver": 200, "frgold": 500, "frneon": 800, "frfire": 1200,
          "fxconf": 300, "fxstar": 600, "fxrock": 900, "fxfl": 600, "fxfi": 900, "fxfr": 400, "fxgl": 700}
LOCK = asyncio.Lock()
QUEUES, ROOMS = {}, {}

class Player:
    def __init__(self, ws):
        self.ws, self.uid, self.name, self.m, self.alive = ws, 0, "", None, True

class Match:
    def __init__(self, game, bet, a, b):
        self.game, self.bet, self.p, self.res, self.done, self.timer = game, bet, [a, b], {}, False, None

async def tell(p, o):
    try:
        await p.ws.send_text(json.dumps(o))
    except Exception:
        p.alive = False

def check_init(init_data: str):
    """Telegram Mini App initData imzosini tekshiradi (soxta foydalanuvchilardan himoya)."""
    try:
        d = dict(parse_qsl(init_data, keep_blank_values=True))
        h = d.pop("hash")
        s = "\n".join(f"{k}={v}" for k, v in sorted(d.items()))
        key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(hmac.new(key, s.encode(), hashlib.sha256).hexdigest(), h):
            return None
        if time.time() - int(d.get("auth_date", 0)) > 86400:
            return None
        return json.loads(d["user"])
    except Exception:
        return None

async def me_data(db, uid):
    db.row_factory = aiosqlite.Row
    u = await (await db.execute("SELECT * FROM users WHERE user_id=?", (uid,))).fetchone()
    try: st = json.loads(u["game_stats"] or "{}")
    except Exception: st = {}
    try: owned = [k for k in json.loads(u["owned_cards"] or "[]") if k in PRICES]
    except Exception: owned = []
    eq = u["eq_card"] if u["eq_card"] in ("silver", "gold", "neon", "fire") else "none"
    return {"t": "me", "coins": u["coins"], "wins": u["wins"], "losses": u["losses"], "total_pts": u["total_pts"],
            "owned": owned, "eq": eq, "fx": st.get("fx", "none"), "rt": st.get("rt", {})}

async def push_me(p):
    async with aiosqlite.connect(DB_PATH) as db:
        await tell(p, await me_data(db, p.uid))

async def add_rt(db, uid, game, d):
    r = await (await db.execute("SELECT game_stats FROM users WHERE user_id=?", (uid,))).fetchone()
    try: st = json.loads(r[0] or "{}")
    except Exception: st = {}
    rt = st.setdefault("rt", {})
    rt[game] = max(0, rt.get(game, 1000) + d)
    await db.execute("UPDATE users SET game_stats=? WHERE user_id=?", (json.dumps(st), uid))

def dequeue(p):
    for k in QUEUES:
        QUEUES[k] = [x for x in QUEUES[k] if x is not p]
    for c in [c for c, r in ROOMS.items() if r[0] is p]:
        ROOMS.pop(c, None)

async def start_match(a, b, game, bet):
    async with LOCK, aiosqlite.connect(DB_PATH) as db:
        for p in (a, b):
            r = await (await db.execute("SELECT coins FROM users WHERE user_id=?", (p.uid,))).fetchone()
            if not r or r[0] < bet:
                o = b if p is a else a
                await tell(p, {"t": "err", "msg": "F Coin yetarli emas"})
                await tell(o, {"t": "err", "msg": "Raqibning F Coin'i yetarli emas, qayta urinib ko‘ring"})
                return
        for p in (a, b):
            await db.execute("UPDATE users SET coins = coins - ? WHERE user_id=?", (bet, p.uid))
            await log_tx(db, p.uid, f"🎮 Stavka ({game})", f"-{bet:,} 🪙")
        await db.commit()
    m = Match(game, bet, a, b)
    a.m = b.m = m
    await tell(a, {"t": "start", "side": 0, "opp": b.name, "game": game, "bet": bet})
    await tell(b, {"t": "start", "side": 1, "opp": a.name, "game": game, "bet": bet})
    await push_me(a); await push_me(b)

async def settle(m, winner):
    """winner: Player (g'olib) | None (durang) | 'refund' (kelishmovchilik — stavka qaytariladi)"""
    if m.done: return
    m.done = True
    a, b = m.p
    async with LOCK, aiosqlite.connect(DB_PATH) as db:
        if winner is None or winner == "refund":
            for p in m.p:
                await db.execute("UPDATE users SET coins = coins + ? WHERE user_id=?", (m.bet, p.uid))
                await log_tx(db, p.uid, f"🤝 {'Durang' if winner is None else 'Stavka qaytarildi'} ({m.game})", f"+{m.bet:,} 🪙")
        else:
            l = b if winner is a else a
            await db.execute("UPDATE users SET coins = coins + ?, wins = wins + 1, weekly_pts = weekly_pts + 12, total_pts = total_pts + 12 WHERE user_id=?", (m.bet * 2, winner.uid))
            await db.execute("UPDATE users SET losses = losses + 1 WHERE user_id=?", (l.uid,))
            await log_tx(db, winner.uid, f"🏆 G‘alaba ({m.game})", f"+{m.bet * 2:,} 🪙")
            await add_rt(db, winner.uid, m.game, 12)
            await add_rt(db, l.uid, m.game, -8)
        await db.commit()
    for p in m.p:
        if p.m is m: p.m = None
        await push_me(p)

async def auto_settle(m):
    await asyncio.sleep(25)  # raqib natija yubormasa, birinchi xabarga ishonamiz
    if m.done or not m.res: return
    uid, r = next(iter(m.res.items()))
    p = next(x for x in m.p if x.uid == uid)
    o = m.p[1] if p is m.p[0] else m.p[0]
    await settle(m, p if r == "win" else (None if r == "draw" else o))

async def report(p, r):
    m = p.m
    if not m or m.done or r not in ("win", "lose", "draw"): return
    m.res[p.uid] = r
    o = m.p[1] if p is m.p[0] else m.p[0]
    if o.uid in m.res:
        rb = m.res[o.uid]
        if r == "win" and rb == "lose": w = p
        elif r == "lose" and rb == "win": w = o
        elif r == rb == "draw": w = None
        else: w = "refund"
        await settle(m, w)
    elif not m.timer:
        m.timer = asyncio.create_task(auto_settle(m))

async def drop(p, closed):
    dequeue(p)
    m = p.m
    if m and not m.done and p.uid not in m.res:   # natija yubormasdan chiqdi = mag'lubiyat
        o = m.p[1] if p is m.p[0] else m.p[0]
        await settle(m, o)
        await tell(o, {"t": "left"})
    p.m = None
    if closed: p.alive = False

async def equip(p, kind, item):
    async with aiosqlite.connect(DB_PATH) as db:
        r = await (await db.execute("SELECT owned_cards, game_stats FROM users WHERE user_id=?", (p.uid,))).fetchone()
        owned = json.loads(r[0] or "[]")
        if item != "none" and kind + item not in owned: return
        if kind == "fr":
            await db.execute("UPDATE users SET eq_card=? WHERE user_id=?", ("std" if item == "none" else item, p.uid))
        elif kind == "fx":
            st = json.loads(r[1] or "{}"); st["fx"] = item
            await db.execute("UPDATE users SET game_stats=? WHERE user_id=?", (json.dumps(st), p.uid))
        else:
            return
        await db.commit()
    await push_me(p)

async def handle(p, m):
    t = m.get("t")
    if t == "ping": return
    if t == "auth":
        u = check_init(m.get("initData", ""))
        if not u:
            return await tell(p, {"t": "err", "msg": "Avtorizatsiya xatosi. Mini app’ni bot orqali oching", "fatal": 1})
        p.uid, p.name = int(u["id"]), (u.get("first_name") or "O‘yinchi")[:20]
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("INSERT OR IGNORE INTO users (user_id, name, username) VALUES (?, ?, ?)", (p.uid, p.name, u.get("username", "")))
            if cur.rowcount:
                await log_tx(db, p.uid, "🎁 Boshlang‘ich bonus", "+1 200 🪙")
            await db.commit()
        return await push_me(p)
    if not p.uid: return
    game, bet = m.get("game"), m.get("bet")
    if t == "sync": return await push_me(p)
    if t in ("find", "create"):
        if game not in NET_GAMES or bet not in BETS: return
        dequeue(p)
        if p.m and not p.m.done and p.uid not in p.m.res:
            return await tell(p, {"t": "err", "msg": "Avval joriy o‘yinni tugating"})
        p.m = None
        if t == "find":
            q = QUEUES.setdefault((game, bet), [])
            while q:
                o = q.pop(0)
                if o.alive and o.uid != p.uid and o.m is None:
                    return await start_match(o, p, game, bet)
            q.append(p)
        else:
            code = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
            ROOMS[code] = (p, game, bet, time.time())
            await tell(p, {"t": "code", "code": code})
    elif t == "join":
        code = str(m.get("code", "")).upper()
        r = ROOMS.pop(code, None)
        if not r or not r[0].alive or time.time() - r[3] > 900:
            return await tell(p, {"t": "err", "msg": "Xona topilmadi yoki yopilgan"})
        if r[0].uid == p.uid:
            ROOMS[code] = r
            return await tell(p, {"t": "err", "msg": "O‘zingiz bilan o‘ynab bo‘lmaydi"})
        if r[0].m or p.m:
            return await tell(p, {"t": "err", "msg": "O‘yinchi band"})
        await start_match(r[0], p, r[1], r[2])
    elif t == "cancel":
        dequeue(p)
    elif t == "move":
        mt = p.m
        if mt and not mt.done:
            o = mt.p[1] if p is mt.p[0] else mt.p[0]
            await tell(o, {"t": "move", "m": m.get("m")})
    elif t == "result":
        await report(p, m.get("r"))
    elif t == "leave":
        await drop(p, False)
    elif t == "buy":
        key = m.get("key"); price = PRICES.get(key)
        if price is None: return
        async with LOCK, aiosqlite.connect(DB_PATH) as db:
            r = await (await db.execute("SELECT coins, owned_cards FROM users WHERE user_id=?", (p.uid,))).fetchone()
            owned = json.loads(r[1] or "[]")
            if key not in owned:
                if r[0] < price:
                    return await tell(p, {"t": "err", "msg": "F Coin yetarli emas"})
                owned.append(key)
                await db.execute("UPDATE users SET coins = coins - ?, owned_cards = ? WHERE user_id=?", (price, json.dumps(owned), p.uid))
                await log_tx(db, p.uid, f"🛍 Do‘kon ({key})", f"-{price:,} 🪙")
                await db.commit()
        await equip(p, key[:2], key[2:])
        await tell(p, {"t": "ok", "msg": "Sotib olindi"})
    elif t == "equip":
        await equip(p, str(m.get("kind")), str(m.get("id")))

@app.websocket("/ws")
async def ws_game(ws: WebSocket):
    await ws.accept()
    p = Player(ws)
    try:
        while True:
            await handle(p, json.loads(await ws.receive_text()))
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print("ws xato:", repr(e))
    finally:
        await drop(p, True)

@app.on_event("startup")
async def on_startup():
    await init_db()
    asyncio.create_task(dp.start_polling(bot))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
  
