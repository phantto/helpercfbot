import threading
from datetime import UTC, datetime

import telebot
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Integer,
    String,
    create_engine,
    or_,
    select,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from telebot.apihelper import ApiTelegramException

from helpercfbot.func_child_bot import child_bot_func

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

class BannedUser(Base):
    __tablename__ = "bannedusers"

    user_id = Column(BigInteger, primary_key=True)
    reason = Column(String, nullable=True)
    banned_at = Column(DateTime, default=lambda: datetime.now(UTC))

Base.metadata.create_all(bind=engine)

with SessionLocal() as _s:
    banned_users: set[int] = {uid for (uid,) in _s.query(BannedUser.user_id).all()}

def ban_status(uid: int, ban: bool, reason: str | None = None) -> bool:
    with SessionLocal() as s:
        rec = s.query(BannedUser).filter_by(user_id=uid).first()
        if ban and not rec:
            s.add(BannedUser(user_id=uid, reason=reason))
            banned_users.add(uid)
        elif not ban and rec:
            s.delete(rec)
            banned_users.discard(uid)
        else:
            return False
        s.commit()
        return True

def get_user_bots(owner_id: int) -> list[tuple[int, str]]:
    with SessionLocal() as session:
        rows = (
            session.query(ManagedBot.id, ManagedBot.bot_username)
            .filter_by(owner_id=owner_id)
            .all()
        )
        return [(bot_id, username) for bot_id, username in rows]

def banlist() -> list[tuple[int, str | None]]:
    with SessionLocal() as s:
        return s.query(BannedUser.user_id, BannedUser.reason).all()

running_bots: dict[str, tuple[telebot.TeleBot, threading.Thread]] = {}
registry_lock = threading.Lock()

def build_child_bot(token: str, username: str):
    child = telebot.TeleBot(token)

    stats = {
        "username": username,
        "welcome": "пр\n\n",
    }

    child_bot_func(child, stats)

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
                child_bot.infinity_polling(timeout=20, long_polling_timeout=10)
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