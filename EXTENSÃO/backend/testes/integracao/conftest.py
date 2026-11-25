"""Fixtures e ajudantes compartilhados pelos testes de pedidos e de pós-venda."""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.catalogo.modelos import Produto
from app.nucleo.config import Configuracoes
from testes.conftest import AdminTeste, extrair_token, ler_emails
from testes.fabricas import criar_produto, criar_tabela_frete

URL = "/api/v1/pedidos"
ADMIN = "/api/v1/admin/pedidos"
ENDERECO = {
    "destinatario": "Maria da Silva", "cep": "01310100", "logradouro": "Avenida Paulista",
    "numero": "1000", "bairro": "Bela Vista", "cidade": "São Paulo", "uf": "SP",
}  # fmt: skip
PAGAMENTO = {
    "pix_manual_ativo": True, "pix_chave": "financeiro@elicibelts.com.br",
    "pix_titular": "Elicibelts Ltda", "transferencia_ativa": True,
    "transferencia_instrucoes": "Banco 001, agência 1234, conta 56789-0",
    "pix_automatico_ativo": True, "desconto_pix_percentual": 5,
}  # fmt: skip


async def _preparar_cliente(c: AsyncClient, config: Configuracoes, email: str) -> int:
    """Confirma o e-mail e cadastra o endereço; devolve o ID do endereço."""
    token = extrair_token(ler_emails(config, email)[0])
    await c.post("/api/v1/auth/confirmar-email", json={"token": token})
    resposta = await c.post("/api/v1/minha-conta/enderecos", json=ENDERECO)
    assert resposta.status_code == 201, resposta.text
    return int(resposta.json()["id"])


async def _escolhas(c: AsyncClient, endereco_id: int, forma: str = "PIX_MANUAL") -> dict[str, Any]:
    resumo = (await c.post("/api/v1/checkout/resumo", json={"endereco_id": endereco_id})).json()
    return {
        "endereco_id": endereco_id,
        "opcao_frete": resumo["opcoes_frete"][0]["codigo"],
        "forma_pagamento": forma,
    }


@pytest.fixture
async def loja(db: AsyncSession, admin_logado: AdminTeste) -> AdminTeste:
    """Tabela de frete e formas de pagamento configuradas."""
    await criar_tabela_frete(db)
    resposta = await admin_logado.cliente.put(
        "/api/v1/admin/configuracoes/pagamento", json=PAGAMENTO
    )
    assert resposta.status_code == 200, resposta.text
    return admin_logado


@pytest.fixture
async def compra(
    loja: AdminTeste, cliente_pf: AsyncClient, db: AsyncSession, config_teste: Configuracoes
) -> dict[str, Any]:
    """Cliente com e-mail confirmado, endereço e 2 unidades de um produto no carrinho."""
    produto = await criar_produto(db, estoque=5, preco_venda_centavos=10000, peso_gramas=300)
    endereco_id = await _preparar_cliente(cliente_pf, config_teste, "maria@exemplo.com.br")
    await cliente_pf.put(f"/api/v1/carrinho/itens/{produto.id}", json={"quantidade": 2})
    return {"produto": produto, "escolhas": await _escolhas(cliente_pf, endereco_id)}


async def _estoque(db: AsyncSession, produto_id: int) -> tuple[int, int]:
    produto = await db.get(Produto, produto_id, populate_existing=True)
    assert produto
    return produto.estoque_fisico, produto.estoque_reservado


async def _finalizar(c: AsyncClient, escolhas: dict[str, Any]) -> dict[str, Any]:
    resposta = await c.post(URL, json=escolhas)
    assert resposta.status_code == 201, resposta.text
    return dict(resposta.json())
