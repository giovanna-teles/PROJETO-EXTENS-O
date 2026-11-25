"""Etapa 10 — hardening: varredura de permissões em TODAS as rotas e LGPD do pós-venda.

A varredura lê as rotas da própria aplicação: uma rota administrativa nova fica coberta
automaticamente (doc 05 — escalada de privilégio).
"""

import re
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.notificacoes.modelos import EmailSaida
from app.modulos.pedidos.modelos import Pedido
from app.modulos.posvenda.modelos import Estorno
from app.nucleo.config import Configuracoes, obter_configuracoes
from testes.conftest import SENHA_PADRAO, AdminTeste
from testes.integracao.test_posvenda import COMPROVANTE, _pago

# Rotas de cliente que exigem login (as públicas — catálogo, cadastro, CEP… — ficam de fora).
CHAVE_PIX = "pix.estorno@exemplo.com.br"  # diferente do e-mail da cliente
PREFIXOS_CLIENTE = ("/api/v1/pedidos", "/api/v1/minha-conta", "/api/v1/checkout")


def _rotas(app: FastAPI, prefixos: tuple[str, ...]) -> list[tuple[str, str]]:
    """Todas as rotas da API, lidas da especificação OpenAPI da própria aplicação."""
    rotas: list[tuple[str, str]] = []
    for caminho, operacoes in app.openapi()["paths"].items():
        if caminho.startswith(prefixos):
            concreto = re.sub(r"\{[^}]+\}", "1", caminho)
            rotas.extend((metodo.upper(), concreto) for metodo in sorted(operacoes))
    return rotas


class TestVarreduraDePermissoes:
    async def test_toda_rota_admin_recusa_visitante_e_cliente(
        self, app: FastAPI, cliente: AsyncClient, cliente_pf: AsyncClient
    ) -> None:
        rotas = _rotas(app, ("/api/v1/admin",))
        assert len(rotas) > 80  # garante que a varredura realmente encontrou as rotas
        for metodo, caminho in rotas:
            visitante = await cliente.request(metodo, caminho)
            assert visitante.status_code == 401, (metodo, caminho, visitante.status_code)
            logado = await cliente_pf.request(metodo, caminho)
            assert logado.status_code == 403, (metodo, caminho, logado.status_code)

    async def test_rotas_do_cliente_exigem_login(self, app: FastAPI, cliente: AsyncClient) -> None:
        rotas = _rotas(app, PREFIXOS_CLIENTE)
        assert len(rotas) > 15
        for metodo, caminho in rotas:
            resposta = await cliente.request(metodo, caminho)
            assert resposta.status_code == 401, (metodo, caminho, resposta.status_code)

    async def test_escrita_sem_token_csrf_e_recusada(self, cliente_pf: AsyncClient) -> None:
        sem_csrf = cliente_pf.headers.pop("X-CSRF-Token")
        try:
            resposta = await cliente_pf.post("/api/v1/minha-conta/enderecos", json={})
            assert resposta.status_code == 403
        finally:
            cliente_pf.headers["X-CSRF-Token"] = sem_csrf

    async def test_cabecalhos_de_seguranca(self, cliente: AsyncClient) -> None:
        resposta = await cliente.get("/api/v1/saude")
        csp = resposta.headers["content-security-policy"]
        assert "script-src 'self';" in csp
        assert "unsafe-inline" not in csp
        assert "frame-ancestors 'none'" in csp
        assert resposta.headers["x-content-type-options"] == "nosniff"
        assert resposta.headers["x-frame-options"] == "DENY"
        assert "server" not in {k.lower() for k in resposta.headers if k.lower() == "x-powered-by"}


@pytest.fixture(autouse=True)
def _emissores(config_teste: Configuracoes, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVEDOR_NFE", "simulado")
    obter_configuracoes.cache_clear()


class TestLgpdPosVenda:
    async def test_exportacao_traz_pedidos_sem_chave_pix(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste
    ) -> None:
        _pedido_id, numero = await _pago(cliente_pf, compra, loja)
        await cliente_pf.post(f"/api/v1/pedidos/{numero}/cancelar", json={"chave_pix": CHAVE_PIX})
        dados = (await cliente_pf.get("/api/v1/minha-conta/exportar")).json()
        assert [p["numero"] for p in dados["pedidos"]] == [numero]
        pedido = dados["pedidos"][0]
        assert pedido["itens"][0]["quantidade"] == 2
        assert pedido["estornos"] == [
            {"valor_centavos": 20500, "status": "PENDENTE", "concluido_em": None}
        ]
        assert CHAVE_PIX not in str(dados)

    async def test_exclusao_limpa_dados_do_pos_venda(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste, db: AsyncSession
    ) -> None:
        pedido_id, numero = await _pago(cliente_pf, compra, loja)
        await cliente_pf.post(f"/api/v1/pedidos/{numero}/cancelar", json={"chave_pix": CHAVE_PIX})
        estorno = (await loja.cliente.get(f"/api/v1/admin/pedidos/{pedido_id}")).json()[
            "posvenda_admin"
        ]["estornos"][0]
        await loja.cliente.post(
            f"/api/v1/admin/pedidos/{pedido_id}/estornos/{estorno['id']}/concluir",
            files=COMPROVANTE,
        )
        assert await db.scalar(
            select(EmailSaida.id).where(EmailSaida.destinatario == "maria@exemplo.com.br")
        )

        excluir = await cliente_pf.post("/api/v1/minha-conta/excluir", json={"senha": SENHA_PADRAO})
        assert excluir.status_code in (200, 204), excluir.text

        pedido = await db.get(Pedido, pedido_id, populate_existing=True)
        assert pedido
        assert pedido.cliente_email.endswith("@anonimizado.invalid")
        assert pedido.cliente_telefone == ""
        assert pedido.cliente_documento  # dado fiscal mantido (LGPD art. 16, I)
        assert await db.scalar(select(Estorno.chave_pix_cifrada)) is None  # estorno concluído
        emails = list(await db.scalars(select(EmailSaida)))
        assert emails
        assert all("maria@" not in e.destinatario for e in emails if e.pedido_id == pedido_id)
        assert all("Maria" not in e.html for e in emails if e.pedido_id == pedido_id)
