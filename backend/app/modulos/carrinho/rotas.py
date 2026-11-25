"""Rotas do carrinho, frete e checkout."""

from fastapi import APIRouter

from app.modulos.autenticacao.dependencias import AutenticacaoOpcional, UsuarioLogado
from app.modulos.carrinho import servico
from app.modulos.carrinho.esquemas import (
    AplicarCupom,
    CheckoutEntrada,
    CotarFrete,
    DefinirQuantidade,
    ItensEntrada,
    OpcaoFreteSaida,
    ResumoCarrinho,
    ResumoCheckout,
)
from app.nucleo.banco import BancoDados
from app.nucleo.limitador import limitador
from app.nucleo.requisicao import Contexto

roteador = APIRouter(tags=["Carrinho e checkout"])

LIMITE_COTACOES_POR_MINUTO = 30


def _pares(dados: ItensEntrada) -> list[tuple[int, int]]:
    return [(i.produto_id, i.quantidade) for i in dados.itens]


@roteador.get("/carrinho", summary="Meu carrinho, com preços e descontos calculados")
async def obter(autenticado: UsuarioLogado, db: BancoDados) -> ResumoCarrinho:
    return await servico.obter_resumo(db, autenticado.usuario)


@roteador.put("/carrinho/itens/{produto_id}", summary="Define a quantidade (0 remove)")
async def definir_quantidade(
    produto_id: int, dados: DefinirQuantidade, autenticado: UsuarioLogado, db: BancoDados
) -> ResumoCarrinho:
    return await servico.definir_quantidade(db, autenticado.usuario, produto_id, dados.quantidade)


@roteador.delete("/carrinho/itens/{produto_id}", summary="Remove um item")
async def remover_item(
    produto_id: int, autenticado: UsuarioLogado, db: BancoDados
) -> ResumoCarrinho:
    return await servico.definir_quantidade(db, autenticado.usuario, produto_id, 0)


@roteador.post("/carrinho/mesclar", summary="Une o carrinho do visitante ao da conta (login)")
async def mesclar(
    dados: ItensEntrada, autenticado: UsuarioLogado, db: BancoDados
) -> ResumoCarrinho:
    return await servico.mesclar(db, autenticado.usuario, _pares(dados))


@roteador.post("/carrinho/cupom", summary="Aplica um cupom")
async def aplicar_cupom(
    dados: AplicarCupom, autenticado: UsuarioLogado, db: BancoDados
) -> ResumoCarrinho:
    limitador.registrar(f"cupom:{autenticado.usuario.id}", 10)  # evita "adivinhar" cupons
    return await servico.aplicar_cupom(db, autenticado.usuario, dados.codigo)


@roteador.delete("/carrinho/cupom", summary="Remove o cupom")
async def remover_cupom(autenticado: UsuarioLogado, db: BancoDados) -> ResumoCarrinho:
    return await servico.remover_cupom(db, autenticado.usuario)


@roteador.post("/carrinho/simular", summary="Resumo do carrinho do visitante (sem login)")
async def simular(dados: ItensEntrada, db: BancoDados) -> ResumoCarrinho:
    return await servico.simular(db, _pares(dados))


@roteador.post("/frete/cotar", summary="Opções de frete para um CEP")
async def cotar_frete(
    dados: CotarFrete, db: BancoDados, ctx: Contexto, autenticado: AutenticacaoOpcional
) -> list[OpcaoFreteSaida]:
    limitador.registrar(f"frete:{ctx.ip}", LIMITE_COTACOES_POR_MINUTO)
    usuario_id = autenticado.usuario.id if autenticado else None
    return await servico.cotar_frete(db, dados.cep, _pares(dados), usuario_id)


@roteador.post(
    "/checkout/resumo", summary="Revisão do pedido: endereço, frete, totais e pendências"
)
async def resumo_checkout(
    dados: CheckoutEntrada, autenticado: UsuarioLogado, db: BancoDados
) -> ResumoCheckout:
    return await servico.resumo_checkout(
        db, autenticado.usuario, dados.endereco_id, dados.opcao_frete, dados.forma_pagamento
    )
