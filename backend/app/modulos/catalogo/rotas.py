"""Rotas públicas da loja: /api/v1/catalogo/...

Desempenho (RNF-01): as respostas públicas ficam em cache JÁ CONVERTIDAS para JSON — um acesso
em cache não consulta o banco nem refaz validação/serialização. O cache é limpo a cada alteração
de catálogo ou estoque (ver catalogo/cache.py).
"""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from pydantic import BaseModel

from app.compartilhado.esquemas import Pagina, ParametrosPaginacao, obter_paginacao
from app.modulos.catalogo import servico
from app.modulos.catalogo.cache import cache_catalogo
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


async def _json_em_cache(chave: str, gerar: Callable[[], Awaitable[BaseModel]]) -> Response:
    conteudo = cache_catalogo.obter(f"json:{chave}")
    if conteudo is None:
        conteudo = (await gerar()).model_dump_json().encode()
        cache_catalogo.guardar(f"json:{chave}", conteudo)
    return Response(content=conteudo, media_type="application/json")


@roteador.get(
    "/vitrine",
    response_model=Vitrine,
    summary="Destaques, promoções e categorias da página inicial",
)
async def vitrine(db: BancoDados) -> Response:
    return await _json_em_cache("vitrine", lambda: servico.obter_vitrine(db))


@roteador.get(
    "/filtros",
    response_model=OpcoesFiltro,
    summary="Opções disponíveis para os filtros do catálogo",
)
async def filtros(db: BancoDados) -> Response:
    return await _json_em_cache("filtros", lambda: servico.obter_opcoes_filtro(db))


@roteador.get(
    "/produtos",
    response_model=Pagina[ProdutoResumo],
    summary="Lista produtos com busca, filtros e ordenação",
)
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
) -> Response:
    filtro = FiltroCatalogo(
        busca=busca.strip() if busca else None,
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

    async def gerar() -> Pagina[ProdutoResumo]:
        itens, total = await servico.listar_produtos(db, filtro, paginacao)
        return Pagina[ProdutoResumo].montar(itens, total, paginacao.pagina, paginacao.tamanho)

    return await _json_em_cache(f"lista:{filtro!r}:{paginacao.pagina}:{paginacao.tamanho}", gerar)


@roteador.get("/produtos/{slug}", response_model=ProdutoDetalhe, summary="Página do produto")
async def obter_produto(slug: Annotated[str, Path(max_length=200)], db: BancoDados) -> Response:
    return await _json_em_cache(f"produto:{slug}", lambda: servico.obter_produto(db, slug))
