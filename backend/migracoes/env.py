"""Ambiente do Alembic: executa as migrações usando o mesmo motor assíncrono da aplicação."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection

from app.modelos import Base  # importa todos os modelos para o autogenerate
from app.nucleo.banco import obter_motor

configuracao_alembic = context.config
if configuracao_alembic.config_file_name is not None:
    fileConfig(configuracao_alembic.config_file_name)

metadados_alvo = Base.metadata


def _executar(conexao: Connection) -> None:
    context.configure(
        connection=conexao,
        target_metadata=metadados_alvo,
        render_as_batch=True,  # necessário no SQLite para ALTER TABLE
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def _executar_online() -> None:
    motor = obter_motor()
    async with motor.connect() as conexao:
        await conexao.run_sync(_executar)
    await motor.dispose()


if context.is_offline_mode():
    raise SystemExit("Modo offline não suportado: rode as migrações conectado ao banco.")

asyncio.run(_executar_online())
