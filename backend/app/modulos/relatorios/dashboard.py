"""Dashboard do administrador (RF-ADM-02): números do dia/mês, pendências e faturamento.

Mesma definição de venda dos relatórios: pedido pago, sem teste e não cancelado.
"""

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.datas import FUSO_BRASILIA, data_local, hoje_local
from app.modulos.estoque.servico import produtos_abaixo_do_minimo
from app.modulos.financeiro.modelos import Lancamento, StatusLancamento, TipoLancamento
from app.modulos.notificacoes.fila import contar_falhas
from app.modulos.pedidos.modelos import Pagamento, Pedido, StatusPagamento, StatusPedido
from app.modulos.posvenda.devolucoes import contar_pendencias

DIAS_CONTAS = 7
STATUS_EM_ANDAMENTO = (
    StatusPedido.AGUARDANDO_PAGAMENTO, StatusPedido.PAGO, StatusPedido.EM_SEPARACAO,
    StatusPedido.ENVIADO,
)  # fmt: skip


def _inicio(dia: date) -> datetime:
    return datetime.combine(dia, time.min, FUSO_BRASILIA)


def _venda() -> list[Any]:
    return [
        Pedido.pago_em.is_not(None), Pedido.eh_teste.is_(False),
        Pedido.status != StatusPedido.CANCELADO,
    ]  # fmt: skip


async def _totais(db: AsyncSession, de: date, ate: date) -> dict[str, int]:
    quantidade, valor = (
        await db.execute(
            select(func.count(Pedido.id), func.coalesce(func.sum(Pedido.total_centavos), 0)).where(
                *_venda(), Pedido.pago_em >= _inicio(de), Pedido.pago_em < _inicio(ate)
            )
        )
    ).one()
    return {
        "pedidos": int(quantidade),
        "faturamento_centavos": int(valor),
        "ticket_medio_centavos": round(int(valor) / int(quantidade)) if quantidade else 0,
    }


def _mes_anterior(dia: date, meses: int) -> date:
    total = dia.year * 12 + dia.month - 1 - meses
    return date(total // 12, total % 12 + 1, 1)


async def montar(db: AsyncSession) -> dict[str, Any]:
    hoje = hoje_local()
    inicio_mes = hoje.replace(day=1)
    amanha = hoje + timedelta(days=1)

    por_status = dict(
        (await db.execute(
            select(Pedido.status, func.count(Pedido.id))
            .where(Pedido.eh_teste.is_(False), Pedido.status.in_(STATUS_EM_ANDAMENTO))
            .group_by(Pedido.status)
        )).all()
    )  # fmt: skip
    em_analise = await db.scalar(
        select(func.count(func.distinct(Pagamento.pedido_id))).where(
            Pagamento.status == StatusPagamento.EM_ANALISE
        )
    )

    # Faturamento: últimos 12 meses (mês a mês) e últimos 30 dias (dia a dia).
    inicio_12 = _mes_anterior(hoje, 11)
    inicio_30 = hoje - timedelta(days=29)
    vendas = await db.execute(
        select(Pedido.pago_em, Pedido.total_centavos).where(
            *_venda(), Pedido.pago_em >= _inicio(min(inicio_12, inicio_30))
        )
    )
    por_mes: dict[str, int] = defaultdict(int)
    por_dia: dict[str, int] = defaultdict(int)
    for pago_em, total in vendas:
        if pago_em is None:  # pragma: no cover — filtrado na consulta
            continue
        dia = data_local(pago_em)
        if dia >= inicio_12:
            por_mes[f"{dia:%Y-%m}"] += total
        if dia >= inicio_30:
            por_dia[dia.isoformat()] += total
    meses = [_mes_anterior(hoje, n) for n in range(11, -1, -1)]
    dias = [inicio_30 + timedelta(days=n) for n in range(30)]

    limite_contas = hoje + timedelta(days=DIAS_CONTAS)

    async def soma_contas(tipo: TipoLancamento, *condicoes: Any) -> dict[str, int]:
        quantidade, valor = (
            await db.execute(
                select(func.count(Lancamento.id),
                       func.coalesce(func.sum(Lancamento.valor_centavos), 0))
                .where(Lancamento.tipo == tipo, Lancamento.status == StatusLancamento.ABERTA,
                       *condicoes)
            )
        ).one()  # fmt: skip
        return {"quantidade": int(quantidade), "valor_centavos": int(valor)}

    estoque_baixo = await produtos_abaixo_do_minimo(db, limite=500)
    posvenda = await contar_pendencias(db)
    return {
        "hoje": await _totais(db, hoje, amanha),
        "mes": await _totais(db, inicio_mes, amanha),
        "pedidos_por_status": [
            {"status": s.value, "quantidade": int(por_status.get(s, 0))}
            for s in STATUS_EM_ANDAMENTO
        ],
        "pagamentos_em_analise": int(em_analise or 0),
        "estoque_baixo": len(estoque_baixo),
        "contas_pagar_vencidas": await soma_contas(
            TipoLancamento.PAGAR, Lancamento.vencimento_em < hoje
        ),
        "contas_pagar_proximos_dias": await soma_contas(
            TipoLancamento.PAGAR,
            Lancamento.vencimento_em >= hoje,
            Lancamento.vencimento_em <= limite_contas,
        ),
        "contas_receber_vencidas": await soma_contas(
            TipoLancamento.RECEBER, Lancamento.vencimento_em < hoje
        ),
        "dias_contas": DIAS_CONTAS,
        "devolucoes_solicitadas": posvenda["devolucoes_solicitadas"],
        "estornos_pendentes": posvenda["estornos_pendentes"],
        "emails_com_falha": await contar_falhas(db),
        "faturamento_mensal": [
            {"periodo": f"{m:%Y-%m}", "valor_centavos": por_mes.get(f"{m:%Y-%m}", 0)} for m in meses
        ],
        "faturamento_diario": [
            {"periodo": d.isoformat(), "valor_centavos": por_dia.get(d.isoformat(), 0)}
            for d in dias
        ],
    }
