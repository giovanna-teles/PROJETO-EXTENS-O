"""Conexão com o banco de dados (SQLAlchemy 2 assíncrono).

Decisão ADR-02: SQLite em modo WAL. Os PRAGMAs abaixo são aplicados a cada conexão nova
para permitir leituras concorrentes durante escritas e garantir integridade referencial.
"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy import DateTime, Dialect, MetaData, event
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import ConnectionPoolEntry
from sqlalchemy.types import TypeDecorator

from app.nucleo.config import obter_configuracoes

# Convenção de nomes de constraints: nomes estáveis facilitam migrações Alembic.
CONVENCAO_NOMES = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def agora_utc() -> datetime:
    """Data/hora atual em UTC (padrão do sistema: armazenar em UTC, exibir em São Paulo)."""
    return datetime.now(UTC)


class DataHoraUTC(TypeDecorator[datetime]):
    """Data/hora sempre em UTC.

    O SQLite não guarda fuso horário: gravamos o valor em UTC "puro" e, na leitura,
    devolvemos com fuso UTC. Assim comparações em Python nunca misturam datas com e sem fuso.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Datas devem ter fuso horário (use agora_utc()).")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Base(DeclarativeBase):
    """Classe base de todas as tabelas."""

    metadata = MetaData(naming_convention=CONVENCAO_NOMES)


class ComDatasMixin:
    """Adiciona `criado_em` e `atualizado_em` (UTC) à tabela."""

    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)
    atualizado_em: Mapped[datetime] = mapped_column(
        DataHoraUTC, default=agora_utc, onupdate=agora_utc
    )


def _aplicar_pragmas_sqlite(conexao: DBAPIConnection, _registro: ConnectionPoolEntry) -> None:
    """PRAGMAs de desempenho e integridade para SQLite (ver doc 03, seção 3)."""
    cursor = conexao.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")  # leitores não bloqueiam o escritor
    cursor.execute("PRAGMA synchronous=NORMAL")  # seguro com WAL e bem mais rápido
    cursor.execute("PRAGMA foreign_keys=ON")  # SQLite vem com FKs desligadas por padrão
    cursor.execute("PRAGMA busy_timeout=5000")  # espera até 5 s por um lock em vez de falhar
    cursor.close()


@lru_cache
def obter_motor() -> AsyncEngine:
    """Cria (uma única vez) o motor de conexão com o banco."""
    config = obter_configuracoes()
    argumentos: dict[str, Any] = {}
    if config.eh_sqlite:
        _garantir_pasta_do_banco(config.database_url)
    motor = create_async_engine(config.database_url, **argumentos)
    if config.eh_sqlite:
        event.listen(motor.sync_engine, "connect", _aplicar_pragmas_sqlite)
    return motor


def _garantir_pasta_do_banco(database_url: str) -> None:
    """Cria a pasta do arquivo SQLite, se não existir."""
    caminho = database_url.split("///", maxsplit=1)[-1]
    if caminho and caminho != ":memory:":
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def obter_fabrica_sessoes() -> async_sessionmaker[AsyncSession]:
    """Fábrica de sessões do ORM ligada ao motor."""
    return async_sessionmaker(obter_motor(), expire_on_commit=False)


async def obter_sessao() -> AsyncIterator[AsyncSession]:
    """Dependência FastAPI: abre uma sessão por requisição e garante o fechamento.

    Se a requisição terminar sem `commit`, as alterações são descartadas (rollback).
    """
    async with obter_fabrica_sessoes()() as sessao:
        yield sessao


BancoDados = Annotated[AsyncSession, Depends(obter_sessao)]
