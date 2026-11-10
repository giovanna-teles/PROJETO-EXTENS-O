"""Script de criação do administrador (RN-ADM-01)."""

import json
from pathlib import Path

import pytest

from app.modelos import Base
from app.nucleo import banco
from app.nucleo.config import Configuracoes
from scripts import criar_admin
from testes.conftest import SENHA_PADRAO


@pytest.fixture
async def banco_vazio(config_teste: Configuracoes) -> None:
    async with banco.obter_motor().begin() as conexao:
        await conexao.run_sync(Base.metadata.create_all)
    await banco.obter_motor().dispose()


@pytest.mark.usefixtures("banco_vazio")
def test_cria_admin_e_grava_segredo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ELICIBELTS_ADMIN_SENHA", SENHA_PADRAO)
    saida = tmp_path / "admin.json"

    assert criar_admin._executar("Admin", "admin@x.com", criar_admin._ler_senha(), saida) == 0
    dados = json.loads(saida.read_text(encoding="utf-8"))
    assert dados["email"] == "admin@x.com"
    assert len(dados["codigos_recuperacao"]) == 8
    assert "Chave:" in capsys.readouterr().out

    # RN-ADM-01: segunda execução é recusada.
    assert criar_admin._executar("Outro", "outro@x.com", SENHA_PADRAO, None) == 1
    assert "apenas um" in capsys.readouterr().err


@pytest.mark.usefixtures("banco_vazio")
def test_senha_fraca_recusada(capsys: pytest.CaptureFixture[str]) -> None:
    assert criar_admin._executar("Admin", "admin@x.com", "fraca", None) == 1
    assert "pelo menos 10" in capsys.readouterr().err
