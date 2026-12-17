import asyncio
import os
import re

from dotenv import load_dotenv
from telebot import apihelper, types
from telebot.apihelper import ApiTelegramException
from telebot.async_telebot import AsyncTeleBot
from telebot.types import BotCommand

apihelper.ENABLE_MIDDLEWARE = True
apihelper.SESSION_TIME_TO_LIVE = 5 * 60
apihelper._get_req_session().headers.update({"Connection": "close"})

from helpercfbot.child_bot import (
    add_child_bot,
    ban_status,
    banlist,
    banned_users,
    get_user_bots,
    start_all_child_bots,
    stop_all_child_bots,
)

load_dotenv()

TOKEN = os.getenv("TOKEN")

if not TOKEN:
    raise ValueError("Set the TOKEN environment variable")

ADMIN_ID = int(os.getenv("ADMIN_ID"))
bot = AsyncTeleBot(TOKEN)
user_support_state :dict = {}
user_addbot_state: dict = {}
user_nav: dict[int, list[str]] = {}
received_tokens: list[str] = []
support_tickets: dict[int, tuple[int, int]] = {}
bg_tasks: set[asyncio.Task] = set()

@bot.message_handler(
    func=lambda m: m.from_user.id != ADMIN_ID and m.from_user.id in banned_users,
    content_types=["text", "photo", "video", "animation", "document", "voice", "audio", "video_note", "sticker"],
)
async def ban_msg(m):
    await bot.send_message(m.chat.id, "Вы заблокированы в этом боте.")

@bot.callback_query_handler(func=lambda c: c.from_user.id != ADMIN_ID and c.from_user.id in banned_users)
async def ban_buttons(c):
    await bot.answer_callback_query(c.id, "Вы заблокированы в этом боте.", show_alert=True)

@bot.message_handler(commands=["ban", "unban", "banlist"], func=lambda m: m.from_user.id == ADMIN_ID)
async def ban_system(m):
    if m.text.startswith("/banlist"):
        rows = banlist()
        text = "\n".join(f"- `{u}`" + (f" — {r}" if r else "") for u, r in rows)
        return await bot.reply_to(m, f"**Список забаненных пользователей ({len(rows)}):\n**\n{text}" if rows else "Список банов пуст.", parse_mode="Markdown")

    is_ban = m.text.startswith("/ban")
    match = re.search(r"\b(\d{5,15})\b", f"{m.text} {getattr(m.reply_to_message, 'text', '')}")
    if not match or (uid := int(match.group(1))) == ADMIN_ID:
        return await bot.reply_to(m, "Укажите ID или ответьте на сообщение с ID.")

    parts = m.text.split(maxsplit=2)
    reason = parts[2] if is_ban and len(parts) == 3 and not m.reply_to_message else None
    if ban_status(uid, is_ban, reason):
        user_support_state[uid] = False
        user_addbot_state[uid] = False
        await bot.reply_to(m, f"{'Забанен' if is_ban else 'Разбанен'}: `{uid}`", parse_mode="Markdown")
    else:
        await bot.reply_to(m, "Статус не изменён.")

def get_back_keyboard() -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(text="Назад", callback_data="btn_back_pressed"))
    return markup

