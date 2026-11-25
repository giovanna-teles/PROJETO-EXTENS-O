"""Rotas do administrador: cupons e faixas de desconto por quantidade (RF-ADM-07)."""

from fastapi import APIRouter, Response, status

from app.modulos.autenticacao.dependencias import AdminLogado
from app.modulos.descontos import servico
from app.modulos.descontos.esquemas import CupomEntrada, CupomSaida, FaixaDesconto, FaixasEntrada
from app.nucleo.banco import BancoDados
from app.nucleo.requisicao import Contexto

roteador = APIRouter(prefix="/admin", tags=["Admin — Descontos"])


@roteador.get("/cupons", summary="Lista cupons com a quantidade de usos")
async def listar(_admin: AdminLogado, db: BancoDados) -> list[CupomSaida]:
    return await servico.listar_cupons(db)


@roteador.post("/cupons", status_code=status.HTTP_201_CREATED, summary="Cria cupom")
async def criar(
    dados: CupomEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> CupomSaida:
    return await servico.criar_cupom(db, dados, admin.usuario.id, ctx)


@roteador.put("/cupons/{cupom_id}", summary="Atualiza cupom")
async def atualizar(
    cupom_id: int, dados: CupomEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> CupomSaida:
    return await servico.atualizar_cupom(db, cupom_id, dados, admin.usuario.id, ctx)


@roteador.delete(
    "/cupons/{cupom_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Exclui cupom"
)
async def remover(cupom_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto) -> Response:
    await servico.remover_cupom(db, cupom_id, admin.usuario.id, ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@roteador.get("/produtos/{produto_id}/faixas-desconto", summary="Faixas por quantidade")
async def listar_faixas(
    produto_id: int, _admin: AdminLogado, db: BancoDados
) -> list[FaixaDesconto]:
    return await servico.listar_faixas(db, produto_id)


@roteador.put("/produtos/{produto_id}/faixas-desconto", summary="Substitui as faixas do produto")
async def substituir_faixas(
    produto_id: int, dados: FaixasEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> list[FaixaDesconto]:
    return await servico.substituir_faixas(db, produto_id, dados.faixas, admin.usuario.id, ctx)
