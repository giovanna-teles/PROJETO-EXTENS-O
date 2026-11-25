"""Backups pela tela do administrador (RF-ADM-23): listar e gerar agora."""

from datetime import datetime

import anyio
from fastapi import APIRouter, status

from app.compartilhado.esquemas import EsquemaSaida
from app.modulos.auditoria import servico as auditoria
from app.modulos.autenticacao.dependencias import AdminLogado
from app.modulos.backup import servico
from app.nucleo.banco import BancoDados
from app.nucleo.config import obter_configuracoes
from app.nucleo.limitador import limitador
from app.nucleo.requisicao import Contexto

roteador = APIRouter(prefix="/admin/backups", tags=["Admin — Backup"])


class BackupSaida(EsquemaSaida):
    nome: str
    tamanho_bytes: int
    criado_em: datetime


class SituacaoBackups(EsquemaSaida):
    pasta: str
    retencao_dias: int
    automatico: bool
    backups: list[BackupSaida]


@roteador.get("", summary="Backups existentes")
async def listar(_admin: AdminLogado) -> SituacaoBackups:
    config = obter_configuracoes()
    backups = await anyio.to_thread.run_sync(servico.listar_backups, config)
    return SituacaoBackups(
        pasta=str(config.pasta_backups),
        retencao_dias=config.retencao_backups_dias,
        automatico=config.backup_automatico,
        backups=[BackupSaida(**b.__dict__) for b in backups],
    )


@roteador.post("", status_code=status.HTTP_201_CREATED, summary="Gera um backup agora")
async def gerar(admin: AdminLogado, db: BancoDados, ctx: Contexto) -> BackupSaida:
    limitador.registrar(f"backup:{admin.usuario.id}", 3)
    config = obter_configuracoes()
    info = await anyio.to_thread.run_sync(servico.fazer_backup, config)
    await anyio.to_thread.run_sync(servico.remover_antigos, config)
    await auditoria.registrar(
        db, acao="BACKUP_GERADO", usuario_id=admin.usuario.id, entidade="backups",
        entidade_id=info.nome, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return BackupSaida(**info.__dict__)
