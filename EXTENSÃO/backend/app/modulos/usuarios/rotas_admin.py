"""Gestão de clientes pelo administrador (RF-ADM-18): /api/v1/admin/clientes/..."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.compartilhado.esquemas import Pagina, ParametrosPaginacao, obter_paginacao
from app.modulos.autenticacao.dependencias import AdminLogado
from app.modulos.usuarios import repositorio, servico
from app.modulos.usuarios.esquemas import BloquearCliente, ClienteDetalhe, ClienteResumo
from app.nucleo.banco import BancoDados
from app.nucleo.requisicao import Contexto

roteador = APIRouter(prefix="/admin/clientes", tags=["Admin — Clientes"])


@roteador.get("", summary="Lista clientes com busca e filtros")
async def listar_clientes(
    _admin: AdminLogado,
    db: BancoDados,
    paginacao: Annotated[ParametrosPaginacao, Depends(obter_paginacao)],
    busca: Annotated[str | None, Query(max_length=100)] = None,
    tipo_pessoa: Literal["PF", "PJ"] | None = None,
    situacao: Literal["todos", "ativos", "bloqueados"] = "todos",
) -> Pagina[ClienteResumo]:
    bloqueados = {"todos": None, "ativos": False, "bloqueados": True}[situacao]
    clientes, total = await repositorio.listar_clientes(
        db, paginacao, busca=busca, tipo_pessoa=tipo_pessoa, bloqueados=bloqueados
    )
    return Pagina[ClienteResumo].montar(
        [ClienteResumo.model_validate(c) for c in clientes],
        total,
        paginacao.pagina,
        paginacao.tamanho,
    )


@roteador.get("/{cliente_id}", summary="Detalhe de um cliente")
async def obter_cliente(cliente_id: int, _admin: AdminLogado, db: BancoDados) -> ClienteDetalhe:
    return ClienteDetalhe.model_validate(await servico.obter_cliente(db, cliente_id))


@roteador.post("/{cliente_id}/bloquear", summary="Bloqueia um cliente")
async def bloquear(
    cliente_id: int, dados: BloquearCliente, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> ClienteDetalhe:
    await servico.bloquear_cliente(db, admin.usuario, cliente_id, dados.motivo, ctx)
    return ClienteDetalhe.model_validate(await servico.obter_cliente(db, cliente_id))


@roteador.post("/{cliente_id}/desbloquear", summary="Desbloqueia um cliente")
async def desbloquear(
    cliente_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> ClienteDetalhe:
    await servico.desbloquear_cliente(db, admin.usuario, cliente_id, ctx)
    return ClienteDetalhe.model_validate(await servico.obter_cliente(db, cliente_id))
