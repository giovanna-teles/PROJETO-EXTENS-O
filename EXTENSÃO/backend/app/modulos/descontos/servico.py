"""Cupons (RN-DES-02) e faixas de desconto por quantidade (RN-DES-03)."""

from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.auditoria import servico as auditoria
from app.modulos.catalogo.cache import cache_catalogo
from app.modulos.catalogo.modelos import Categoria, Produto
from app.modulos.descontos.esquemas import CupomEntrada, CupomSaida, FaixaDesconto
from app.modulos.descontos.modelos import Cupom, FaixaDescontoQuantidade, UsoCupom
from app.modulos.descontos.precificacao import CupomParaPrecificar, EscopoCupom, TipoCupom
from app.nucleo.erros import (
    ConflitoErro,
    DadosInvalidosErro,
    NaoEncontradoErro,
    RegraNegocioErro,
)
from app.nucleo.requisicao import ContextoRequisicao


class CupomInvalidoErro(RegraNegocioErro):
    codigo = "CUPOM_INVALIDO"


# ------------------------------------------------------------------------------ uso do cupom


async def _usos(db: AsyncSession, cupom_id: int, usuario_id: int | None = None) -> int:
    consulta = select(func.count(UsoCupom.id)).where(UsoCupom.cupom_id == cupom_id)
    if usuario_id is not None:
        consulta = consulta.where(UsoCupom.usuario_id == usuario_id)
    return await db.scalar(consulta) or 0


async def validar_cupom(
    db: AsyncSession, codigo: str, usuario_id: int | None, agora: datetime
) -> CupomParaPrecificar:
    """RN-DES-02: código existente e ativo, dentro da validade e dos limites de uso.

    O valor mínimo e o escopo (categorias/produtos) são conferidos pelo motor de preços,
    que conhece os itens do carrinho.
    """
    cupom = await db.scalar(select(Cupom).where(Cupom.codigo == codigo.strip().upper()))
    if cupom is None or not cupom.eh_ativo:
        raise CupomInvalidoErro("Cupom inválido.")
    if usuario_id is None:
        raise CupomInvalidoErro("Entre na sua conta para usar cupons.")
    if cupom.valido_de and agora < cupom.valido_de:
        raise CupomInvalidoErro("Este cupom ainda não está valendo.")
    if cupom.valido_ate and agora >= cupom.valido_ate:
        raise CupomInvalidoErro("Este cupom expirou.")
    if cupom.limite_usos_total is not None and await _usos(db, cupom.id) >= cupom.limite_usos_total:
        raise CupomInvalidoErro("Este cupom esgotou.")
    if (
        cupom.limite_usos_por_cliente is not None
        and await _usos(db, cupom.id, usuario_id) >= cupom.limite_usos_por_cliente
    ):
        raise CupomInvalidoErro("Você já usou este cupom o número máximo de vezes.")
    return CupomParaPrecificar(
        tipo=TipoCupom(cupom.tipo),
        valor=cupom.valor,
        escopo=EscopoCupom(cupom.escopo),
        ids_escopo=frozenset(cupom.ids_escopo or []),
        valor_minimo_pedido_centavos=cupom.valor_minimo_pedido_centavos,
    )


def descrever_cupom(cupom: CupomParaPrecificar) -> str:
    if cupom.tipo == TipoCupom.PERCENTUAL:
        return f"{cupom.valor}% de desconto"
    reais = f"{cupom.valor / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {reais} de desconto"


# ------------------------------------------------------------------------------- admin: cupons


async def _saida(db: AsyncSession, cupom: Cupom) -> CupomSaida:
    ids = cupom.ids_escopo or []
    skus: list[str] = []
    if cupom.escopo == EscopoCupom.PRODUTOS and ids:
        skus = list(await db.scalars(select(Produto.sku).where(Produto.id.in_(ids))))
    return CupomSaida(
        id=cupom.id,
        codigo=cupom.codigo,
        descricao=cupom.descricao,
        tipo=cupom.tipo,
        valor=cupom.valor,
        valido_de=cupom.valido_de,
        valido_ate=cupom.valido_ate,
        valor_minimo_pedido_centavos=cupom.valor_minimo_pedido_centavos,
        limite_usos_total=cupom.limite_usos_total,
        limite_usos_por_cliente=cupom.limite_usos_por_cliente,
        escopo=cupom.escopo,
        categoria_ids=ids if cupom.escopo == EscopoCupom.CATEGORIAS else [],
        skus=sorted(skus),
        eh_ativo=cupom.eh_ativo,
        usos_realizados=await _usos(db, cupom.id),
    )


async def listar_cupons(db: AsyncSession) -> list[CupomSaida]:
    cupons = await db.scalars(select(Cupom).order_by(Cupom.eh_ativo.desc(), Cupom.codigo))
    return [await _saida(db, c) for c in cupons]


async def _resolver_escopo(db: AsyncSession, dados: CupomEntrada) -> list[int] | None:
    if dados.escopo == EscopoCupom.CATEGORIAS:
        existentes = set(
            await db.scalars(select(Categoria.id).where(Categoria.id.in_(dados.categoria_ids)))
        )
        if faltando := set(dados.categoria_ids) - existentes:
            raise DadosInvalidosErro(
                "Categoria inexistente.",
                detalhes=[
                    {"campo": "categoria_ids", "mensagem": f"Não existem: {sorted(faltando)}"}
                ],
            )
        return sorted(existentes)
    if dados.escopo == EscopoCupom.PRODUTOS:
        skus = {s.strip().upper() for s in dados.skus if s.strip()}
        encontrados = dict(
            (await db.execute(select(Produto.sku, Produto.id).where(Produto.sku.in_(skus)))).all()
        )
        if skus_faltando := skus - set(encontrados):
            raise DadosInvalidosErro(
                "SKU inexistente.",
                detalhes=[
                    {
                        "campo": "skus",
                        "mensagem": f"Não encontrados: {', '.join(sorted(skus_faltando))}",
                    }
                ],
            )
        return sorted(encontrados.values())
    return None


