"""Emissores de NF-e (ADR-06, RN-NFE-02).

Hoje: SIMULADO (desenvolvimento/testes) e anexação manual do XML emitido fora do sistema.
O provedor real (Focus NFe, NFE.io, PlugNotas…) será implementado aqui quando a PO definir
o fornecedor e o contador validar os dados fiscais (pendência P-07).
"""

from app.integracoes.nfe.base import (
    DadosEmissaoNfe,
    DestinatarioNfe,
    EmissorNfe,
    EmitenteNfe,
    ItemNfe,
    NfeEmitida,
)
from app.integracoes.nfe.simulado import EmissorNfeSimulado
from app.nucleo.config import obter_configuracoes


def obter_emissor_nfe() -> EmissorNfe | None:
    config = obter_configuracoes()
    if config.provedor_nfe == "simulado" and not config.eh_producao:
        return EmissorNfeSimulado()
    return None


__all__ = [
    "DadosEmissaoNfe",
    "DestinatarioNfe",
    "EmissorNfe",
    "EmitenteNfe",
    "ItemNfe",
    "NfeEmitida",
    "obter_emissor_nfe",
]
