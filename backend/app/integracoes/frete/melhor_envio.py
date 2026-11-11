"""Cotação de frete no Melhor Envio (https://docs.melhorenvio.com.br).

O Melhor Envio é um AGREGADOR: cota Correios (PAC, SEDEX) e transportadoras SEM contrato
próprio (RN-FRE-02). Ativado quando houver token (variável MELHOR_ENVIO_TOKEN) e o admin
escolher "Melhor Envio" nas Configurações.
"""

import math
from decimal import Decimal, InvalidOperation

import httpx

from app.integracoes.frete.base import CotacaoExterna, VolumeFrete
from app.nucleo.erros import ServicoIndisponivelErro
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)

URLS = {
    "sandbox": "https://sandbox.melhorenvio.com.br/api/v2/me/shipment/calculate",
    "producao": "https://melhorenvio.com.br/api/v2/me/shipment/calculate",
}
TEMPO_LIMITE_SEGUNDOS = 8.0


def _cm(milimetros: int) -> int:
    return max(1, math.ceil(milimetros / 10))


class CotadorMelhorEnvio:
    def __init__(
        self,
        token: str,
        ambiente: str,
        user_agent: str,
        cliente: httpx.AsyncClient | None = None,
    ) -> None:
        self._url = URLS[ambiente]
        self._cabecalhos = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": user_agent,
        }
        self._cliente = cliente

    async def cotar(
        self, cep_origem: str, cep_destino: str, volumes: list[VolumeFrete]
    ) -> list[CotacaoExterna]:
        corpo = {
            "from": {"postal_code": cep_origem},
            "to": {"postal_code": cep_destino},
            "products": [
                {
                    "id": str(v.produto_id),
                    "width": _cm(v.largura_mm),
                    "height": _cm(v.altura_mm),
                    "length": _cm(v.comprimento_mm),
                    "weight": round(v.peso_gramas / 1000, 3),
                    "insurance_value": round(v.valor_unitario_centavos / 100, 2),
                    "quantity": v.quantidade,
                }
                for v in volumes
            ],
        }
        cliente = self._cliente or httpx.AsyncClient(timeout=TEMPO_LIMITE_SEGUNDOS)
        try:
            resposta = await cliente.post(self._url, json=corpo, headers=self._cabecalhos)
            resposta.raise_for_status()
            servicos = resposta.json()
        except (httpx.HTTPError, ValueError) as erro:
            logger.warning("melhor_envio_indisponivel", erro=type(erro).__name__)
            raise ServicoIndisponivelErro("Não foi possível consultar o frete agora.") from erro
        finally:
            if self._cliente is None:
                await cliente.aclose()

        cotacoes = []
        for servico in servicos if isinstance(servicos, list) else []:
            if not isinstance(servico, dict) or servico.get("error"):
                continue  # serviço não atende este trecho/pacote
            try:
                preco = int((Decimal(str(servico["price"])) * 100).to_integral_value())
                cotacoes.append(
                    CotacaoExterna(
                        codigo=f"me:{servico['id']}",
                        servico=str(servico["name"]),
                        transportadora=str(servico.get("company", {}).get("name", "")),
                        preco_centavos=preco,
                        prazo_dias_uteis=int(servico.get("delivery_time") or 0),
                    )
                )
            except (KeyError, TypeError, ValueError, InvalidOperation):
                logger.warning("melhor_envio_servico_invalido")
        return cotacoes
