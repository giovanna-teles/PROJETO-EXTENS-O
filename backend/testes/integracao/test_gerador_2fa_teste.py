"""Gerador de código 2FA do ambiente de teste (botão na tela de login).

Só existe com GERADOR_2FA_TESTE=true, fora de produção e para pedidos do próprio computador.
"""

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.auditoria.modelos import LogAuditoria
from app.modulos.autenticacao import servico
from app.nucleo.config import Ambiente, Configuracoes, obter_configuracoes
from testes.conftest import SENHA_PADRAO

URL = "/api/v1/auth/gerador-2fa-teste"
EMAIL = "admin@elicibelts.com.br"


@pytest.fixture
def gerador_ligado(config_teste: Configuracoes, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GERADOR_2FA_TESTE", "true")
    obter_configuracoes.cache_clear()


async def test_desligado_por_padrao_a_rota_finge_nao_existir(
    cliente: AsyncClient, admin_criado: servico.AdministradorCriado
) -> None:
    assert (await cliente.get(URL)).json() == {"disponivel": False}
    resposta = await cliente.post(URL, json={"email": EMAIL, "senha": SENHA_PADRAO})
    assert resposta.status_code == 404


@pytest.mark.usefixtures("gerador_ligado")
async def test_codigo_gerado_permite_entrar_varias_vezes_seguidas(
    cliente: AsyncClient, admin_criado: servico.AdministradorCriado, db: AsyncSession
) -> None:
    assert (await cliente.get(URL)).json() == {"disponivel": True}
    for _ in range(2):  # o 2º login usa o código do período seguinte (o atual já foi usado)
        gerado = await cliente.post(URL, json={"email": EMAIL, "senha": SENHA_PADRAO})
        assert gerado.status_code == 200, gerado.text
        corpo = gerado.json()
        assert corpo["codigo"].isdigit()
        assert len(corpo["codigo"]) == 6
        assert 1 <= corpo["valido_por_segundos"] <= 60
        login = await cliente.post(
            "/api/v1/auth/entrar",
            json={"email": EMAIL, "senha": SENHA_PADRAO, "codigo_2fa": corpo["codigo"]},
        )
        assert login.status_code == 200, login.text
        cliente.cookies.clear()
    acoes = await db.scalars(
        select(LogAuditoria.acao).where(LogAuditoria.acao == "CODIGO_2FA_TESTE_GERADO")
    )
    assert len(acoes.all()) == 2


@pytest.mark.usefixtures("gerador_ligado")
async def test_exige_senha_correta_e_conta_de_administrador(
    cliente: AsyncClient, admin_criado: servico.AdministradorCriado
) -> None:
    errada = await cliente.post(URL, json={"email": EMAIL, "senha": "SenhaErrada123"})
    assert errada.status_code == 401
    assert "codigo" not in errada.json()
    inexistente = await cliente.post(
        URL, json={"email": "ninguem@exemplo.com.br", "senha": SENHA_PADRAO}
    )
    assert inexistente.status_code == 401


@pytest.mark.usefixtures("gerador_ligado")
async def test_pedido_de_outro_computador_nao_e_atendido(
    app: FastAPI, admin_criado: servico.AdministradorCriado
) -> None:
    transporte = ASGITransport(app=app, client=("203.0.113.7", 50000))
    async with AsyncClient(transport=transporte, base_url="http://teste") as remoto:
        assert (await remoto.get(URL)).json() == {"disponivel": False}
        resposta = await remoto.post(URL, json={"email": EMAIL, "senha": SENHA_PADRAO})
        assert resposta.status_code == 404


async def test_com_2fa_desligado_admin_entra_so_com_senha(
    cliente: AsyncClient,
    admin_criado: servico.AdministradorCriado,
    config_teste: Configuracoes,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EXIGIR_2FA_ADMIN", "false")
    obter_configuracoes.cache_clear()
    login = await cliente.post("/api/v1/auth/entrar", json={"email": EMAIL, "senha": SENHA_PADRAO})
    assert login.status_code == 200, login.text
    assert login.json().get("requer_2fa") is not True
    errada = await cliente.post(
        "/api/v1/auth/entrar", json={"email": EMAIL, "senha": "SenhaErrada123"}
    )
    assert errada.status_code == 401


def test_proibido_em_producao(config_teste: Configuracoes) -> None:
    with pytest.raises(ValidationError, match="GERADOR_2FA_TESTE"):
        Configuracoes(ambiente=Ambiente.PRODUCAO, gerador_2fa_teste=True)
