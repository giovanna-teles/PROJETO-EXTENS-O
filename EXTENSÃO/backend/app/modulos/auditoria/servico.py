"""Registro e consulta da trilha de auditoria.

`registrar` NÃO faz commit: o registro entra na mesma transação da ação auditada
(se a ação falhar, a auditoria dela também não é gravada — e vice-versa).
"""

from datetime import datetime
from typing import Any

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.esquemas import ParametrosPaginacao
from app.compartilhado.mascaramento import mascarar_dados
from app.modulos.auditoria.modelos import LogAuditoria


async def registrar(
    db: AsyncSession,
    *,
    acao: str,
    usuario_id: int | None = None,
    entidade: str | None = None,
    entidade_id: int | str | None = None,
    antes: dict[str, Any] | None = None,
    depois: dict[str, Any] | None = None,
    ip: str | None = None,
) -> None:
    """Adiciona um registro de auditoria com dados pessoais mascarados (doc 05 §4)."""
    id_correlacao = structlog.contextvars.get_contextvars().get("id_correlacao")
    db.add(
        LogAuditoria(
            usuario_id=usuario_id,
            acao=acao,
            entidade=entidade,
            entidade_id=str(entidade_id) if entidade_id is not None else None,
            dados_antes=mascarar_dados(antes) if antes else None,
            dados_depois=mascarar_dados(depois) if depois else None,
            ip=ip,
            id_correlacao=str(id_correlacao) if id_correlacao else None,
        )
    )


async def listar(
    db: AsyncSession,
    paginacao: ParametrosPaginacao,
    *,
    acao: str | None = None,
    usuario_id: int | None = None,
    desde: datetime | None = None,
    ate: datetime | None = None,
) -> tuple[list[LogAuditoria], int]:
    filtros = []
    if acao:
        filtros.append(LogAuditoria.acao == acao)
    if usuario_id is not None:
        filtros.append(LogAuditoria.usuario_id == usuario_id)
    if desde:
        filtros.append(LogAuditoria.criado_em >= desde)
    if ate:
        filtros.append(LogAuditoria.criado_em <= ate)

    total = await db.scalar(select(func.count(LogAuditoria.id)).where(*filtros)) or 0
    registros = await db.scalars(
        select(LogAuditoria)
        .where(*filtros)
        .order_by(LogAuditoria.id.desc())
        .offset(paginacao.deslocamento)
        .limit(paginacao.tamanho)
    )
    return list(registros), total


async def listar_acoes(db: AsyncSession) -> list[str]:
    """Ações já registradas (para o filtro da tela de auditoria)."""
    return list(await db.scalars(select(LogAuditoria.acao).distinct().order_by(LogAuditoria.acao)))
