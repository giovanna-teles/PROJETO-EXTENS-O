"""Motor de preços (RN-DES-01..06) — casos T-DES-01/02 do plano de testes."""

import pytest

from app.modulos.descontos.precificacao import (
    CupomNaoAplicavelErro,
    CupomParaPrecificar,
    EscopoCupom,
    ItemParaPrecificar,
    TipoCupom,
    melhor_faixa,
    percentual_de,
    precificar,
)


def item(
    produto_id: int = 1, quantidade: int = 1, preco: int = 10000, categoria: int = 1,
    faixas: tuple[tuple[int, int], ...] = (),
) -> ItemParaPrecificar:  # fmt: skip
    return ItemParaPrecificar(produto_id, categoria, quantidade, preco, faixas)


def test_arredondamento_meio_centavo_para_cima() -> None:
    assert percentual_de(1005, 10) == 101  # 100,5 -> 101
    assert percentual_de(1004, 10) == 100
    assert percentual_de(0, 50) == 0


def test_melhor_faixa_atingida() -> None:
    faixas = ((5, 3), (10, 5), (50, 10))
    assert melhor_faixa(4, faixas) == 0
    assert melhor_faixa(10, faixas) == 5
    assert melhor_faixa(99, faixas) == 10


def test_sem_descontos() -> None:
    resultado = precificar([item(quantidade=3)], frete_centavos=1500)
    assert resultado.subtotal_bruto_centavos == 30000
    assert resultado.subtotal_centavos == 30000
    assert resultado.total_centavos == 31500


def test_desconto_por_quantidade() -> None:
    resultado = precificar([item(quantidade=10, preco=999, faixas=((10, 5),))])
    unico = resultado.itens[0]
    assert unico.percentual_desconto_quantidade == 5
    assert unico.preco_unitario_com_desconto_centavos == 949  # 999 - 49,95 -> 949
    assert resultado.desconto_quantidade_centavos == 500
    assert resultado.subtotal_centavos == 9490


def test_ordem_quantidade_depois_cupom_depois_pagamento_depois_frete() -> None:
    """RN-DES-06 / T-DES-01."""
    resultado = precificar(
        [item(quantidade=10, preco=1000, faixas=((10, 10),))],  # 10 x 9,00 = 90,00
        CupomParaPrecificar(TipoCupom.PERCENTUAL, 10),  # -9,00 -> 81,00
        percentual_pagamento=5,  # -4,05 -> 76,95
        frete_centavos=2000,
    )
    assert resultado.subtotal_centavos == 9000
    assert resultado.desconto_cupom_centavos == 900
    assert resultado.desconto_pagamento_centavos == 405
    assert resultado.valor_produtos_centavos == 7695
    assert resultado.total_centavos == 9695


def test_cupom_valor_fixo_por_escopo_e_rateio() -> None:
    itens = [item(1, 1, 6000, categoria=1), item(2, 1, 4000, categoria=1), item(3, 1, 5000, 2)]
    cupom = CupomParaPrecificar(TipoCupom.VALOR_FIXO, 1000, EscopoCupom.CATEGORIAS, frozenset({1}))
    resultado = precificar(itens, cupom)
    assert resultado.desconto_cupom_centavos == 1000
    # Rateado só entre os itens da categoria 1, proporcional ao valor (60/40).
    assert [i.desconto_cupom_centavos for i in resultado.itens] == [600, 400, 0]
    assert sum(i.total_centavos for i in resultado.itens) == 14000


def test_cupom_nao_deixa_item_abaixo_de_um_centavo() -> None:
    resultado = precificar(
        [item(quantidade=2, preco=100)], CupomParaPrecificar(TipoCupom.VALOR_FIXO, 99999)
    )
    assert resultado.desconto_cupom_centavos == 198  # 200 - 2 unidades x 1 centavo
    assert resultado.valor_produtos_centavos == 2


@pytest.mark.parametrize(
    ("cupom", "mensagem"),
    [
        (
            CupomParaPrecificar(TipoCupom.PERCENTUAL, 10, valor_minimo_pedido_centavos=20000),
            "mínimo",
        ),
        (
            CupomParaPrecificar(TipoCupom.PERCENTUAL, 10, EscopoCupom.PRODUTOS, frozenset({99})),
            "não vale",
        ),
    ],
)
def test_cupom_nao_aplicavel(cupom: CupomParaPrecificar, mensagem: str) -> None:
    """T-DES-02: valor mínimo e escopo."""
    with pytest.raises(CupomNaoAplicavelErro, match=mensagem):
        precificar([item(quantidade=1, preco=10000)], cupom)


def test_itens_com_quantidade_zero_sao_ignorados() -> None:
    resultado = precificar([item(1, 0), item(2, 2, 500)])
    assert [i.produto_id for i in resultado.itens] == [2]
    assert resultado.subtotal_centavos == 1000
