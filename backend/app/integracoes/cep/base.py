from typing import Protocol

from pydantic import BaseModel


class EnderecoCep(BaseModel):
    cep: str
    logradouro: str
    bairro: str
    cidade: str
    uf: str
    codigo_ibge: str | None = None


class ConsultorCep(Protocol):
    async def consultar(self, cep: str) -> EnderecoCep | None:
        """Retorna o endereço, None se o CEP não existe, ou lança ServicoIndisponivelErro."""
        ...
