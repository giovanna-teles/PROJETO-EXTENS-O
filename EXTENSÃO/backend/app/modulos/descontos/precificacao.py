"""Motor de preços — função PURA (sem banco), usada pelo carrinho, checkout e pedidos.

RN-DES-06 — ordem de cálculo:
    1. preço vigente do produto (promocional dentro da vigência, senão o normal — RN-DES-01)
    2. desconto por quantidade (melhor faixa atingida — RN-DES-03)
    3. cupom (um por pedido, sobre os itens do escopo — RN-DES-02)
    4. desconto da forma de pagamento (RN-DES-04 — usado a partir da Etapa 5)
    5. frete
Nenhum item fica abaixo de R$ 0,01 por unidade.
Arredondamento: meio centavo para cima (valores sempre em centavos inteiros — ADR-08).
"""

from dataclasses import dataclass, field
from enum import StrEnum

CENTAVO_MINIMO_POR_UNIDADE = 1
CEM_POR_CENTO = 100


class TipoCupom(StrEnum):
    PERCENTUAL = "PERCENTUAL"
    VALOR_FIXO = "VALOR_FIXO"


class EscopoCupom(StrEnum):
    TODOS = "TODOS"
    CATEGORIAS = "CATEGORIAS"
    PRODUTOS = "PRODUTOS"


class CupomNaoAplicavelErro(Exception):
    """O cupom é válido, mas não pode ser usado neste carrinho (mensagem para o cliente)."""


@dataclass(frozen=True)
class ItemParaPrecificar:
    produto_id: int
    categoria_id: int
    quantidade: int
    preco_unitario_centavos: int  # já é o preço VIGENTE (com promoção, se houver)
    faixas_quantidade: tuple[tuple[int, int], ...] = ()  # (quantidade mínima, % de desconto)


@dataclass(frozen=True)
class CupomParaPrecificar:
    tipo: TipoCupom
    valor: int  # % (1 a 100) ou centavos
    escopo: EscopoCupom = EscopoCupom.TODOS
    ids_escopo: frozenset[int] = frozenset()
    valor_minimo_pedido_centavos: int = 0


@dataclass
class ItemPrecificado:
    produto_id: int
    quantidade: int
    preco_unitario_centavos: int
    percentual_desconto_quantidade: int
    preco_unitario_com_desconto_centavos: int
    desconto_quantidade_centavos: int
    subtotal_centavos: int  # após o desconto por quantidade
    desconto_cupom_centavos: int = 0

    @property
    def total_centavos(self) -> int:
        return self.subtotal_centavos - self.desconto_cupom_centavos


@dataclass
class Precificacao:
    itens: list[ItemPrecificado] = field(default_factory=list)
    subtotal_bruto_centavos: int = 0
    desconto_quantidade_centavos: int = 0
    subtotal_centavos: int = 0
    desconto_cupom_centavos: int = 0
    desconto_pagamento_centavos: int = 0
    frete_centavos: int = 0

    @property
    def valor_produtos_centavos(self) -> int:
        """Valor dos produtos após todos os descontos (base do frete grátis)."""
        return (
            self.subtotal_centavos - self.desconto_cupom_centavos - self.desconto_pagamento_centavos
        )

    @property
    def total_centavos(self) -> int:
        return self.valor_produtos_centavos + self.frete_centavos


