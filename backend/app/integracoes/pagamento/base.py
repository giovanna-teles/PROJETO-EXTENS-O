from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CobrancaCriada:
    provedor: str
    id_externo: str
    pix_copia_e_cola: str | None = None


class GatewayPagamento(Protocol):
    nome: str

    async def criar_cobranca_pix(
        self, referencia: str, valor_centavos: int, email_pagador: str
    ) -> CobrancaCriada: ...
