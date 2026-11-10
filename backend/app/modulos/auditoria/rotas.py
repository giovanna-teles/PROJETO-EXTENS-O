"""Consulta da auditoria pelo administrador (RF-ADM-21): /api/v1/admin/auditoria"""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.compartilhado.esquemas import EsquemaSaida, Pagina, ParametrosPaginacao, obter_paginacao
from app.modulos.auditoria import servico
from app.modulos.autenticacao.dependencias import AdminLogado
from app.nucleo.banco import BancoDados

roteador = APIRouter(prefix="/admin/auditoria", tags=["Admin — Auditoria"])


class RegistroAuditoria(EsquemaSaida):
    id: int
    usuario_id: int | None
    acao: str
    entidade: str | None
    entidade_id: str | None
    dados_antes: dict[str, Any] | None
    dados_depois: dict[str, Any] | None
    ip: str | None
    id_correlacao: str | None
    criado_em: datetime


@roteador.get("", summary="Lista registros de auditoria (mais recentes primeiro)")
async def listar(
    _admin: AdminLogado,
    db: BancoDados,
    paginacao: Annotated[ParametrosPaginacao, Depends(obter_paginacao)],
    acao: Annotated[str | None, Query(max_length=60)] = None,
    usuario_id: int | None = None,
    desde: datetime | None = None,
    ate: datetime | None = None,
) -> Pagina[RegistroAuditoria]:
    registros, total = await servico.listar(
        db, paginacao, acao=acao, usuario_id=usuario_id, desde=desde, ate=ate
    )
    return Pagina[RegistroAuditoria].montar(
        [RegistroAuditoria.model_validate(r) for r in registros],
        total,
        paginacao.pagina,
        paginacao.tamanho,
    )


@roteador.get("/acoes", summary="Ações disponíveis para filtro")
async def listar_acoes(_admin: AdminLogado, db: BancoDados) -> list[str]:
    return await servico.listar_acoes(db)
