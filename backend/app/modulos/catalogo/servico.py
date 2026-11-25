"""Consultas públicas do catálogo: vitrine (home), listagem com filtros e página do produto.

RN-PRO-02: só aparecem produtos ATIVOS, de categoria e marca ativas.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager, selectinload

from app.compartilhado.esquemas import ParametrosPaginacao
from app.modulos.catalogo.cache import cache_catalogo
from app.modulos.catalogo.esquemas import (
    CategoriaVitrine,
    ImagemPublica,
    OpcoesFiltro,
    Ordenacao,
    ProdutoDetalhe,
    ProdutoResumo,
    ReferenciaSimples,
    Vitrine,
)
from app.modulos.catalogo.modelos import Categoria, ImagemProduto, Marca, Produto
from app.modulos.catalogo.precos import condicao_promocao_vigente, expressao_preco_atual
from app.modulos.descontos.servico import faixas_por_produto
from app.nucleo.banco import agora_utc
from app.nucleo.erros import NaoEncontradoErro

QUANTIDADE_VITRINE = 8


@dataclass
class FiltroCatalogo:
    busca: str | None = None
    categoria: str | None = None  # slug
    marca_id: int | None = None
    perfil: str | None = None
    comprimento_min: int | None = None
    comprimento_max: int | None = None
    preco_min: int | None = None  # centavos
    preco_max: int | None = None
    somente_disponiveis: bool = False
    ordenar: Ordenacao = "relevancia"


def _consulta_visivel() -> Select[Produto]:
    return (
        select(Produto)
        .join(Categoria, Produto.categoria_id == Categoria.id)
        .join(Marca, Produto.marca_id == Marca.id)
        .where(Produto.eh_ativo.is_(True), Categoria.eh_ativo.is_(True), Marca.eh_ativo.is_(True))
        .options(
            contains_eager(Produto.categoria),
            contains_eager(Produto.marca),
            selectinload(Produto.imagens),
        )
    )


def _aplicar_filtros(
    consulta: Select[Produto], filtro: FiltroCatalogo, agora: datetime
) -> Select[Produto]:
    if filtro.busca and (termo := filtro.busca.strip()):
        consulta = consulta.where(
            or_(
                Produto.nome.icontains(termo, autoescape=True),
                Produto.sku.icontains(termo, autoescape=True),
                Produto.codigo_fabricante.icontains(termo, autoescape=True),
                Produto.referencias_cruzadas.icontains(termo, autoescape=True),
                Produto.perfil.icontains(termo, autoescape=True),
                Marca.nome.icontains(termo, autoescape=True),
            )
        )
    if filtro.categoria:
        consulta = consulta.where(Categoria.slug == filtro.categoria)
    if filtro.marca_id is not None:
        consulta = consulta.where(Produto.marca_id == filtro.marca_id)
    if filtro.perfil:
        consulta = consulta.where(Produto.perfil == filtro.perfil)
    if filtro.comprimento_min is not None:
        consulta = consulta.where(Produto.comprimento_mm >= filtro.comprimento_min)
    if filtro.comprimento_max is not None:
        consulta = consulta.where(Produto.comprimento_mm <= filtro.comprimento_max)
    preco = expressao_preco_atual(agora)
    if filtro.preco_min is not None:
        consulta = consulta.where(preco >= filtro.preco_min)
    if filtro.preco_max is not None:
        consulta = consulta.where(preco <= filtro.preco_max)
    if filtro.somente_disponiveis:
        consulta = consulta.where(Produto.estoque_fisico - Produto.estoque_reservado > 0)
    return consulta


def _ordenar(consulta: Select[Produto], ordenar: Ordenacao, agora: datetime) -> Select[Produto]:
    preco = expressao_preco_atual(agora)
    disponivel_primeiro = (Produto.estoque_fisico - Produto.estoque_reservado > 0).desc()
    criterios = {
        "relevancia": (disponivel_primeiro, Produto.eh_destaque.desc(), Produto.nome),
        "menor_preco": (preco.asc(), Produto.nome),
        "maior_preco": (preco.desc(), Produto.nome),
        "nome": (Produto.nome,),
        "novidades": (Produto.id.desc(),),
    }[ordenar]
    return consulta.order_by(*criterios, Produto.id)


async def listar_produtos(
    db: AsyncSession, filtro: FiltroCatalogo, paginacao: ParametrosPaginacao
) -> tuple[list[ProdutoResumo], int]:
    agora = agora_utc()
    filtrada = _aplicar_filtros(_consulta_visivel(), filtro, agora)
    total = (
        await db.scalar(
            select(func.count()).select_from(
                filtrada.with_only_columns(Produto.id).order_by(None).subquery()
            )
        )
        or 0
    )
    produtos = await db.scalars(
        _ordenar(filtrada, filtro.ordenar, agora)
        .offset(paginacao.deslocamento)
        .limit(paginacao.tamanho)
    )
    return [ProdutoResumo.de_produto(p, agora) for p in produtos.unique()], total


async def obter_produto(db: AsyncSession, slug: str) -> ProdutoDetalhe:
    produto = await db.scalar(_consulta_visivel().where(Produto.slug == slug))
    if produto is None:
        raise NaoEncontradoErro("Produto não encontrado.")
    detalhe = ProdutoDetalhe.de_produto_completo(produto, agora_utc())
    faixas = (await faixas_por_produto(db, [produto.id])).get(produto.id, ())
    detalhe.faixas_desconto = [
        {"quantidade_minima": q, "percentual_desconto": p} for q, p in faixas
    ]
    return detalhe


async def _categorias_com_contagem(db: AsyncSession) -> list[CategoriaVitrine]:
    linhas = await db.execute(
        select(Produto.categoria_id, func.count(Produto.id))
        .join(Marca, Produto.marca_id == Marca.id)
        .where(Produto.eh_ativo.is_(True), Marca.eh_ativo.is_(True))
        .group_by(Produto.categoria_id)
    )
    contagens: dict[int, int] = dict(linhas.all())
    categorias = await db.scalars(
        select(Categoria)
        .where(Categoria.eh_ativo.is_(True))
        .order_by(Categoria.ordem, Categoria.nome)
    )
    imagens = await _imagem_por_categoria(db)
    return [
        CategoriaVitrine(
            nome=c.nome,
            slug=c.slug,
            descricao=c.descricao,
            quantidade_produtos=contagens.get(c.id, 0),
            imagem=imagens.get(c.id),
        )
        for c in categorias
    ]


async def _imagem_por_categoria(db: AsyncSession) -> dict[int, ImagemPublica]:
    """Foto principal do primeiro produto visível (com foto) de cada categoria."""
    linhas = await db.execute(
        select(Produto.categoria_id, ImagemProduto.arquivo, ImagemProduto.texto_alternativo)
        .join(ImagemProduto, ImagemProduto.produto_id == Produto.id)
        .join(Marca, Produto.marca_id == Marca.id)
        .where(Produto.eh_ativo.is_(True), Marca.eh_ativo.is_(True))
        .order_by(
            Produto.categoria_id,
            Produto.nome,
            ImagemProduto.eh_principal.desc(),
            ImagemProduto.ordem,
            ImagemProduto.id,
        )
    )
    imagens: dict[int, ImagemPublica] = {}
    for categoria_id, arquivo, texto in linhas.all():
        imagens.setdefault(
            categoria_id,
            ImagemPublica(url=f"/imagens/produtos/{arquivo}", texto_alternativo=texto),
        )
    return imagens


async def obter_vitrine(db: AsyncSession) -> Vitrine:
    """RF-CLI-06: destaques, promoções e categorias da home (com cache)."""
    if (em_cache := cache_catalogo.obter("vitrine")) is not None:
        return em_cache  # type: ignore[no-any-return]
    agora = agora_utc()
    disponivel = Produto.estoque_fisico - Produto.estoque_reservado > 0
    destaques = await db.scalars(
        _consulta_visivel()
        .where(Produto.eh_destaque.is_(True))
        .order_by(disponivel.desc(), Produto.nome)
        .limit(QUANTIDADE_VITRINE)
    )
    promocoes = await db.scalars(
        _consulta_visivel()
        .where(condicao_promocao_vigente(agora), disponivel)
        .order_by(Produto.promocao_fim_em.is_(None), Produto.promocao_fim_em, Produto.nome)
        .limit(QUANTIDADE_VITRINE)
    )
    vitrine = Vitrine(
        destaques=[ProdutoResumo.de_produto(p, agora) for p in destaques.unique()],
        promocoes=[ProdutoResumo.de_produto(p, agora) for p in promocoes.unique()],
        categorias=[c for c in await _categorias_com_contagem(db) if c.quantidade_produtos > 0],
    )
    cache_catalogo.guardar("vitrine", vitrine)
    return vitrine


async def obter_opcoes_filtro(db: AsyncSession) -> OpcoesFiltro:
    if (em_cache := cache_catalogo.obter("filtros")) is not None:
        return em_cache  # type: ignore[no-any-return]
    visiveis = (
        _consulta_visivel().with_only_columns(Produto.perfil).where(Produto.perfil.is_not(None))
    )
    perfis = sorted({p for p in await db.scalars(visiveis.distinct()) if p})
    marcas = await db.scalars(select(Marca).where(Marca.eh_ativo.is_(True)).order_by(Marca.nome))
    opcoes = OpcoesFiltro(
        categorias=await _categorias_com_contagem(db),
        marcas=[ReferenciaSimples.model_validate(m) for m in marcas],
        perfis=perfis,
    )
    cache_catalogo.guardar("filtros", opcoes)
    return opcoes
