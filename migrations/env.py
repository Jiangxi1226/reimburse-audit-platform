# -*- coding: utf-8 -*-
"""Alembic 环境：URL 从 DATABASE_URL 读取，支持 offline（--sql）与 online 两种模式。"""
import os

from alembic import context
from sqlalchemy import engine_from_config, pool

config = context.config

_url = os.environ.get("DATABASE_URL", "").strip()
if _url:
    # SQLAlchemy 需要显式驱动；用户通常写 postgresql://user:pass@host/db
    if _url.startswith("postgresql://"):
        _url = _url.replace("postgresql://", "postgresql+psycopg://", 1)
    config.set_main_option("sqlalchemy.url", _url)

target_metadata = None


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