async def pages(chat_id: int, user_id: int, page: str, message_id: int | None = None):
    user_support_state[user_id] = False
    user_addbot_state[user_id] = False

    if page == "start":
        markup = types.InlineKeyboardMarkup()
        btn_addbot = types.InlineKeyboardButton(
            text="Добавить бота", callback_data="btn_addbot_pressed"
        )
        btn_support = types.InlineKeyboardButton(
            text="Поддержка", callback_data="btn_support_pressed"
        )
        btn_mybots = types.InlineKeyboardButton(
            text="Мои боты", callback_data="btn_mybots_pressed"
        )

        markup.add(btn_addbot, btn_mybots, btn_support)
        text = "<i><b>ConfHelper</b> - конструктор тейк ботов для ваших кф</i>"
        parse_mode = "HTML"

    elif page == "addbot":
        user_addbot_state[user_id] = True
        markup = get_back_keyboard()
        text = "Чтобы добавить бота, следуйте по плану:\n1. Перейдите в @BotFather\n2. Отправьте команду /newbot или перейдите в мини-приложение\n3. Следуйте за инструкциями\n4. Скопируйте токен в формате 12345:6789ABCDEF\n5. Отправьте его сюда\n\nПеред отправкой токена, убедитесь, что бот отключен от таких сервисов, как Livegram и т.д."
        parse_mode = None

    elif page == "support":
        user_support_state[user_id] = True
        markup = get_back_keyboard()
        text = "Если у вас возникли вопросы, отправьте сообщение сюда и ожидайте ответа!"
        parse_mode = None

    elif page == "mybots":
        bots = get_user_bots(user_id)
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add()

        if bots:
            for bot_id, username in bots:
                label = f"@{username}" if username else f"id: {bot_id}"
                markup.add(
                    types.InlineKeyboardButton(
                        text=label,
                        callback_data=f"bot:{bot_id}",
                    )
                )

        markup.add(
            types.InlineKeyboardButton(text="Назад", callback_data="btn_back_pressed")
        )
        text = "<b>Выберите бота:</b>"
        parse_mode = "HTML"

    else:
        return

    if message_id is not None:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=text,
            parse_mode=parse_mode,
            reply_markup=markup,
        )
    else:
        await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=parse_mode,
            reply_markup=markup,
        )

async def safe_answer_callback(call, text: str | None = None, show_alert: bool = False):
    try:
        await bot.answer_callback_query(call.id, text=text, show_alert=show_alert)
    except ApiTelegramException as e:
        if "query is too old" not in str(e) and "query ID is invalid" not in str(e):
            raise

async def select_page(chat_id: int, user_id: int, page: str, message_id: int | None = None):
    history = user_nav.setdefault(user_id, ["start"])
    if not history or history[-1] != page:
        history.append(page)
    await pages(chat_id, user_id, page, message_id)

@bot.message_handler(commands=['help'])
async def send_help(message):
    await bot.send_message(message.chat.id, "Список команд:\n/start - запустить бота\n/help - список команд, помощь")

@bot.message_handler(commands=['start'])
async def start(message):
    user_id = message.from_user.id
    user_nav[user_id] = ["start"]
    await pages(message.chat.id, user_id, "start")

async def send_temp_message(chat_id: int, text: str, delay: int = 5):
    sent_msg = await bot.send_message(chat_id=chat_id, text=text)
    async def _delete():
        try:
            await bot.delete_message(chat_id=chat_id, message_id=sent_msg.message_id)
        except ApiTelegramException:
            pass

    task = asyncio.create_task(_delete())
    bg_tasks.add(task)
    task.add_done_callback(bg_tasks.discard)

@bot.callback_query_handler(func=lambda call: call.data == "btn_addbot_pressed")
async def addbot(call):
    await safe_answer_callback(call)
    await select_page(
        call.message.chat.id, call.from_user.id, "addbot", call.message.message_id
    )

@bot.callback_query_handler(func=lambda call: call.data == "btn_mybots_pressed")
async def mybots(call):
    await safe_answer_callback(call)
    await select_page(
        call.message.chat.id, call.from_user.id, "mybots", call.message.message_id
    )


@bot.callback_query_handler(func=lambda call: call.data == "btn_support_pressed")
async def support(call):
    await safe_answer_callback(call)
    select_page(
        call.message.chat.id, call.from_user.id, "support", call.message.message_id
    )

@bot.callback_query_handler(func=lambda call: call.data == "btn_back_pressed")
async def back(call):
    await safe_answer_callback(call)
    user_id = call.from_user.id
    history = user_nav.get(user_id, ["start"])

    if len(history) > 1:
        history.pop()

    previous_page = history[-1]
    await pages(call.message.chat.id, user_id, previous_page, call.message.message_id)

