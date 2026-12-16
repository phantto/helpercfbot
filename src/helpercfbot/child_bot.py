import threading

import telebot
from sqlalchemy import BigInteger, Boolean, Integer, String, create_engine, or_, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from telebot.apihelper import ApiTelegramException

#from helpercfbot.func_child_bot import

engine = create_engine(
    "sqlite:///bot_factory.db",
    connect_args={"check_same_thread": False},
    echo=False,
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

class ManagedBot(Base):
    __tablename__ = "managed_bots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(BigInteger, index=True)       # Telegram ID владельца бота
    bot_username: Mapped[str] = mapped_column(String, unique=True)      # @username дочернего бота
    token: Mapped[str] = mapped_column(String, unique=True)             # Токен от @BotFather
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)      # Флаг: запускать ли бота при старте

Base.metadata.create_all(engine)

running_bots: dict[str, tuple[telebot.TeleBot, threading.Thread]] = {}
registry_lock = threading.Lock()

def build_child_bot(token: str, username: str):
    child = telebot.TeleBot(token)

    @child.message_handler(commands=["start"])
    def child_start(message):
        child.send_message(message.chat.id, text=welcome_message +"<blockquote>Бот создан с помощью <b>@helpercfbot</b></blockquote>", parse_mode="HTML")

    return child

def start_child_bot(token: str, username: str) -> None:
    with registry_lock:
        if token in running_bots:
            _, existing_thread = running_bots[token]
            if existing_thread.is_alive():
                return

        child_bot = build_child_bot(token, username)

        def poll():
            try:
                print(f"Запуск @{username}...\n")
                child_bot.infinity_polling(logger_level=None)
            except Exception as e:
                print(f"Ошибка в @{username}: {e}")
            finally:
                print(f"Бот @{username} остановлен.")

        # 3. Создаём и запускаем фоновый поток
        thread = threading.Thread(target=poll, name=f"bot-{username}", daemon=True)
        running_bots[token] = (child_bot, thread)
        thread.start()

def start_all_child_bots():
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        active_bots = (
            session.execute(
                select(ManagedBot).where(ManagedBot.is_active == True)
            )
            .scalars()
            .all()
        )

    for b in active_bots:
        start_child_bot(b.token, b.bot_username)

def stop_all_child_bots():
    with registry_lock:
        entries = list(running_bots.values())
        running_bots.clear()

    for child_bot, _ in entries:
        child_bot.stop_polling()

def add_child_bot(new_token: str, owner_id: int) -> tuple[bool, str]:
    temp_bot = telebot.TeleBot(new_token)
    try:
        bot_info = temp_bot.get_me()
    except ApiTelegramException:
        return False, "Неправильный токен"

    with SessionLocal() as session:
        existing = session.execute(
            select(ManagedBot).where(
                or_(
                    ManagedBot.token == new_token,
                    ManagedBot.bot_username == bot_info.username,
                )
            )
        ).scalar_one_or_none()

        if existing:
            # Если бот уже был в базе (например, после перевыпуска токена), обновляем его данные
            existing.token = new_token
            existing.bot_username = bot_info.username
            existing.is_active = True
            existing.owner_id = owner_id
        else:
            record = ManagedBot(
                owner_id=owner_id,
                bot_username=bot_info.username,
                token=new_token,
                is_active=True,
            )
            session.add(record)

        session.commit()

    start_child_bot(new_token, bot_info.username)
    return True, "Бот добавлен"