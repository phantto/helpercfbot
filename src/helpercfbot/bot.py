import os
import threading

import telebot
from dotenv import load_dotenv
from telebot import types
from telebot.apihelper import ApiTelegramException
from telebot.types import BotCommand

from helpercfbot.child_bot import (
    add_child_bot,
    start_all_child_bots,
    stop_all_child_bots,
)

load_dotenv()

TOKEN = os.getenv("TOKEN")

if not TOKEN:
    raise ValueError("Set the TOKEN environment variable")

ADMIN_ID = int(os.getenv("ADMIN_ID"))
bot = telebot.TeleBot(TOKEN)
user_support_state :dict = {}
user_addbot_state: dict = {}
received_tokens: list[str] = []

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
def start(message):
    markup = types.InlineKeyboardMarkup()
    user_support_state[message.from_user.id] = False
    user_addbot_state[message.from_user.id] = False

    btn_addbot = types.InlineKeyboardButton(
        text="Добавить бота", callback_data="btn_addbot_pressed"
    )
    btn_support = types.InlineKeyboardButton(
        text="Обратиться в поддержку", callback_data="btn_support_pressed"
    )
    markup.add(btn_addbot, btn_support)
    bot.send_message(message.chat.id, "<i><b>ConfHelper</b> - конструктор тейк ботов для ваших кф</i>", parse_mode="HTML", reply_markup=markup)

def send_temp_message(chat_id: int, text: str, delay: int = 5):
    sent_msg = bot.send_message(chat_id=chat_id, text=text)
    def _delete():
        try:
            bot.delete_message(chat_id=chat_id, message_id=sent_msg.message_id)
        except ApiTelegramException:
            pass
    threading.Timer(delay, _delete).start()

@bot.callback_query_handler(func=lambda call: call.data == "btn_addbot_pressed")
def addbot(call):
    bot.answer_callback_query(call.id)
    user_addbot_state[call.from_user.id] = True
    user_support_state[call.from_user.id] = False
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text="Чтобы добавить бота, следуйте по плану:\n1. Перейдите в @BotFather\n2. Отправьте команду /newbot или перейдите в мини-приложение\n3. Следуйте за инструкциями\n4. Скопируйте токен в формате 12345:6789ABCDEF\n5. Отправьте его сюда\n\nПеред отправкой токена, убедитесь, что бот отключен от таких сервисов, как Livegram и т.д."
    )
@bot.message_handler(func=lambda message: not user_support_state.get(message.from_user.id))
def get_token(message):
    if user_addbot_state.get(message.from_user.id):
        if message.text.strip().count(':') == 1:
            user_token: str = message.text.strip()
            try:
                bot.delete_message(chat_id=message.chat.id, message_id=message.message_id)
            except ApiTelegramException:
                pass
            success, reply_text = add_child_bot(user_token, message.from_user.id)

            if success:
                # Если токен валидный — добавляем в list и сбрасываем режим ожидания
                send_temp_message(
                    chat_id=message.chat.id, text="Токен был отправлен!", delay=2
                )
                received_tokens.append(user_token)
                user_addbot_state[message.from_user.id] = False
            else:
                bot.send_message(chat_id=message.chat.id, text="Токен неправильный.\nПосмотрите инструкцию выше и отправьте еще раз")
        else:
            bot.send_message(
                chat_id=message.chat.id,
                text="Токен неправильный.\nПосмотрите инструкцию выше и отправьте еще раз",
            )

@bot.callback_query_handler(func=lambda call: call.data == "btn_support_pressed")
def support(call):
    user_support_state[call.from_user.id] = True
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text="Если у вас возникли вопросы, отправьте сообщение сюда и ожидайте ответа!"
    )

@bot.message_handler(func=lambda message: not user_addbot_state.get(message.from_user.id), content_types=["text", "photo", "video", "animation", "document", "voice", "audio", "video_note"])
def send_question(message):
    from_ = f"от: @{message.from_user.username or message.from_user.id}"
    supports_caption = message.content_type in [
        "photo",
        "video",
        "animation",
        "document",
        "audio",
    ]
    set_caption = ""
    if user_support_state.get(message.from_user.id):
        bot.send_message(chat_id=ADMIN_ID, text=from_)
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
        send_temp_message(chat_id=message.chat.id, text="Сообщение было отправлено!", delay=4)


def run():
    start_all_child_bots()
    print("ConfHelper запущен")
    try:
        bot.infinity_polling()
    finally:
        stop_all_child_bots()