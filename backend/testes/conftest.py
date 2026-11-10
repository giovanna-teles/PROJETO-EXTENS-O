"""Fixtures compartilhadas dos testes.

Cada teste usa um banco SQLite temporário e isolado — nunca o banco real em dados/.
"""

from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.main import criar_app
from app.modelos import Base  # registra todas as tabelas no metadata
from app.nucleo import banco
from app.nucleo.config import Ambiente, Configuracoes, obter_configuracoes


def _limpar_caches() -> None:
    obter_configuracoes.cache_clear()
    banco.obter_motor.cache_clear()
    banco.obter_fabrica_sessoes.cache_clear()


@pytest.fixture
def config_teste(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Configuracoes]:
    """Configuração apontando para um banco temporário e sem front-end compilado."""
    url = f"sqlite+aiosqlite:///{(tmp_path / 'teste.db').as_posix()}"
    monkeypatch.setenv("AMBIENTE", Ambiente.TESTE.value)
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("CAMINHO_FRONTEND_DIST", str(tmp_path / "dist_inexistente"))
    _limpar_caches()
    yield obter_configuracoes()
    _limpar_caches()


@pytest.fixture
async def app(config_teste: Configuracoes) -> AsyncIterator[FastAPI]:
    aplicacao = criar_app(config_teste)
    async with banco.obter_motor().begin() as conexao:
        await conexao.run_sync(Base.metadata.create_all)
    yield aplicacao
    await banco.obter_motor().dispose()


@pytest.fixture
async def cliente(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """Cliente HTTP que chama a API em memória (sem abrir porta de rede)."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://teste") as c:
        yield c
