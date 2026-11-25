"""Dashboard, relatórios (REL-01..15) e planilha de produtos — somente administrador."""

from dataclasses import asdict
from datetime import date, timedelta
from typing import Annotated, Any, Literal

import anyio
from fastapi import APIRouter, File, Form, Query, UploadFile
from fastapi.responses import Response

from app.compartilhado.datas import hoje_local
from app.modulos.autenticacao.dependencias import AdminLogado
from app.modulos.relatorios import dashboard, planilha_produtos
from app.modulos.relatorios.consultas import CATALOGO, POR_CODIGO, Filtros
from app.modulos.relatorios.exportar import para_csv, para_pdf, para_xlsx
from app.nucleo.banco import BancoDados
from app.nucleo.erros import DadosInvalidosErro, NaoEncontradoErro
from app.nucleo.limitador import limitador
from app.nucleo.requisicao import Contexto

roteador = APIRouter(prefix="/admin", tags=["Admin — Relatórios"])
MAXIMO_DIAS = 3 * 366
TIPOS = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


def _arquivo(conteudo: bytes, nome: str, formato: str) -> Response:
    return Response(
        conteudo,
        media_type=TIPOS[formato],
        headers={
            "Content-Disposition": f'attachment; filename="{nome}.{formato}"',
            "Cache-Control": "no-store",  # dados financeiros e de clientes
        },
    )


@roteador.get("/dashboard", summary="Painel: vendas, pendências e faturamento")
async def painel(_admin: AdminLogado, db: BancoDados) -> dict[str, Any]:
    return await dashboard.montar(db)


@roteador.get("/relatorios", summary="Relatórios disponíveis")
async def catalogo(_admin: AdminLogado) -> list[dict[str, Any]]:
    return [
        {
            "codigo": d.codigo, "titulo": d.titulo, "descricao": d.descricao,
            "usa_periodo": d.usa_periodo, "nome_opcao": d.nome_opcao,
            "opcoes": [{"valor": v, "rotulo": r} for v, r in d.opcoes],
        }
        for d in CATALOGO
    ]  # fmt: skip


@roteador.get("/relatorios/{codigo}", summary="Gera o relatório (tela, CSV, Excel ou PDF)")
async def gerar(
    codigo: str,
    admin: AdminLogado,
    db: BancoDados,
    inicio: date | None = None,
    fim: date | None = None,
    opcao: Annotated[str | None, Query(max_length=20)] = None,
    formato: Literal["json", "csv", "xlsx", "pdf"] = "json",
) -> Any:
    definicao = POR_CODIGO.get(codigo.upper())
    if definicao is None:
        raise NaoEncontradoErro("Relatório não encontrado.")
    hoje = hoje_local()
    inicio = inicio or hoje.replace(day=1)
    fim = fim or hoje
    if fim < inicio:
        raise DadosInvalidosErro("A data final deve ser depois da inicial.")
    if (fim - inicio) > timedelta(days=MAXIMO_DIAS):
        raise DadosInvalidosErro("Escolha um período de até 3 anos.")
    if formato != "json":
        limitador.registrar(f"relatorio:{admin.usuario.id}", 30)
    opcoes_validas = {v for v, _ in definicao.opcoes}
    if opcao is not None and opcao not in opcoes_validas:
        raise DadosInvalidosErro("Opção inválida para este relatório.")
    filtros = Filtros(
        inicio=inicio, fim=fim,
        agrupar=opcao if definicao.nome_opcao == "agrupar" else None,
        visao=opcao if definicao.nome_opcao == "visao" else None,
    )  # fmt: skip
    relatorio = await definicao.gerar(db, filtros)
    if not definicao.usa_periodo:
        relatorio.inicio = relatorio.fim = None
    if formato == "json":
        return relatorio.para_json()
    gerador = {"csv": para_csv, "xlsx": para_xlsx, "pdf": para_pdf}[formato]
    conteudo = await anyio.to_thread.run_sync(gerador, relatorio)
    sufixo = f"_{inicio:%Y-%m-%d}_{fim:%Y-%m-%d}" if definicao.usa_periodo else ""
    return _arquivo(conteudo, f"{relatorio.codigo}{sufixo}", formato)


@roteador.get("/planilhas/produtos", summary="Exporta os produtos (modelo da importação)")
async def exportar_produtos(
    _admin: AdminLogado, db: BancoDados, formato: Literal["xlsx", "csv"] = "xlsx"
) -> Response:
    conteudo = await planilha_produtos.exportar(db, formato)
    return _arquivo(conteudo, f"produtos_{hoje_local():%Y-%m-%d}", formato)


@roteador.post("/planilhas/produtos", summary="Importa produtos (prévia ou gravação)")
async def importar_produtos(
    arquivo: Annotated[UploadFile, File()],
    admin: AdminLogado,
    db: BancoDados,
    ctx: Contexto,
    simular: Annotated[bool, Form()] = True,
) -> dict[str, Any]:
    limitador.registrar(f"importacao:{admin.usuario.id}", 10)
    conteudo = await arquivo.read(planilha_produtos.TAMANHO_MAXIMO + 1)
    resultado = await planilha_produtos.importar(
        db, admin.usuario, conteudo, arquivo.filename or "", simular, ctx
    )
    return asdict(resultado)