def _campos(dados: CupomEntrada) -> dict[str, object]:
    return dados.model_dump(exclude={"categoria_ids", "skus"})


async def criar_cupom(
    db: AsyncSession, dados: CupomEntrada, admin_id: int, ctx: ContextoRequisicao
) -> CupomSaida:
    if await db.scalar(select(Cupom.id).where(Cupom.codigo == dados.codigo)):
        raise ConflitoErro(
            "Já existe um cupom com este código.",
            codigo="CUPOM_DUPLICADO",
            detalhes=[{"campo": "codigo", "mensagem": "Já existe um cupom com este código."}],
        )
    cupom = Cupom(**_campos(dados), ids_escopo=await _resolver_escopo(db, dados))
    db.add(cupom)
    await db.flush()
    await auditoria.registrar(
        db, acao="CUPOM_CRIADO", usuario_id=admin_id, entidade="cupons", entidade_id=cupom.id,
        depois={"codigo": cupom.codigo, "tipo": cupom.tipo, "valor": cupom.valor}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await _saida(db, cupom)


async def atualizar_cupom(
    db: AsyncSession, cupom_id: int, dados: CupomEntrada, admin_id: int, ctx: ContextoRequisicao
) -> CupomSaida:
    cupom = await db.get(Cupom, cupom_id)
    if cupom is None:
        raise NaoEncontradoErro("Cupom não encontrado.")
    repetido = await db.scalar(
        select(Cupom.id).where(Cupom.codigo == dados.codigo, Cupom.id != cupom_id)
    )
    if repetido:
        raise ConflitoErro("Já existe um cupom com este código.", codigo="CUPOM_DUPLICADO")
    for campo, valor in _campos(dados).items():
        setattr(cupom, campo, valor)
    cupom.ids_escopo = await _resolver_escopo(db, dados)
    await auditoria.registrar(
        db, acao="CUPOM_ATUALIZADO", usuario_id=admin_id, entidade="cupons", entidade_id=cupom_id,
        depois={"codigo": cupom.codigo, "eh_ativo": cupom.eh_ativo}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await _saida(db, cupom)


async def remover_cupom(
    db: AsyncSession, cupom_id: int, admin_id: int, ctx: ContextoRequisicao
) -> None:
    cupom = await db.get(Cupom, cupom_id)
    if cupom is None:
        raise NaoEncontradoErro("Cupom não encontrado.")
    if await _usos(db, cupom_id):
        raise RegraNegocioErro(
            "Este cupom já foi usado em pedidos. Desative-o em vez de excluir.",
            codigo="CUPOM_EM_USO",
        )
    await db.delete(cupom)
    await auditoria.registrar(
        db, acao="CUPOM_REMOVIDO", usuario_id=admin_id, entidade="cupons", entidade_id=cupom_id,
        ip=ctx.ip,
    )  # fmt: skip
    await db.commit()


# ------------------------------------------------------------------ faixas por quantidade


async def faixas_por_produto(
    db: AsyncSession, produto_ids: list[int]
) -> dict[int, tuple[tuple[int, int], ...]]:
    if not produto_ids:
        return {}
    faixas = await db.scalars(
        select(FaixaDescontoQuantidade)
        .where(FaixaDescontoQuantidade.produto_id.in_(produto_ids))
        .order_by(FaixaDescontoQuantidade.quantidade_minima)
    )
    resultado: dict[int, list[tuple[int, int]]] = {}
    for faixa in faixas:
        resultado.setdefault(faixa.produto_id, []).append(
            (faixa.quantidade_minima, faixa.percentual_desconto)
        )
    return {pid: tuple(lista) for pid, lista in resultado.items()}


async def substituir_faixas(
    db: AsyncSession, produto_id: int, faixas: list[FaixaDesconto], admin_id: int,
    ctx: ContextoRequisicao,
) -> list[FaixaDesconto]:  # fmt: skip
    if await db.get(Produto, produto_id) is None:
        raise NaoEncontradoErro("Produto não encontrado.")
    await db.execute(
        delete(FaixaDescontoQuantidade).where(FaixaDescontoQuantidade.produto_id == produto_id)
    )
    db.add_all(FaixaDescontoQuantidade(produto_id=produto_id, **f.model_dump()) for f in faixas)
    await auditoria.registrar(
        db, acao="FAIXAS_DESCONTO_ALTERADAS", usuario_id=admin_id, entidade="produtos",
        entidade_id=produto_id, depois={"faixas": [f.model_dump() for f in faixas]}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    cache_catalogo.limpar()
    return sorted(faixas, key=lambda f: f.quantidade_minima)


async def listar_faixas(db: AsyncSession, produto_id: int) -> list[FaixaDesconto]:
    faixas = (await faixas_por_produto(db, [produto_id])).get(produto_id, ())
    return [FaixaDesconto(quantidade_minima=q, percentual_desconto=p) for q, p in faixas]
