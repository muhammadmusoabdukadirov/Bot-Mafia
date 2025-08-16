import asyncio
import random
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

BOT_TOKEN = "8213067441:AAH8LCIN4vxXBQha0zOBgneRave9I2sc0zI"  # Tokenni o'zing almashtir

class GameState:
    def __init__(self):
        self.players = []
        self.spy_index = None
        self.current_turn = 0
        self.awaiting_player_count = True
        self.awaiting_names = False
        self.player_count = 0
        self.countdown_task = None
        self.game_active = False
        self.countdown_message_id = None

    def reset(self):
        self.__init__()

    def set_spy(self):
        self.spy_index = random.randint(0, self.player_count - 1)

    def is_spy(self, idx):
        return idx == self.spy_index

    def next_turn(self):
        self.current_turn += 1
        return self.current_turn < self.player_count

game = GameState()

MIN_PLAYERS = 3
COUNTDOWN_SECONDS = 3 * 60
REVEAL_SECONDS = 5
NAME_SUFFIX = "ms"

WELCOME_MSG = (
    f"🎭 *Mafia Spy Game*\n\n"
    f"O'yin qoidalari:\n"
    f"- Kamida {MIN_PLAYERS} ta ishtirokchi kerak\n"
    f"- Har bir ism '{NAME_SUFFIX}' bilan tugashi kerak\n"
    f"- Tasodifiy JOKKER tanlanadi\n"
    f"- 7 daqiqa ichida JOKKERni toping!\n\n"
    f"Iltimos, ishtirokchilar sonini kiriting:"
)

PLAYER_NAME_PROMPT = (
    f"Ism kiriting (har bir ism '{NAME_SUFFIX}' bilan tugashi kerak):\n"
    f"Masalan: Alisms, Boboms"
)

INVALID_NAME_MSG = (
    f"❌ Noto'g'ri ism! Iltimos, ism '{NAME_SUFFIX}' bilan tugashi kerak."
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if game.countdown_task and not game.countdown_task.done():
        game.countdown_task.cancel()
    game.reset()

    chat_id = update.effective_chat.id

    await context.bot.send_message(
        chat_id=chat_id,
        text=WELCOME_MSG,
        reply_markup=ReplyKeyboardRemove(),
        parse_mode="Markdown"
    )


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if game.awaiting_player_count:
        if not text.isdigit():
            await update.message.reply_text("🔢 Iltimos faqat raqam kiriting.")
            return
        count = int(text)
        if count < MIN_PLAYERS:
            await update.message.reply_text(f"❌ Kamida {MIN_PLAYERS} ta ishtirokchi kerak. Qaytadan kiriting.")
            return
        game.player_count = count
        game.awaiting_player_count = False
        game.awaiting_names = True
        await update.message.reply_text(f"✅ {count} ta ishtirokchi qabul qilindi.\n\n{PLAYER_NAME_PROMPT}\n\n1-ishtirokchi ismi:")
        return

    if game.awaiting_names:
        if not text.lower().endswith(NAME_SUFFIX):
            await update.message.reply_text(INVALID_NAME_MSG)
            return
        if text in game.players:
            await update.message.reply_text(f"⚠️ '{text}' allaqachon kiritilgan. Boshqa ism kiriting.")
            return
        game.players.append(text)
        current = len(game.players)
        if current < game.player_count:
            await update.message.reply_text(f"✅ {current}/{game.player_count} ta ism qabul qilindi. Keyingi ism:")
        else:
            game.awaiting_names = False
            game.set_spy()
            game.game_active = True
            await update.message.reply_text(
                f"🎉 Barcha ishtirokchilar ro‘yxatdan o‘tdi!\n"
                f"🔎 {game.player_count} o'yinchi orasidan 1 tasi JOKKER!\n\n"
                f"Har bir o'yinchi identifikatsiyasini olishga tayyor bo'ling."
            )
            await reveal_next_identity(update, context)
        return

    await update.message.reply_text("Hozir hech nima qabul qilinmayapti.")

async def reveal_next_identity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    player = game.players[game.current_turn]
    keyboard = [[InlineKeyboardButton("🔄 Identifikatsiyani ko‘rsatish", callback_data="reveal")]]
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=f"🔒 {player}, identifikatsiyangizni ko‘rish uchun pastdagi tugmani bosing.\n\nBoshqalar ko‘rmasin!",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )

