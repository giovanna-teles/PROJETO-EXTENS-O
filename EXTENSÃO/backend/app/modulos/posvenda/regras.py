"""Regras puras do pós-venda (sem banco) — fáceis de testar isoladamente.

RN-DEV-01/06 (prazos do CDC), RN-NFE-03 (prazo de cancelamento), RN-DEV-02 (valor do estorno)
e as decisões da PO de 11/11/2026: devolução parcial por item/quantidade e mesma política
para PF e PJ (P-04).
"""

from datetime import date, datetime, timedelta
from fractions import Fraction

from app.compartilhado.datas import data_local
from app.modulos.pedidos.modelos import Pedido
from app.modulos.posvenda.modelos import (
    NotaFiscal,
    StatusDevolucao,
    StatusNotaFiscal,
    TipoDevolucao,
    TipoNotaFiscal,
)
from app.nucleo.erros import RegraNegocioErro

PRAZO_ARREPENDIMENTO_DIAS = 7  # CDC art. 49 — dias corridos a partir do recebimento
PRAZO_DEFEITO_DIAS = 90  # CDC art. 26, II — bem durável
PRAZO_CANCELAMENTO_NFE = timedelta(hours=24)  # RN-NFE-03 (regra geral da SEFAZ)


class PrazoDevolucaoErro(RegraNegocioErro):
    codigo = "PRAZO_DEVOLUCAO_ENCERRADO"


def prazo_arrependimento(entregue_em: datetime) -> date:
    """Último dia (inclusive) para desistir da compra."""
    return data_local(entregue_em) + timedelta(days=PRAZO_ARREPENDIMENTO_DIAS)


def validar_prazo(
    tipo: TipoDevolucao, entregue_em: datetime, hoje: date, data_constatacao: date | None
) -> None:
    recebido = data_local(entregue_em)
    if tipo == TipoDevolucao.ARREPENDIMENTO:
        limite = prazo_arrependimento(entregue_em)
        if hoje > limite:
            raise PrazoDevolucaoErro(
                f"O prazo de arrependimento (7 dias do recebimento) terminou em "
                f"{limite:%d/%m/%Y}. Se o produto tem defeito, escolha “Defeito”."
            )
        return
    # Defeito: 90 dias contados da entrega (aparente) ou da descoberta (oculto) — art. 26 §3º.
    if data_constatacao is None:
        raise RegraNegocioErro(
            "Informe a data em que percebeu o defeito.", codigo="DATA_CONSTATACAO_OBRIGATORIA"
        )
    if not recebido <= data_constatacao <= hoje:
        raise RegraNegocioErro(
            "A data em que percebeu o defeito deve estar entre o recebimento e hoje.",
            codigo="DATA_CONSTATACAO_INVALIDA",
        )
    if hoje > data_constatacao + timedelta(days=PRAZO_DEFEITO_DIAS):
        raise PrazoDevolucaoErro(
            "O prazo para reclamar do defeito (90 dias da constatação) terminou."
        )


def nfe_cancelavel_ate(autorizada_em: datetime) -> datetime:
    return autorizada_em + PRAZO_CANCELAMENTO_NFE


def nota_saida_autorizada(pedido: Pedido) -> NotaFiscal | None:
    for nota in reversed(pedido.notas_fiscais):
        if nota.tipo == TipoNotaFiscal.SAIDA and nota.status == StatusNotaFiscal.AUTORIZADA:
            return nota
    return None


def quantidades_devolviveis(pedido: Pedido) -> dict[int, int]:
    """Por item do pedido: comprado − já incluído em devoluções não recusadas."""
    em_devolucao: dict[int, int] = {}
    for devolucao in pedido.devolucoes:
        if devolucao.status == StatusDevolucao.RECUSADA:
            continue
        for item in devolucao.itens:
            em_devolucao[item.item_pedido_id] = (
                em_devolucao.get(item.item_pedido_id, 0) + item.quantidade
            )
    return {item.id: item.quantidade - em_devolucao.get(item.id, 0) for item in pedido.itens}


def valor_maximo_estorno(pedido: Pedido) -> int:
    """Nunca devolve mais do que o cliente pagou: desconta os estornos já abertos e os valores
    reservados por devoluções aprovadas que ainda aguardam o produto chegar."""
    comprometido = sum(e.valor_centavos for e in pedido.estornos) + sum(
        d.valor_estorno_centavos or 0
        for d in pedido.devolucoes
        if d.status == StatusDevolucao.APROVADA
    )
    return max(0, pedido.total_centavos - comprometido)


def valor_sugerido(pedido: Pedido, itens: dict[int, int], *, ja_registrada: bool = False) -> int:
    """Valor proposto para o estorno de uma devolução (o admin pode ajustar ao aprovar).

    - Itens: a parte do valor PAGO pelos produtos (já com cupom e desconto do Pix),
      proporcional às unidades devolvidas.
    - Se esta devolução completa a devolução de TODOS os itens, devolve o saldo restante
      do pedido — o que inclui o frete de ida (RN-DEV-02) e acerta centavos de arredondamento.

    `ja_registrada`: a devolução já está gravada (logo, já descontada das devolvíveis).
    """
    restante = valor_maximo_estorno(pedido)
    devolviveis = quantidades_devolviveis(pedido)
    descontar = {} if ja_registrada else itens
    if all(devolviveis[i] - descontar.get(i, 0) <= 0 for i in devolviveis):
        return restante
    base = sum(item.total_centavos for item in pedido.itens)
    if base <= 0:
        return 0
    pago_produtos = pedido.total_centavos - pedido.frete_centavos
    devolvido = sum(
        (Fraction(item.total_centavos * itens.get(item.id, 0), item.quantidade)
         for item in pedido.itens),
        Fraction(0),
    )  # fmt: skip
    return min(restante, round(pago_produtos * devolvido / base))
