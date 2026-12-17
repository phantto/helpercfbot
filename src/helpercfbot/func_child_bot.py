from telebot.types import BotCommand


def child_bot_func(bot, bot_state: dict):
    bot.set_my_commands([BotCommand("start", "Главное меню"),])

    @bot.message_handler(commands=["start"])
    def child_start(message):
        bot.send_message(
            message.chat.id,
            text=bot_state["welcome"] + "<blockquote>Бот создан с помощью <b>@helpercfbot</b></blockquote>",
            parse_mode="HTML",
        )
