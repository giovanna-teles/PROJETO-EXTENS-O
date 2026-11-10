"""Consulta de CEP no ViaCEP (serviço público e gratuito: https://viacep.com.br).

Resultados ficam em cache em memória — CEPs praticamente não mudam e isso reduz a
dependência do serviço externo.
"""

import httpx

from app.integracoes.cep.base import EnderecoCep
from app.nucleo.erros import ServicoIndisponivelErro
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)

URL_VIACEP = "https://viacep.com.br/ws/{cep}/json/"
TEMPO_LIMITE_SEGUNDOS = 4.0
TAMANHO_MAXIMO_CACHE = 5_000


class ConsultorViaCep:
    def __init__(self, cliente: httpx.AsyncClient | None = None) -> None:
        self._cliente = cliente
        self._cache: dict[str, EnderecoCep | None] = {}

    async def consultar(self, cep: str) -> EnderecoCep | None:
        if cep in self._cache:
            return self._cache[cep]
        try:
            resposta = await self._obter_cliente().get(URL_VIACEP.format(cep=cep))
            resposta.raise_for_status()
            dados = resposta.json()
        except (httpx.HTTPError, ValueError) as erro:
            logger.warning("viacep_indisponivel", erro=type(erro).__name__)
            raise ServicoIndisponivelErro(
                "Não foi possível consultar o CEP agora. Preencha o endereço manualmente."
            ) from erro

        endereco = None
        if not dados.get("erro"):
            endereco = EnderecoCep(
                cep=cep,
                logradouro=dados.get("logradouro", ""),
                bairro=dados.get("bairro", ""),
                cidade=dados.get("localidade", ""),
                uf=dados.get("uf", ""),
                codigo_ibge=dados.get("ibge") or None,
            )
        if len(self._cache) < TAMANHO_MAXIMO_CACHE:
            self._cache[cep] = endereco
        return endereco

    def _obter_cliente(self) -> httpx.AsyncClient:
        if self._cliente is None:
            self._cliente = httpx.AsyncClient(timeout=TEMPO_LIMITE_SEGUNDOS)
        return self._cliente
