"""Rotas do pós-venda: cancelamento, devoluções, estornos, NF-e e envio."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, File, Form, Query, UploadFile
from fastapi.responses import FileResponse

from app.compartilhado.esquemas import EsquemaSaida, Pagina, ParametrosPaginacao, obter_paginacao
from app.modulos.autenticacao.dependencias import AdminLogado, UsuarioLogado
from app.modulos.pedidos import servico as pedidos
from app.modulos.pedidos.esquemas import (
    PedidoAdminSaida,
    PedidoSaida,
    pedido_admin_saida,
    pedido_saida,
)
from app.modulos.pedidos.modelos import Pedido, StatusPedido
from app.modulos.posvenda import devolucoes, documentos, envios, fiscal
from app.modulos.posvenda.esquemas import (
    NOMES_DEVOLUCAO,
    AlterarStatus,
    AprovarDevolucao,
    CancelarNfe,
    CancelarPedido,
    InformarChavePix,
    RastreioManual,
    ReceberDevolucao,
    RecusarDevolucao,
    SolicitarDevolucao,
)
from app.modulos.posvenda.modelos import (
    DestinoItemDevolvido,
    NotaFiscal,
    StatusDevolucao,
    StatusNotaFiscal,
    TipoDevolucao,
    TipoNotaFiscal,
)
from app.modulos.posvenda.status import alterar_status_admin
from app.nucleo.banco import BancoDados
from app.nucleo.erros import NaoEncontradoErro
from app.nucleo.limitador import limitador
from app.nucleo.requisicao import Contexto

roteador = APIRouter(tags=["Pós-venda"])
Paginacao = Annotated[ParametrosPaginacao, Depends(obter_paginacao)]
LIMITE_SOLICITACOES_POR_MINUTO = 5
TAMANHO_MAXIMO_ARQUIVO = 5 * 1024 * 1024
TIPOS_ARQUIVO = {".pdf": "application/pdf", ".xml": "application/xml"}


def _arquivo(nome: str | None, baixar_como: str) -> FileResponse:
    caminho = documentos.caminho(nome)
    if caminho is None:
        raise NaoEncontradoErro("Arquivo não encontrado.")
    return FileResponse(
        caminho,
        filename=f"{baixar_como}{caminho.suffix}",
        media_type=TIPOS_ARQUIVO.get(caminho.suffix),
        headers={"Cache-Control": "no-store"},
    )


def _nota(pedido: Pedido, nota_id: int, *, so_autorizada: bool) -> NotaFiscal:
    nota = next((n for n in pedido.notas_fiscais if n.id == nota_id), None)
    if nota is None or (so_autorizada and nota.status != StatusNotaFiscal.AUTORIZADA):
        raise NaoEncontradoErro("Nota fiscal não encontrada.")
    return nota


# ---------------------------------------------------------------------------------- cliente


@roteador.post("/pedidos/{numero}/cancelar", summary="Cancela um pedido ainda não enviado")
async def cancelar(
    numero: str,
    autenticado: UsuarioLogado,
    db: BancoDados,
    ctx: Contexto,
    dados: Annotated[CancelarPedido | None, Body()] = None,
) -> PedidoSaida:
    pedido = await devolucoes.cancelar_pelo_cliente(
        db, autenticado.usuario, numero, dados.chave_pix if dados else None, ctx
    )
    return pedido_saida(pedido)


@roteador.post(
    "/pedidos/{numero}/estornos/{estorno_id}/chave-pix",
    summary="Informa a chave Pix para receber o estorno",
)
async def informar_chave_pix(
    numero: str, estorno_id: int, dados: InformarChavePix, autenticado: UsuarioLogado,
    db: BancoDados, ctx: Contexto,
) -> PedidoSaida:  # fmt: skip
    pedido = await devolucoes.informar_chave_pix(
        db, autenticado.usuario, numero, estorno_id, dados.chave_pix, ctx
    )
    return pedido_saida(pedido)


@roteador.post(
    "/pedidos/{numero}/devolucoes",
    status_code=201,
    summary="Solicita devolução (arrependimento ou defeito)",
)
async def solicitar_devolucao(
    numero: str, dados: SolicitarDevolucao, autenticado: UsuarioLogado, db: BancoDados,
    ctx: Contexto,
) -> PedidoSaida:  # fmt: skip
    limitador.registrar(f"devolucao:{autenticado.usuario.id}", LIMITE_SOLICITACOES_POR_MINUTO)
    itens: dict[int, int] = {}
    for item in dados.itens:
        itens[item.item_pedido_id] = itens.get(item.item_pedido_id, 0) + item.quantidade
    pedido = await devolucoes.solicitar_devolucao(
        db, autenticado.usuario, numero,
        devolucoes.DadosSolicitacaoDevolucao(
            tipo=TipoDevolucao(dados.tipo), motivo=dados.motivo,
            data_constatacao=dados.data_constatacao, itens=itens, chave_pix=dados.chave_pix,
        ),
        ctx,
    )  # fmt: skip
    return pedido_saida(pedido)


@roteador.get(
    "/pedidos/{numero}/notas/{nota_id}/{formato}", summary="Baixa o XML ou o DANFE da NF-e"
)
async def baixar_nota_cliente(
    numero: str, nota_id: int, formato: Literal["xml", "danfe"], autenticado: UsuarioLogado,
    db: BancoDados,
) -> FileResponse:  # fmt: skip
    pedido = await pedidos.obter_pedido_do_cliente(db, autenticado.usuario, numero)
    nota = _nota(pedido, nota_id, so_autorizada=True)
    arquivo = nota.xml_arquivo if formato == "xml" else nota.danfe_arquivo
    return _arquivo(arquivo, f"nfe-{nota.numero}-{formato}")


@roteador.get(
    "/pedidos/{numero}/estornos/{estorno_id}/comprovante",
    summary="Baixa o comprovante do estorno",
)
async def baixar_comprovante_estorno_cliente(
    numero: str, estorno_id: int, autenticado: UsuarioLogado, db: BancoDados
) -> FileResponse:
    pedido = await pedidos.obter_pedido_do_cliente(db, autenticado.usuario, numero)
    estorno = next((e for e in pedido.estornos if e.id == estorno_id), None)
    return _arquivo(estorno.comprovante_arquivo if estorno else None, f"estorno-{numero}")


# ------------------------------------------------------------------------------------ admin


@roteador.post("/admin/pedidos/{pedido_id}/status", summary="Muda o status do pedido")
async def alterar_status(
    pedido_id: int, dados: AlterarStatus, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> PedidoAdminSaida:
    pedido = await alterar_status_admin(
        db, admin.usuario, pedido_id, StatusPedido(dados.status), dados.observacao, ctx
    )
    return pedido_admin_saida(pedido)


@roteador.post("/admin/pedidos/{pedido_id}/nfe/emitir", summary="Emite a NF-e de venda")
async def emitir_nfe(
    pedido_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> PedidoAdminSaida:
    return pedido_admin_saida(await fiscal.emitir_nfe(db, admin.usuario, pedido_id, ctx))


@roteador.post(
    "/admin/pedidos/{pedido_id}/nfe/anexar", summary="Registra NF-e emitida fora (XML + DANFE)"
)
async def anexar_nfe(
    pedido_id: int,
    xml: Annotated[UploadFile, File()],
    admin: AdminLogado,
    db: BancoDados,
    ctx: Contexto,
    tipo: Annotated[Literal["SAIDA", "DEVOLUCAO"], Form()] = "SAIDA",
    danfe: Annotated[UploadFile | None, File()] = None,
) -> PedidoAdminSaida:
    conteudo_xml = await xml.read(TAMANHO_MAXIMO_ARQUIVO + 1)
    conteudo_danfe = await danfe.read(TAMANHO_MAXIMO_ARQUIVO + 1) if danfe else None
    pedido = await fiscal.anexar_nfe(
        db, admin.usuario, pedido_id, TipoNotaFiscal(tipo), conteudo_xml,
        conteudo_danfe or None, ctx,
    )  # fmt: skip
    return pedido_admin_saida(pedido)


@roteador.post(
    "/admin/pedidos/{pedido_id}/nfe/{nota_id}/cancelar", summary="Cancela a NF-e (até 24 h)"
)
async def cancelar_nfe(
    pedido_id: int, nota_id: int, dados: CancelarNfe, admin: AdminLogado, db: BancoDados,
    ctx: Contexto,
) -> PedidoAdminSaida:  # fmt: skip
    pedido = await fiscal.cancelar_nfe(
        db, admin.usuario, pedido_id, nota_id, dados.justificativa, ctx
    )
    return pedido_admin_saida(pedido)


@roteador.get(
    "/admin/pedidos/{pedido_id}/notas/{nota_id}/{formato}", summary="Baixa XML/DANFE (admin)"
)
async def baixar_nota_admin(
    pedido_id: int, nota_id: int, formato: Literal["xml", "danfe"], _admin: AdminLogado,
    db: BancoDados,
) -> FileResponse:  # fmt: skip
    pedido = await pedidos.obter_pedido_admin(db, pedido_id)
    nota = _nota(pedido, nota_id, so_autorizada=False)
    arquivo = nota.xml_arquivo if formato == "xml" else nota.danfe_arquivo
    return _arquivo(arquivo, f"nfe-{nota.numero}-{formato}")


@roteador.post("/admin/pedidos/{pedido_id}/envio/etiqueta", summary="Gera a etiqueta de envio")
async def gerar_etiqueta(
    pedido_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> PedidoAdminSaida:
    return pedido_admin_saida(await envios.gerar_etiqueta(db, admin.usuario, pedido_id, ctx))


@roteador.put("/admin/pedidos/{pedido_id}/envio", summary="Informa o rastreio (etiqueta externa)")
async def informar_rastreio(
    pedido_id: int, dados: RastreioManual, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> PedidoAdminSaida:
    pedido = await envios.informar_rastreio(
        db, admin.usuario, pedido_id,
        envios.DadosRastreioManual(
            transportadora=dados.transportadora, servico=dados.servico,
            codigo_rastreio=dados.codigo_rastreio, url_rastreio=dados.url_rastreio,
            custo_real_centavos=dados.custo_real_centavos,
        ),
        ctx,
    )  # fmt: skip
    return pedido_admin_saida(pedido)


@roteador.post(
    "/admin/pedidos/{pedido_id}/envio/rastreio", summary="Consulta o rastreio no provedor"
)
async def atualizar_rastreio(
    pedido_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> PedidoAdminSaida:
    return pedido_admin_saida(await envios.atualizar_rastreio(db, admin.usuario, pedido_id, ctx))


@roteador.get("/admin/pedidos/{pedido_id}/envio/etiqueta", summary="Baixa a etiqueta (PDF)")
async def baixar_etiqueta(pedido_id: int, _admin: AdminLogado, db: BancoDados) -> FileResponse:
    pedido = await pedidos.obter_pedido_admin(db, pedido_id)
    nome = pedido.envio.etiqueta_arquivo if pedido.envio else None
    return _arquivo(nome, f"etiqueta-{pedido.numero}")


@roteador.post(
    "/admin/pedidos/{pedido_id}/estornos/{estorno_id}/concluir",
    summary="Registra o estorno feito (comprovante) ou pede ao gateway",
)
async def concluir_estorno(
    pedido_id: int,
    estorno_id: int,
    admin: AdminLogado,
    db: BancoDados,
    ctx: Contexto,
    comprovante: Annotated[UploadFile | None, File()] = None,
) -> PedidoAdminSaida:
    conteudo = await comprovante.read(TAMANHO_MAXIMO_ARQUIVO + 1) if comprovante else None
    pedido = await devolucoes.concluir_estorno(
        db, admin.usuario, pedido_id, estorno_id, conteudo or None, ctx
    )
    return pedido_admin_saida(pedido)


@roteador.get(
    "/admin/pedidos/{pedido_id}/estornos/{estorno_id}/comprovante",
    summary="Baixa o comprovante do estorno (admin)",
)
async def baixar_comprovante_estorno_admin(
    pedido_id: int, estorno_id: int, _admin: AdminLogado, db: BancoDados
) -> FileResponse:
    pedido = await pedidos.obter_pedido_admin(db, pedido_id)
    estorno = next((e for e in pedido.estornos if e.id == estorno_id), None)
    return _arquivo(estorno.comprovante_arquivo if estorno else None, f"estorno-{pedido.numero}")


@roteador.post(
    "/admin/pedidos/{pedido_id}/devolucoes/{devolucao_id}/aprovar", summary="Aprova a devolução"
)
async def aprovar_devolucao(
    pedido_id: int, devolucao_id: int, dados: AprovarDevolucao, admin: AdminLogado,
    db: BancoDados, ctx: Contexto,
) -> PedidoAdminSaida:  # fmt: skip
    pedido = await devolucoes.aprovar_devolucao(
        db, admin.usuario, pedido_id, devolucao_id, dados.instrucoes_envio,
        dados.valor_estorno_centavos, ctx,
    )  # fmt: skip
    return pedido_admin_saida(pedido)


@roteador.post(
    "/admin/pedidos/{pedido_id}/devolucoes/{devolucao_id}/recusar", summary="Recusa a devolução"
)
async def recusar_devolucao(
    pedido_id: int, devolucao_id: int, dados: RecusarDevolucao, admin: AdminLogado,
    db: BancoDados, ctx: Contexto,
) -> PedidoAdminSaida:  # fmt: skip
    pedido = await devolucoes.recusar_devolucao(
        db, admin.usuario, pedido_id, devolucao_id, dados.justificativa, ctx
    )
    return pedido_admin_saida(pedido)


@roteador.post(
    "/admin/pedidos/{pedido_id}/devolucoes/{devolucao_id}/receber",
    summary="Registra o recebimento do produto devolvido",
)
async def receber_devolucao(
    pedido_id: int, devolucao_id: int, dados: ReceberDevolucao, admin: AdminLogado,
    db: BancoDados, ctx: Contexto,
) -> PedidoAdminSaida:  # fmt: skip
    destinos = {i.item_id: DestinoItemDevolvido(i.destino) for i in dados.itens}
    pedido = await devolucoes.receber_devolucao(
        db, admin.usuario, pedido_id, devolucao_id, destinos, ctx
    )
    return pedido_admin_saida(pedido)


class DevolucaoResumoSaida(EsquemaSaida):
    id: int
    pedido_id: int
    pedido_numero: str
    cliente_nome: str
    tipo: str
    status: str
    status_nome: str
    quantidade_itens: int
    criado_em: datetime


class EstornoPendenteSaida(EsquemaSaida):
    id: int
    pedido_id: int
    pedido_numero: str
    cliente_nome: str
    valor_centavos: int
    metodo: str
    motivo: str
    aguardando_chave_pix: bool
    criado_em: datetime


class PendenciasPosVenda(EsquemaSaida):
    devolucoes_solicitadas: int
    estornos_pendentes: int


@roteador.get("/admin/devolucoes", summary="Devoluções (filtro por situação)")
async def listar_devolucoes(
    _admin: AdminLogado,
    db: BancoDados,
    paginacao: Paginacao,
    status: Annotated[StatusDevolucao | None, Query()] = None,
) -> Pagina[DevolucaoResumoSaida]:
    linhas, total = await devolucoes.listar_devolucoes(db, paginacao, status)
    itens = [
        DevolucaoResumoSaida(
            id=d.id,
            pedido_id=p.id,
            pedido_numero=p.numero,
            cliente_nome=p.cliente_nome,
            tipo=d.tipo,
            status=d.status,
            status_nome=NOMES_DEVOLUCAO[StatusDevolucao(d.status)],
            quantidade_itens=sum(i.quantidade for i in d.itens),
            criado_em=d.criado_em,
        )
        for d, p in linhas
    ]
    return Pagina[DevolucaoResumoSaida].montar(itens, total, paginacao.pagina, paginacao.tamanho)


@roteador.get("/admin/estornos/pendentes", summary="Estornos a fazer")
async def listar_estornos_pendentes(
    _admin: AdminLogado, db: BancoDados
) -> list[EstornoPendenteSaida]:
    return [
        EstornoPendenteSaida(
            id=e.id,
            pedido_id=p.id,
            pedido_numero=p.numero,
            cliente_nome=p.cliente_nome,
            valor_centavos=e.valor_centavos,
            metodo=e.metodo,
            motivo=e.motivo,
            aguardando_chave_pix=e.metodo == "PIX_MANUAL" and not e.chave_pix_cifrada,
            criado_em=e.criado_em,
        )
        for e, p in await devolucoes.listar_estornos_pendentes(db)
    ]


@roteador.get("/admin/posvenda/pendencias", summary="Contadores para o painel")
async def pendencias(_admin: AdminLogado, db: BancoDados) -> PendenciasPosVenda:
    return PendenciasPosVenda(**await devolucoes.contar_pendencias(db))
