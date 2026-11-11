"""Regras puras do financeiro: recorrência mensal e custo médio ponderado (P-12)."""

from datetime import date

import pytest

from app.modulos.estoque.servico import custo_medio_ponderado
from app.modulos.financeiro.servico import somar_meses


@pytest.mark.parametrize(
    ("base", "meses", "dia", "esperado"),
    [
        (date(2026, 1, 31), 1, 31, date(2026, 2, 28)),  # fevereiro curto
        (date(2028, 1, 31), 1, 31, date(2028, 2, 29)),  # ano bissexto
        (date(2026, 2, 28), 1, 31, date(2026, 3, 31)),  # volta ao dia original
        (date(2026, 11, 10), 2, 10, date(2027, 1, 10)),  # vira o ano
        (date(2026, 5, 15), 12, 15, date(2027, 5, 15)),
    ],
)
def test_somar_meses_mantem_o_dia(base: date, meses: int, dia: int, esperado: date) -> None:
    assert somar_meses(base, meses, dia) == esperado


def test_custo_medio_ponderado() -> None:
    # 10 un. a R$ 20,00 + 30 un. a R$ 30,00 = R$ 27,50
    assert custo_medio_ponderado(10, 2000, 30, 3000) == 2750
    # Sem estoque (ou negativo por ajuste): vale o custo da compra
    assert custo_medio_ponderado(0, 2000, 5, 3333) == 3333
    assert custo_medio_ponderado(-2, 2000, 5, 3333) == 3333
    # Arredonda para o centavo mais próximo: (1×100 + 2×101) ÷ 3 = 100,67
    assert custo_medio_ponderado(1, 100, 2, 101) == 101
