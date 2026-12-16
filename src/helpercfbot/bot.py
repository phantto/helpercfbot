import os

import telebot
from dotenv import load_dotenv
from telebot.types import BotCommand

load_dotenv()

TOKEN = os.getenv("TOKEN")

if not TOKEN:
    raise ValueError("Set the TOKEN environment variable")

ADMIN_ID = os.getenv("ADMIN_ID")
bot = telebot.TeleBot(TOKEN)

bot.set_my_commands([
    BotCommand("start", "Главное меню"),
    BotCommand("help", "Список команд"),
    # При необходимости добавьте другие команды:
    # BotCommand("help", "Помощь"),
])

@bot.message_handler(commands=['help'])
def send_help(message):
    bot.send_message(message.chat.id, "Список команд:\n/start - запустить бота\n/help - список команд, помощь")

@bot.message_handler(commands=['start'])
def handle_start(message):
    bot.send_message(message.chat.id, "<i><b>ConfHelper</b> - конструктор тейк ботов для ваших кф</i>", parse_mode="HTML")

@bot.message_handler(func=lambda message: True, content_types=["text", "photo", "video", "animation", "document", "voice", "audio", "video_note"])
def take(message):
    from_ = "от: @" + message.from_user.username
    bot.send_message(chat_id=ADMIN_ID, text=from_)
    supports_caption = message.content_type in [
        "photo",
        "video",
        "animation",
        "document",
        "audio",
    ]
    set_caption = "#тейк"
    if supports_caption:
        if message.caption:
            caption_ = f"{message.caption}\n\n{set_caption}"
        else:
            caption_ = f"{set_caption}"
        bot.copy_message(
            chat_id=ADMIN_ID, from_chat_id=message.chat.id, message_id=message.message_id, caption=caption_
        )
    else:
        bot.send_message(chat_id=ADMIN_ID, text=message.text + "\n\n" + set_caption)
    bot.send_message(chat_id=message.chat.id, text="Ваш тейк был отправлен!")


bot.infinity_polling()