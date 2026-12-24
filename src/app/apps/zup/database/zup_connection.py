# src/core/database/connection.py

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from ..config.config import config
import logging
from urllib.parse import quote_plus

logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# Асинхронный SQLAlchemy Engine и Session (основной способ работы)
# -----------------------------------------------------------------------------

ZUP_ASYNC_PG_URL = (
    f"postgresql+asyncpg://{config.USER_DB_USER}:"
    f"{quote_plus(config.USER_DB_PASSWORD)}@"
    f"{config.USER_DB_HOST}:"
    f"{config.USER_DB_PORT}/"
    f"{config.USER_DB_NAME}"
)

zup_async_engine = create_async_engine(
    ZUP_ASYNC_PG_URL,
    future=True,
    pool_size=config.DB_POOL_SIZE,
    max_overflow=config.DB_MAX_OVERFLOW,
    pool_timeout=config.DB_POOL_TIMEOUT,
    pool_recycle=config.POOL_RECYCLE,
    pool_pre_ping=True,
    connect_args={
        "timeout": 10, 
        "command_timeout": 10,
        "ssl": "prefer"  # или "require"
    },
)

ZupAsyncSessionLocal = async_sessionmaker(
    bind=zup_async_engine,
    class_=AsyncSession,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)

# Base для моделей ZUP
ZupBase = declarative_base()


# Функции подключения / отключения
async def get_zup_db():
    """Dependency для получения сессии ZUP БД."""
    async with ZupAsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

async def close_zup_connections():
    """Закрытие соединений с ZUP БД."""
    try:
        await zup_async_engine.dispose()
        logger.info("✅ Соединения с ZUP БД закрыты")
    except Exception as e:
        logger.error(f"❌ Ошибка при закрытии соединений с ZUP: {e}")