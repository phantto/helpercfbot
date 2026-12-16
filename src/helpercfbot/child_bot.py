
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from helpercfbot.bot import *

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

running_bots: dict[str, tuple[telebot.TeleBot, threading.Thread]] = {}

registry_lock = threading.Lock()