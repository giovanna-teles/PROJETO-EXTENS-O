"""Migrações do banco: aplicam do zero e ficam idênticas aos modelos (doc 06 — "sempre fazer" #7).

Protege contra migrações quebradas ou esquecidas: se alguém alterar um modelo sem gerar a
migração, o `alembic check` falha aqui.
"""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from app.nucleo.config import Configuracoes

PASTA_BACKEND = Path(__file__).resolve().parents[2]


@pytest.fixture
def config_alembic(config_teste: Configuracoes) -> Config:
    return Config(str(PASTA_BACKEND / "alembic.ini"))


def test_upgrade_completo_e_modelos_sincronizados(config_alembic: Config) -> None:
    command.upgrade(config_alembic, "head")
    command.check(config_alembic)  # lança erro se os modelos divergirem das migrações


def test_downgrade_e_upgrade_novamente(config_alembic: Config) -> None:
    command.upgrade(config_alembic, "head")
    command.downgrade(config_alembic, "base")
    command.upgrade(config_alembic, "head")
