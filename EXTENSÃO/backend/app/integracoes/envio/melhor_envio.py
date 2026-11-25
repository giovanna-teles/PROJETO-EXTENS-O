"""Etiquetas e rastreio no Melhor Envio (https://docs.melhorenvio.com.br) — RN-FRE-02.

Fluxo da API: carrinho (/me/cart) → compra com o saldo da conta (/me/shipment/checkout) →
geração (/me/shipment/generate) → impressão (/me/shipment/print) → rastreio
(/me/shipment/tracking). O custo da etiqueta é debitado do saldo da conta Melhor Envio.

Ativado quando existe MELHOR_ENVIO_TOKEN. Só gera etiqueta para pedidos cotados pelo
próprio Melhor Envio (código "me:<id do serviço>"); pedidos cotados pela tabela manual
seguem com rastreio informado à mão.

⚠️ Validar no sandbox assim que a conta existir (pendência P-05).
"""

import math
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.integracoes.envio.base import DadosEtiqueta, EtiquetaGerada, PessoaEnvio, Rastreio
from app.nucleo.erros import ServicoIndisponivelErro
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)

URLS = {
    "sandbox": "https://sandbox.melhorenvio.com.br/api/v2/me",
    "producao": "https://melhorenvio.com.br/api/v2/me",
}
TEMPO_LIMITE_SEGUNDOS = 15.0
PREFIXO = "me:"
STATUS = {
    "pending": "AGUARDANDO_POSTAGEM",
    "released": "AGUARDANDO_POSTAGEM",
    "paid": "AGUARDANDO_POSTAGEM",
    "generated": "AGUARDANDO_POSTAGEM",
    "printed": "AGUARDANDO_POSTAGEM",
    "posted": "POSTADO",
    "delivered": "ENTREGUE",
    "canceled": "CANCELADO",
    "undelivered": "POSTADO",
}


def _cm(milimetros: int) -> int:
    return max(1, math.ceil(milimetros / 10))


def _pessoa(p: PessoaEnvio) -> dict[str, Any]:
    dados: dict[str, Any] = {
        "name": p.nome, "phone": p.telefone, "email": p.email, "address": p.logradouro,
        "complement": p.complemento, "number": p.numero, "district": p.bairro,
        "city": p.cidade, "state_abbr": p.uf, "country_id": "BR", "postal_code": p.cep,
    }  # fmt: skip
    if p.eh_empresa:
        dados["company_document"] = p.documento
        dados["state_register"] = p.inscricao_estadual
    else:
        dados["document"] = p.documento
    return dados


def _centavos(valor: Any) -> int | None:
    try:
        return int((Decimal(str(valor)) * 100).to_integral_value())
    except (InvalidOperation, ValueError, TypeError):
        return None


def _data(valor: Any) -> datetime | None:
    if not valor:
        return None
    try:
        return datetime.fromisoformat(str(valor))
    except ValueError:
        return None


class EmissorEtiquetasMelhorEnvio:
    nome = "MELHOR_ENVIO"

    def __init__(
        self,
        token: str,
        ambiente: str,
        user_agent: str,
        cliente: httpx.AsyncClient | None = None,
    ) -> None:
        self._base = URLS[ambiente]
        self._user_agent = user_agent
        self._cabecalhos = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": user_agent,
        }
        self._cliente = cliente

    def atende(self, servico_codigo: str) -> bool:
        return servico_codigo.startswith(PREFIXO) and servico_codigo[len(PREFIXO) :].isdigit()

    async def _post(self, caminho: str, corpo: dict[str, Any]) -> Any:
        cliente = self._cliente or httpx.AsyncClient(timeout=TEMPO_LIMITE_SEGUNDOS)
        try:
            resposta = await cliente.post(
                f"{self._base}{caminho}", json=corpo, headers=self._cabecalhos
            )
            resposta.raise_for_status()
            return resposta.json()
        except (httpx.HTTPError, ValueError) as erro:
            logger.warning("melhor_envio_falhou", caminho=caminho, erro=type(erro).__name__)
            raise ServicoIndisponivelErro(
                "O Melhor Envio não respondeu como esperado. Tente novamente em instantes."
            ) from erro
        finally:
            if self._cliente is None:
                await cliente.aclose()

    async def gerar(self, dados: DadosEtiqueta) -> EtiquetaGerada:
        volume = dados.volume
        carrinho = await self._post(
            "/cart",
            {
                "service": int(dados.servico_codigo[len(PREFIXO) :]),
                "from": _pessoa(dados.remetente),
                "to": _pessoa(dados.destinatario),
                "products": [
                    {
                        "name": i.nome,
                        "quantity": i.quantidade,
                        "unitary_value": round(i.valor_unitario_centavos / 100, 2),
                    }
                    for i in dados.itens
                ],
                "volumes": [
                    {
                        "height": _cm(volume.altura_mm),
                        "width": _cm(volume.largura_mm),
                        "length": _cm(volume.comprimento_mm),
                        "weight": round(volume.peso_gramas / 1000, 3),
                    }
                ],
                "options": {
                    "insurance_value": round(dados.valor_declarado_centavos / 100, 2),
                    "receipt": False,
                    "own_hand": False,
                    "reverse": False,
                    "non_commercial": False,
                    "invoice": {"key": dados.chave_nfe},
                    "platform": self._user_agent,
                    "tags": [{"tag": dados.referencia}],
                },
            },
        )
        id_externo = str(carrinho.get("id") or "") if isinstance(carrinho, dict) else ""
        if not id_externo:
            raise ServicoIndisponivelErro("O Melhor Envio não devolveu o identificador do envio.")
        pedido = {"orders": [id_externo]}
        await self._post("/shipment/checkout", pedido)
        await self._post("/shipment/generate", pedido)
        impressao = await self._post("/shipment/print", {"mode": "private", **pedido})
        rastreio = await self.rastrear(id_externo)
        return EtiquetaGerada(
            provedor=self.nome,
            id_externo=id_externo,
            transportadora=dados.transportadora,
            servico=dados.servico_nome,
            codigo_rastreio=rastreio.codigo_rastreio,
            etiqueta_url=impressao.get("url") if isinstance(impressao, dict) else None,
            custo_centavos=_centavos(carrinho.get("price")),
        )

    async def rastrear(self, id_externo: str) -> Rastreio:
        resposta = await self._post("/shipment/tracking", {"orders": [id_externo]})
        dados = resposta.get(id_externo) if isinstance(resposta, dict) else None
        if not isinstance(dados, dict):
            return Rastreio(status="AGUARDANDO_POSTAGEM", codigo_rastreio=None, eventos=[])
        eventos = [
            {"data": dados[campo], "descricao": descricao}
            for campo, descricao in (
                ("paid_at", "Etiqueta paga"),
                ("generated_at", "Etiqueta gerada"),
                ("posted_at", "Objeto postado"),
                ("delivered_at", "Objeto entregue"),
                ("canceled_at", "Envio cancelado"),
            )
            if dados.get(campo)
        ]
        return Rastreio(
            status=STATUS.get(str(dados.get("status")), "AGUARDANDO_POSTAGEM"),
            codigo_rastreio=dados.get("tracking") or None,
            eventos=eventos,
            postado_em=_data(dados.get("posted_at")),
            entregue_em=_data(dados.get("delivered_at")),
        )