async def handle_reveal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    player = game.players[game.current_turn]
    if game.is_spy(game.current_turn):
        text = f"🎭 Siz *JOKKER* bo‘ldingiz, {player}!\nHech kimga aytmang!"
    else:
        text = f"👤 Siz oddiy o‘yinchisiz, {player}."
    await query.edit_message_text(text, parse_mode="Markdown")
    await asyncio.sleep(REVEAL_SECONDS)
    try:
        await query.message.delete()
    except:
        pass
    if game.next_turn():
        await reveal_next_identity(update, context)
    else:
        await start_countdown(update, context)

async def start_countdown(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    text = (
        "⏳ *7 daqiqa hisob boshlanmoqda!*\n\n"
        "🔎 JOKKER kimligini topishga harakat qiling.\n"
        "Savollar bering, sinovlardan o‘ting!\n\n"
        f"🕵️ JOKKER: {game.players[game.spy_index]}"
    )
    keyboard = [[InlineKeyboardButton("🔄 Qayta boshlash", callback_data="restart")]]
    msg = await context.bot.send_message(chat_id, text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    game.countdown_message_id = msg.message_id
    game.countdown_task = asyncio.create_task(run_countdown(update, context, COUNTDOWN_SECONDS))

import time

async def run_countdown(update: Update, context: ContextTypes.DEFAULT_TYPE, duration: int):
    chat_id = update.effective_chat.id
    end_time = time.time() + duration

    try:
        while True:
            remaining = int(end_time - time.time())
            if remaining < 0:
                break

            minutes, seconds = divmod(remaining, 60)
            display = f"{minutes:02d}:{seconds:02d}"

            try:
                await context.bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=game.countdown_message_id,
                    text=(
                        f"⏳ *Vaqt qoldi: {display}*\n\n"
                        "🔎 JOKKER kimligini topishga harakat qiling.\n"
                        "Savollar bering, bir-biringizni sinab ko‘ring!\n\n"
                        "Agar topa Olamasanggiz JOKKERu har biringgizni boshinggizga chirtib o‘yinni tugatadi 😂"
                    ),
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔄 Qayta boshlash", callback_data="restart")]]),
                    parse_mode="Markdown",
                )
            except Exception as e:
                print(f"Countdown update error: {e}")

            await asyncio.sleep(1)
    except asyncio.CancelledError:
        pass

    # Sanoq tugadi, JOKKER kimligini e’lon qilamiz
    try:
        await context.bot.edit_message_text(
            chat_id=chat_id,
            message_id=game.countdown_message_id,
            text=(
                f"⏰ *Vaqt tugadi!*\n\n"
                f"🕵️ JOKKER: {game.players[game.spy_index]} edi!\n\n"
                "Yangi o‘yin uchun /start buyrug‘ini bering yoki pastdagi tugmani bosing:"
            ),
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔄 Yangi o‘yin", callback_data="restart")]]),
            parse_mode="Markdown",
        )
    except Exception as e:
        print(f"Error showing spy after countdown: {e}")


async def handle_restart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if game.countdown_task and not game.countdown_task.done():
        game.countdown_task.cancel()
    await start(update, context)

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    app.add_handler(CallbackQueryHandler(handle_reveal, pattern="^reveal$"))
    app.add_handler(CallbackQueryHandler(handle_restart, pattern="^restart$"))
    print("Bot ishga tushdi...")
    app.run_polling()

if __name__ == "__main__":
    main()
