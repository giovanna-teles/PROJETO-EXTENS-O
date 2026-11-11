"""Regras puras de pedidos: máquina de estados e assinatura do aviso do gateway."""

import pytest

from app.modulos.pedidos import servico
from app.modulos.pedidos.estados import TRANSICOES, TransicaoInvalidaErro, validar_transicao
from app.modulos.pedidos.modelos import StatusPedido as S
from app.nucleo.erros import DadosInvalidosErro


@pytest.mark.parametrize(
    ("atual", "novo"),
    [
        (S.AGUARDANDO_PAGAMENTO, S.PAGO),
        (S.AGUARDANDO_PAGAMENTO, S.CANCELADO),
        (S.PAGO, S.EM_SEPARACAO),
        (S.EM_SEPARACAO, S.ENVIADO),
        (S.ENVIADO, S.ENTREGUE),
        (S.ENTREGUE, S.DEVOLVIDO),
    ],
)
def test_transicoes_permitidas(atual: S, novo: S) -> None:
    validar_transicao(atual, novo)


@pytest.mark.parametrize(
    ("atual", "novo"),
    [
        (S.AGUARDANDO_PAGAMENTO, S.ENVIADO),
        (S.PAGO, S.AGUARDANDO_PAGAMENTO),
        (S.ENVIADO, S.CANCELADO),  # depois de enviado, só devolução
        (S.CANCELADO, S.PAGO),
        (S.DEVOLVIDO, S.ENTREGUE),
    ],
)
def test_transicoes_proibidas(atual: S, novo: S) -> None:
    with pytest.raises(TransicaoInvalidaErro):
        validar_transicao(atual, novo)


def test_estados_finais_nao_tem_saida() -> None:
    assert TRANSICOES[S.CANCELADO] == frozenset()
    assert TRANSICOES[S.DEVOLVIDO] == frozenset()
    assert set(TRANSICOES) == set(S)


def test_assinatura_hmac() -> None:
    corpo = b'{"a":1}'
    assinatura = servico.assinar(corpo, "segredo")
    assert len(assinatura) == 64
    assert assinatura != servico.assinar(corpo, "outro")
    assert assinatura != servico.assinar(b'{"a":2}', "segredo")


def test_validar_comprovante() -> None:
    from testes.fabricas import imagem_png  # noqa: PLC0415

    assert servico._validar_comprovante(b"%PDF-1.7 ...") == ".pdf"
    assert servico._validar_comprovante(imagem_png()) == ".png"
    with pytest.raises(DadosInvalidosErro):
        servico._validar_comprovante(b"GIF89a....")
