"""Tarefas automáticas em segundo plano (sem serviço extra: roda dentro da própria API).

Hoje: cancelar pedidos com prazo de pagamento vencido (RN-EST-05) e atualizar rastreios do
Melhor Envio (a cada 2 h por pedido). Com vários processos
(`--workers 4`), cada um roda o laço; a "reivindicação" condicional em `expirar_pedidos`
garante que um pedido seja cancelado uma única vez.
"""

import asyncio
import contextlib
from collections.abc import AsyncIterator

from app.modulos.financeiro import tarefas as tarefas_financeiro
from app.modulos.notificacoes.fila import processar_fila
from app.modulos.pedidos.servico import expirar_pedidos
from app.modulos.posvenda.envios import atualizar_rastreios_pendentes
from app.nucleo.banco import obter_fabrica_sessoes
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)


async def executar_uma_vez() -> int:
    """Expira pedidos não pagos e consulta rastreios no Melhor Envio (RN-PED-05)."""
    async with obter_fabrica_sessoes()() as db:
        expirados = await expirar_pedidos(db)
        await atualizar_rastreios_pendentes(db)
        await tarefas_financeiro.executar(db)  # Etapa 8
    await processar_fila()  # e-mails pendentes e novas tentativas (Etapa 7)
    return expirados


async def _laco(intervalo_segundos: int) -> None:
    while True:
        try:
            await executar_uma_vez()
        except Exception:  # a tarefa nunca pode morrer por um erro pontual
            logger.exception("tarefa_expiracao_falhou")
        await asyncio.sleep(intervalo_segundos)


@contextlib.asynccontextmanager
async def tarefas_em_segundo_plano(intervalo_segundos: int) -> AsyncIterator[None]:
    if intervalo_segundos <= 0:  # 0 desliga (usado nos testes)
        yield
        return
    tarefa = asyncio.create_task(_laco(intervalo_segundos))
    try:
        yield
    finally:
        tarefa.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await tarefa
