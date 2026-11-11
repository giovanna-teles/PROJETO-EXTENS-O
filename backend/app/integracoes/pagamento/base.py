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

    async def estornar(self, id_pagamento: str, valor_centavos: int) -> str:
        """Devolve o valor ao pagador (RN-DEV-04). Retorna o identificador do estorno."""
        ...
