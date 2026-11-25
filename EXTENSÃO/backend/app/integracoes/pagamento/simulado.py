"""Gateway SIMULADO — somente desenvolvimento/testes (bloqueado em produção).

Gera um "Pix copia e cola" fictício. A aprovação acontece pelo endpoint de webhook (com
assinatura), exatamente como aconteceria com um gateway real.
"""

import uuid

from app.integracoes.pagamento.base import CobrancaCriada


class GatewaySimulado:
    nome = "SIMULADO"

    async def criar_cobranca_pix(
        self, referencia: str, valor_centavos: int, email_pagador: str
    ) -> CobrancaCriada:
        id_externo = f"sim_{uuid.uuid4().hex}"
        codigo = f"00020126SIMULADO-{referencia}-{valor_centavos}-NAO-PAGAR"
        return CobrancaCriada(provedor=self.nome, id_externo=id_externo, pix_copia_e_cola=codigo)

    async def estornar(self, id_pagamento: str, valor_centavos: int) -> str:
        return f"sim_estorno_{uuid.uuid4().hex}"