@bot.message_handler(func=lambda message: user_addbot_state.get(message.from_user.id, False))
async def get_token(message):
    if user_addbot_state.get(message.from_user.id):
        if message.text.strip().count(':') == 1:
            user_token: str = message.text.strip()
            try:
                await bot.delete_message(chat_id=message.chat.id, message_id=message.message_id)
            except ApiTelegramException:
                pass
            success, reply_text = add_child_bot(user_token, message.from_user.id)

            if success:
                # Если токен валидный — добавляем в list и сбрасываем режим ожидания
                await send_temp_message(
                    chat_id=message.chat.id, text="Токен был отправлен!", delay=2
                )
                received_tokens.append(user_token)
                user_addbot_state[message.from_user.id] = False
            else:
                await bot.send_message(chat_id=message.chat.id, text="Токен неправильный.\nПосмотрите инструкцию выше и отправьте еще раз")
        else:
            await bot.send_message(
                chat_id=message.chat.id,
                text="Токен неправильный.\nПосмотрите инструкцию выше и отправьте еще раз",
            )

@bot.message_handler(
    func=lambda m: m.from_user.id == ADMIN_ID and m.reply_to_message is not None,
    content_types=["text", "photo", "video", "animation", "document", "voice", "audio", "video_note", "sticker"],
)
async def support_reply(message):
    if message.text and message.text.startswith("/"):
        return

    replied_id = message.reply_to_message.message_id
    ticket = support_tickets.get(replied_id)
    target_user_id, user_msg_id = ticket if ticket else (None, None)

    if not target_user_id:
        reply_text = message.reply_to_message.text or ""
        if "id: " in reply_text:
            raw_id = reply_text.split("id: ", 1)[1].strip().split()[0]
            if raw_id.isdigit():
                target_user_id = int(raw_id)
    if not target_user_id:
        return await bot.reply_to(message, text="Не удалось определить получателя.")

    try:
        await bot.copy_message(
            chat_id=target_user_id,
            from_chat_id=message.chat.id,
            message_id=message.message_id,
            reply_to_message_id=user_msg_id,
            allow_sending_without_reply=True,
        )
        await send_temp_message(message.chat.id, "Сообщение отправлено!", delay=3)
    except ApiTelegramException:
        await bot.reply_to(message, "Пользователь заблокировал бота.")


@bot.message_handler(
    func=lambda message: user_support_state.get(message.from_user.id, False),
    content_types=[
        "text",
        "photo",
        "video",
        "animation",
        "document",
        "voice",
        "audio",
        "video_note",
    ],
)
async def send_question(message):
    username = f"@{message.from_user.username}" if message.from_user.username else "no user"
    from_ = f"от: {username}, id: {message.from_user.id}"
    supports_caption = message.content_type in [
        "photo",
        "video",
        "animation",
        "document",
        "audio",
    ]
    user_id = message.from_user.id
    user_msg_id = message.message_id

    set_caption = "#поддержка"
    if user_support_state.get(message.from_user.id):
        header = await bot.send_message(chat_id=ADMIN_ID, text=from_)
        support_tickets[header.message_id] = (user_id, user_msg_id)
        
        if supports_caption:
            if message.caption:
                caption_ = f"{'<blockquote>'  + message.caption + '</blockquote>'}\n\n{set_caption}"
            else:
                caption_ = f"{set_caption}"
            sent = await bot.copy_message(
                chat_id=ADMIN_ID, from_chat_id=message.chat.id, message_id=message.message_id, caption=caption_, parse_mode="HTML"
            )
        else:
            sent = await bot.send_message(chat_id=ADMIN_ID, text='<blockquote>' + message.text + '</blockquote>' + "\n\n" + set_caption, parse_mode="HTML")
        support_tickets[sent.message_id] = (user_id, user_msg_id)
        await send_temp_message(chat_id=message.chat.id, text="Сообщение было отправлено!", delay=4)

async def _run_async():
    try:
        await bot.set_my_commands([
            BotCommand("start", "Главное меню"),
            BotCommand("help", "Список команд"),
        ])
        await start_all_child_bots()
        print("ConfHelper запущен")
        await bot.infinity_polling(
            timeout=60,
            request_timeout=90,
            skip_pending=True,
        )
    except asyncio.CancelledError:
        pass
    finally:
        await stop_all_child_bots()
        await bot.close_session()

def run():
    try:
        asyncio.run(_run_async())
    except KeyboardInterrupt:
        print("ConfHelper остановлен")