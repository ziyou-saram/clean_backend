import asyncio
from logging.config import fileConfig
import os
import sys

# 1. Добавляем текущую папку в пути Python, чтобы он видел папку "src"
sys.path.append(os.getcwd())

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

# 2. ИМПОРТИРУЕМ ТВОИ НАСТРОЙКИ И МОДЕЛИ
# Важно импортировать Config для доступа к URL базы
from src.core.config import settings
# Важно импортировать Base и САМИ МОДЕЛИ (иначе Alembic не увидит таблицы)
from src.core.database import Base
from src.infrastructure.models import UserModel 
# В будущем добавляй сюда новые модели: from src.infrastructure.models import ArticleModel

# Конфигурация Alembic
config = context.config

# 3. ПОДМЕНЯЕМ URL НА ТОТ, ЧТО В .ENV (Config)
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

# Настройка логгера
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Метаданные (отсюда Alembic узнает, какие таблицы создавать)
target_metadata = Base.metadata

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()

def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()

async def run_async_migrations() -> None:
    """Run migrations in 'online' mode (с asyncpg)."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()

def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()