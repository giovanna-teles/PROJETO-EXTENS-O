"""Tarefas automáticas do financeiro (rodam no laço de `pedidos.tarefas`).

- Recorrências: mantém 3 ocorrências mensais à frente (decisão da PO).
- Vendas pagas sem lançamento (ex.: pagas antes da Etapa 8) ganham o lançamento.
- EM-13: resumo diário das contas a pagar, uma vez por dia a partir das 7 h (Brasília).
"""

from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.datas import FUSO_BRASILIA
from app.modulos.configuracoes.servico import obter_configuracoes_financeiro
from app.modulos.financeiro import servico
from app.modulos.notificacoes import eventos
from app.modulos.sistema.modelos import Sequencia
from app.nucleo.banco import agora_utc

HORA_RESUMO = 7


async def _reivindicar_resumo_do_dia(db: AsyncSession, nome: str) -> bool:
    """Grava um marcador único do dia: só um processo envia o resumo (sem duplicar)."""
    try:
        async with db.begin_nested():
            db.add(Sequencia(nome=nome, ultimo_valor=1))
    except IntegrityError:
        return False
    return True


async def enviar_resumo_diario(db: AsyncSession, agora: datetime | None = None) -> bool:
    local = (agora or agora_utc()).astimezone(FUSO_BRASILIA)
    config = await obter_configuracoes_financeiro(db)
    if not config.resumo_diario_ativo or local.hour < HORA_RESUMO:
        return False
    hoje = local.date()
    if not await _reivindicar_resumo_do_dia(db, f"resumo_contas_{hoje.isoformat()}"):
        await db.rollback()  # não deixa transação de escrita aberta (trava o SQLite)
        return False
    contas = await servico.contas_vencendo(db, config.dias_alerta_contas)
    await eventos.contas_a_pagar_vencendo(db, contas, hoje, config.dias_alerta_contas)
    await db.commit()
    return bool(contas)


async def executar(db: AsyncSession) -> None:
    await servico.manter_recorrencias(db)
    await servico.sincronizar_vendas(db)
    await enviar_resumo_diario(db)
