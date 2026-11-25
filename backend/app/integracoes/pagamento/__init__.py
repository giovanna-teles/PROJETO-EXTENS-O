"""Gateways de pagamento (ADR-06).

Hoje só existe o gateway SIMULADO (desenvolvimento e testes). O gateway real será
implementado aqui quando a PO escolher o fornecedor (pendência P-06) — o restante do sistema
já conversa com a interface `GatewayPagamento`.
"""

from app.integracoes.pagamento.base import CobrancaCriada, GatewayPagamento
from app.integracoes.pagamento.simulado import GatewaySimulado
from app.nucleo.config import obter_configuracoes


def obter_gateway() -> GatewayPagamento | None:
    config = obter_configuracoes()
    if config.gateway_pagamento == "simulado" and not config.eh_producao:
        return GatewaySimulado()
    return None


__all__ = ["CobrancaCriada", "GatewayPagamento", "obter_gateway"]
