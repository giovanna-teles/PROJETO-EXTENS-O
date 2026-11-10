"""Rotas públicas da loja: /api/v1/catalogo/..."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.compartilhado.esquemas import Pagina, ParametrosPaginacao, obter_paginacao
from app.modulos.catalogo import servico
from app.modulos.catalogo.esquemas import (
    OpcoesFiltro,
    Ordenacao,
    ProdutoDetalhe,
    ProdutoResumo,
    Vitrine,
)
from app.modulos.catalogo.servico import FiltroCatalogo
from app.nucleo.banco import BancoDados

roteador = APIRouter(prefix="/catalogo", tags=["Catálogo (loja)"])


@roteador.get("/vitrine", summary="Destaques, promoções e categorias da página inicial")
async def vitrine(db: BancoDados) -> Vitrine:
    return await servico.obter_vitrine(db)


@roteador.get("/filtros", summary="Opções disponíveis para os filtros do catálogo")
async def filtros(db: BancoDados) -> OpcoesFiltro:
    return await servico.obter_opcoes_filtro(db)


@roteador.get("/produtos", summary="Lista produtos com busca, filtros e ordenação")
async def listar_produtos(
    db: BancoDados,
    paginacao: Annotated[ParametrosPaginacao, Depends(obter_paginacao)],
    busca: Annotated[str | None, Query(max_length=100)] = None,
    categoria: Annotated[str | None, Query(max_length=100)] = None,
    marca: int | None = None,
    perfil: Annotated[str | None, Query(max_length=20)] = None,
    comprimento_min: Annotated[int | None, Query(ge=0)] = None,
    comprimento_max: Annotated[int | None, Query(ge=0)] = None,
    preco_min: Annotated[int | None, Query(ge=0, description="Em centavos")] = None,
    preco_max: Annotated[int | None, Query(ge=0, description="Em centavos")] = None,
    disponivel: bool = False,
    ordenar: Ordenacao = "relevancia",
) -> Pagina[ProdutoResumo]:
    filtro = FiltroCatalogo(
        busca=busca,
        categoria=categoria,
        marca_id=marca,
        perfil=perfil,
        comprimento_min=comprimento_min,
        comprimento_max=comprimento_max,
        preco_min=preco_min,
        preco_max=preco_max,
        somente_disponiveis=disponivel,
        ordenar=ordenar,
    )
    itens, total = await servico.listar_produtos(db, filtro, paginacao)
    return Pagina[ProdutoResumo].montar(itens, total, paginacao.pagina, paginacao.tamanho)


@roteador.get("/produtos/{slug}", summary="Página do produto")
async def obter_produto(
    slug: Annotated[str, Path(max_length=200)], db: BancoDados
) -> ProdutoDetalhe:
    return await servico.obter_produto(db, slug)
