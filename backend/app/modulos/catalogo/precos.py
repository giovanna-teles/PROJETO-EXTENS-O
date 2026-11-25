"""Preço vigente do produto (RN-DES-01): promocional dentro da vigência, senão o normal.

A mesma regra existe em Python (para montar respostas) e em SQL (para filtrar e ordenar por
preço no banco). Os testes garantem que as duas dão o mesmo resultado.
"""

from datetime import datetime

from sqlalchemy import ColumnElement, and_, case, or_

from app.modulos.catalogo.modelos import Produto


def promocao_vigente(produto: Produto, agora: datetime) -> bool:
    if produto.preco_promocional_centavos is None:
        return False
    if produto.promocao_inicio_em is not None and produto.promocao_inicio_em > agora:
        return False
    return produto.promocao_fim_em is None or produto.promocao_fim_em > agora


def preco_atual(produto: Produto, agora: datetime) -> int:
    if promocao_vigente(produto, agora) and produto.preco_promocional_centavos is not None:
        return produto.preco_promocional_centavos
    return produto.preco_venda_centavos


def condicao_promocao_vigente(agora: datetime) -> ColumnElement[bool]:
    return and_(
        Produto.preco_promocional_centavos.is_not(None),
        or_(Produto.promocao_inicio_em.is_(None), Produto.promocao_inicio_em <= agora),
        or_(Produto.promocao_fim_em.is_(None), Produto.promocao_fim_em > agora),
    )


def expressao_preco_atual(agora: datetime) -> ColumnElement[int]:
    return case(
        (condicao_promocao_vigente(agora), Produto.preco_promocional_centavos),
        else_=Produto.preco_venda_centavos,
    )
