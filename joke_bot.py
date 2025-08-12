import asyncio
import random
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = "8213067441:AAH8LCIN4vxXBQha0zOBgneRave9I2sc0zI"

# O'yin uchun global holat (bu oddiy yechim, kichik o'yin uchun yetarli)
game_state = {
    "players": [],
    "josus_index": None,
    "current_turn": 0,
    "awaiting_name": True,
}

WELCOME_TEXT = (
    "Assalomu alaykum! Josus o'yini boshlanadi.\n\n"
    "4 ta ismingizni ketma-ket kiriting.\n"
    "Ismlar ohiri 'ms' bilan tugashi kerak. Masalan: 'Davrms'\n"
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    game_state["players"].clear()
    game_state["josus_index"] = None
    game_state["current_turn"] = 0
    game_state["awaiting_name"] = True

    await update.message.reply_text(WELCOME_TEXT)
    await update.message.reply_text("Birinchi ismingizni kiriting:")

async def name_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not game_state["awaiting_name"]:
        return  # Agar ism yig‘ish tugagan bo‘lsa

    name = update.message.text.strip()
    if not name.lower().endswith("ms"):
        await update.message.reply_text("Ism 'ms' bilan tugashi kerak, iltimos qaytadan yozing.")
        return

    if name in game_state["players"]:
        await update.message.reply_text("Bu ism allaqachon kiritilgan, boshqa ism yozing.")
        return

    game_state["players"].append(name)
    if len(game_state["players"]) < 4:
        await update.message.reply_text(f"{len(game_state['players'])}/4 ta ismlar qabul qilindi. Keyingi ismingizni kiriting:")
    else:
        game_state["awaiting_name"] = False
        # Josusni tanlaymiz
        game_state["josus_index"] = random.randint(0, 3)
        await update.message.reply_text("Ismlar qabul qilindi. O'yin boshlanmoqda...")

        # Birinchi ishtirokchiga xabar yuboramiz
        await show_player_info(update, context)

async def show_player_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    player = game_state["players"][game_state["current_turn"]]
    keyboard = [
        [InlineKeyboardButton("Hop", callback_data="reveal_identity")]
    ]
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=f"Ismingiz: {player}\n\nSizdan boshqasi ko‘rmasin.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def reveal_identity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    player = game_state["players"][game_state["current_turn"]]
    josus_index = game_state["josus_index"]

    if game_state["current_turn"] == josus_index:
        text = f"Siz josussiz, {player}!"
    else:
        text = f"Siz oddiy odamsiz, {player}."

    # Maxfiy javobni yuboramiz
    await query.message.reply_text(text)

    # 5 soniyadan keyin xabarlarni o‘chirish uchun kutamiz
    await asyncio.sleep(5)
    try:
        await query.message.delete()
    except:
        pass

    try:
        await query.message.reply_to_message.delete()
    except:
        pass

    # Navbatni oshiramiz
    game_state["current_turn"] += 1

    if game_state["current_turn"] < 4:
        await show_player_info(update, context)
    else:
        await context.bot.send_message(update.effective_chat.id, "Barcha ishtirokchilar ko‘rsatildi. O‘yin yakunlandi.")

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, name_handler))
    app.add_handler(CallbackQueryHandler(reveal_identity, pattern="^reveal_identity$"))

    print("Bot ishga tushdi...")
    app.run_polling()

if __name__ == "__main__":
    main()