def percentual_de(valor: int, percentual: int) -> int:
    """Percentual de um valor em centavos, arredondando meio centavo para cima."""
    return (valor * percentual + CEM_POR_CENTO // 2) // CEM_POR_CENTO


def melhor_faixa(quantidade: int, faixas: tuple[tuple[int, int], ...]) -> int:
    """RN-DES-03: maior percentual entre as faixas cuja quantidade mínima foi atingida."""
    return max((pct for minimo, pct in faixas if quantidade >= minimo), default=0)


def _elegivel(item: ItemParaPrecificar, cupom: CupomParaPrecificar) -> bool:
    if cupom.escopo == EscopoCupom.CATEGORIAS:
        return item.categoria_id in cupom.ids_escopo
    if cupom.escopo == EscopoCupom.PRODUTOS:
        return item.produto_id in cupom.ids_escopo
    return True


def _precificar_item(item: ItemParaPrecificar) -> ItemPrecificado:
    percentual = melhor_faixa(item.quantidade, item.faixas_quantidade)
    unitario = max(
        item.preco_unitario_centavos - percentual_de(item.preco_unitario_centavos, percentual),
        CENTAVO_MINIMO_POR_UNIDADE,
    )
    return ItemPrecificado(
        produto_id=item.produto_id,
        quantidade=item.quantidade,
        preco_unitario_centavos=item.preco_unitario_centavos,
        percentual_desconto_quantidade=percentual,
        preco_unitario_com_desconto_centavos=unitario,
        desconto_quantidade_centavos=(item.preco_unitario_centavos - unitario) * item.quantidade,
        subtotal_centavos=unitario * item.quantidade,
    )


def _aplicar_cupom(
    entrada: list[ItemParaPrecificar], itens: list[ItemPrecificado], cupom: CupomParaPrecificar,
    subtotal: int,
) -> int:  # fmt: skip
    if subtotal < cupom.valor_minimo_pedido_centavos:
        raise CupomNaoAplicavelErro("O valor do pedido não atinge o mínimo exigido pelo cupom.")
    elegiveis = [it for orig, it in zip(entrada, itens, strict=True) if _elegivel(orig, cupom)]
    base = sum(it.subtotal_centavos for it in elegiveis)
    if base == 0:
        raise CupomNaoAplicavelErro("Este cupom não vale para os produtos do carrinho.")

    if cupom.tipo == TipoCupom.PERCENTUAL:
        desconto = percentual_de(base, cupom.valor)
    else:
        desconto = cupom.valor
    # Nenhuma unidade pode ficar abaixo de R$ 0,01 (RN-DES-06).
    desconto = min(
        desconto, base - sum(it.quantidade for it in elegiveis) * CENTAVO_MINIMO_POR_UNIDADE
    )
    desconto = max(desconto, 0)

    # Rateio proporcional entre os itens (necessário para a nota fiscal); sobra vai no último.
    restante = desconto
    for indice, item in enumerate(elegiveis):
        if indice == len(elegiveis) - 1:
            parte = restante
        else:
            parte = desconto * item.subtotal_centavos // base
        item.desconto_cupom_centavos = parte
        restante -= parte
    return desconto


def precificar(
    itens: list[ItemParaPrecificar],
    cupom: CupomParaPrecificar | None = None,
    percentual_pagamento: int = 0,
    frete_centavos: int = 0,
) -> Precificacao:
    """Calcula todos os valores do carrinho/pedido. Lança CupomNaoAplicavelErro se for o caso."""
    precificados = [_precificar_item(item) for item in itens if item.quantidade > 0]
    entrada = [item for item in itens if item.quantidade > 0]
    resultado = Precificacao(itens=precificados, frete_centavos=frete_centavos)
    resultado.subtotal_bruto_centavos = sum(
        i.preco_unitario_centavos * i.quantidade for i in precificados
    )
    resultado.desconto_quantidade_centavos = sum(
        i.desconto_quantidade_centavos for i in precificados
    )
    resultado.subtotal_centavos = sum(i.subtotal_centavos for i in precificados)
    if cupom is not None and precificados:
        resultado.desconto_cupom_centavos = _aplicar_cupom(
            entrada, precificados, cupom, resultado.subtotal_centavos
        )
    if percentual_pagamento:
        base = resultado.subtotal_centavos - resultado.desconto_cupom_centavos
        resultado.desconto_pagamento_centavos = percentual_de(base, percentual_pagamento)
    return resultado
