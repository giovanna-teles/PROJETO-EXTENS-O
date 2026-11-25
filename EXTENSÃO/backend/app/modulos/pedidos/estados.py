"""Máquina de estados do pedido (RN-PED-01) — confirmada pela PO.

AGUARDANDO_PAGAMENTO ──► PAGO ──► EM_SEPARACAO ──► ENVIADO ──► ENTREGUE
        │                  │            │                         │
        ▼                  ▼            ▼                         ▼
    CANCELADO ◄────────────┴────────────┘                     DEVOLVIDO
"""

from app.modulos.pedidos.modelos import StatusPedido as S
from app.nucleo.erros import RegraNegocioErro

TRANSICOES: dict[S, frozenset[S]] = {
    S.AGUARDANDO_PAGAMENTO: frozenset({S.PAGO, S.CANCELADO}),
    S.PAGO: frozenset({S.EM_SEPARACAO, S.CANCELADO}),
    S.EM_SEPARACAO: frozenset({S.ENVIADO, S.CANCELADO}),
    S.ENVIADO: frozenset({S.ENTREGUE}),
    S.ENTREGUE: frozenset({S.DEVOLVIDO}),
    S.CANCELADO: frozenset(),
    S.DEVOLVIDO: frozenset(),
}

NOMES = {
    S.AGUARDANDO_PAGAMENTO: "Aguardando pagamento",
    S.PAGO: "Pago",
    S.EM_SEPARACAO: "Em separação",
    S.ENVIADO: "Enviado",
    S.ENTREGUE: "Entregue",
    S.CANCELADO: "Cancelado",
    S.DEVOLVIDO: "Devolvido",
}


class TransicaoInvalidaErro(RegraNegocioErro):
    codigo = "TRANSICAO_INVALIDA"


def validar_transicao(atual: str, novo: str) -> None:
    if S(novo) not in TRANSICOES[S(atual)]:
        raise TransicaoInvalidaErro(
            f"Não é possível mudar o pedido de “{NOMES[S(atual)]}” para “{NOMES[S(novo)]}”."
        )
