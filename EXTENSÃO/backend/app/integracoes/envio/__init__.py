"""Emissores de etiqueta e rastreio (ADR-06, RN-FRE-02).

Ordem: Melhor Envio (quando há MELHOR_ENVIO_TOKEN) → simulado (só fora da produção, com
ETIQUETAS_SIMULADAS=true) → nenhum (o admin compra a etiqueta fora e informa o rastreio).
"""

from app.integracoes.envio.base import (
    DadosEtiqueta,
    EmissorEtiquetas,
    EtiquetaGerada,
    ItemEnvio,
    PessoaEnvio,
    Rastreio,
    VolumeEnvio,
)
from app.integracoes.envio.melhor_envio import EmissorEtiquetasMelhorEnvio
from app.integracoes.envio.simulado import EmissorEtiquetasSimulado
from app.nucleo.config import obter_configuracoes


def obter_emissor_etiquetas() -> EmissorEtiquetas | None:
    config = obter_configuracoes()
    if config.melhor_envio_token:
        return EmissorEtiquetasMelhorEnvio(
            config.melhor_envio_token, config.melhor_envio_ambiente, config.melhor_envio_user_agent
        )
    if config.etiquetas_simuladas and not config.eh_producao:
        return EmissorEtiquetasSimulado()
    return None


__all__ = [
    "DadosEtiqueta",
    "EmissorEtiquetas",
    "EtiquetaGerada",
    "ItemEnvio",
    "PessoaEnvio",
    "Rastreio",
    "VolumeEnvio",
    "obter_emissor_etiquetas",
]
