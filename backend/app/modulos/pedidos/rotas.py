"""Rotas de pedidos (cliente), administração de pedidos e avisos do gateway."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Header, Query, Request, UploadFile, status
from fastapi.responses import FileResponse

from app.compartilhado.esquemas import Pagina, ParametrosPaginacao, obter_paginacao
from app.modulos.autenticacao.dependencias import AdminLogado, UsuarioLogado
from app.modulos.pedidos import servico
from app.modulos.pedidos.esquemas import (
    AlterarStatus,
    ConfirmarPagamento,
    NovoPedido,
    ObservacaoInterna,
    PedidoAdminResumoSaida,
    PedidoAdminSaida,
    PedidoResumoSaida,
    PedidoSaida,
    SimularAprovacao,
    pedido_admin_resumo,
    pedido_admin_saida,
    pedido_resumo,
    pedido_saida,
)
from app.modulos.pedidos.modelos import StatusPedido
from app.nucleo.banco import BancoDados
from app.nucleo.config import obter_configuracoes
from app.nucleo.erros import DadosInvalidosErro, NaoEncontradoErro
from app.nucleo.limitador import limitador
from app.nucleo.requisicao import Contexto

roteador = APIRouter(tags=["Pedidos"])
Paginacao = Annotated[ParametrosPaginacao, Depends(obter_paginacao)]
LIMITE_PEDIDOS_POR_MINUTO = 10
LIMITE_COMPROVANTES_POR_MINUTO = 5
TAMANHO_MAXIMO_AVISO = 64 * 1024


# ---------------------------------------------------------------------------------- cliente


@roteador.post(
    "/pedidos", status_code=status.HTTP_201_CREATED, summary="Finaliza o pedido do carrinho"
)
async def criar(
    dados: NovoPedido, autenticado: UsuarioLogado, db: BancoDados, ctx: Contexto
) -> PedidoSaida:
    limitador.registrar(f"pedido:{autenticado.usuario.id}", LIMITE_PEDIDOS_POR_MINUTO)
    pedido = await servico.criar_pedido(
        db,
        autenticado.usuario,
        servico.DadosNovoPedido(
            endereco_id=dados.endereco_id,
            opcao_frete=dados.opcao_frete,
            forma_pagamento=dados.forma_pagamento,
            chave_idempotencia=dados.chave_idempotencia,
        ),
        ctx,
    )
    return pedido_saida(pedido)


@roteador.get("/pedidos", summary="Meus pedidos")
async def listar(
    autenticado: UsuarioLogado, db: BancoDados, paginacao: Paginacao
) -> Pagina[PedidoResumoSaida]:
    pedidos, total = await servico.listar_pedidos(db, paginacao, usuario_id=autenticado.usuario.id)
    return Pagina[PedidoResumoSaida].montar(
        [pedido_resumo(p) for p in pedidos], total, paginacao.pagina, paginacao.tamanho
    )


@roteador.get("/pedidos/{numero}", summary="Detalhe de um pedido meu")
async def detalhar(numero: str, autenticado: UsuarioLogado, db: BancoDados) -> PedidoSaida:
    return pedido_saida(await servico.obter_pedido_do_cliente(db, autenticado.usuario, numero))


@roteador.post("/pedidos/{numero}/cancelar", summary="Cancela um pedido ainda não pago")
async def cancelar(
    numero: str, autenticado: UsuarioLogado, db: BancoDados, ctx: Contexto
) -> PedidoSaida:
    return pedido_saida(await servico.cancelar_pelo_cliente(db, autenticado.usuario, numero, ctx))


@roteador.post("/pedidos/{numero}/comprovante", summary="Envia o comprovante de pagamento")
async def enviar_comprovante(
    numero: str,
    arquivo: Annotated[UploadFile, File()],
    autenticado: UsuarioLogado,
    db: BancoDados,
    ctx: Contexto,
) -> PedidoSaida:
    limitador.registrar(f"comprovante:{autenticado.usuario.id}", LIMITE_COMPROVANTES_POR_MINUTO)
    conteudo = await arquivo.read(servico.TAMANHO_MAXIMO_COMPROVANTE + 1)
    pedido = await servico.enviar_comprovante(db, autenticado.usuario, numero, conteudo, ctx)
    return pedido_saida(pedido)


# ------------------------------------------------------------------------------------ admin


@roteador.get("/admin/pedidos", summary="Pedidos (filtros por status e busca)")
async def listar_admin(
    _admin: AdminLogado,
    db: BancoDados,
    paginacao: Paginacao,
    status_pedido: Annotated[StatusPedido | None, Query(alias="status")] = None,
    busca: Annotated[str | None, Query(max_length=100)] = None,
    pagamento_em_analise: bool = False,
) -> Pagina[PedidoAdminResumoSaida]:
    pedidos, total = await servico.listar_pedidos(
        db, paginacao, status=status_pedido, busca=busca,
        pagamento_em_analise=pagamento_em_analise,
    )  # fmt: skip
    return Pagina[PedidoAdminResumoSaida].montar(
        [pedido_admin_resumo(p) for p in pedidos], total, paginacao.pagina, paginacao.tamanho
    )


@roteador.get("/admin/pedidos/{pedido_id}", summary="Detalhe do pedido")
async def detalhar_admin(pedido_id: int, _admin: AdminLogado, db: BancoDados) -> PedidoAdminSaida:
    return pedido_admin_saida(await servico.obter_pedido_admin(db, pedido_id))


@roteador.post(
    "/admin/pedidos/{pedido_id}/confirmar-pagamento", summary="Confirma o pagamento manual"
)
async def confirmar_pagamento(
    pedido_id: int, dados: ConfirmarPagamento, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> PedidoAdminSaida:
    pedido = await servico.confirmar_pagamento_manual(
        db, admin.usuario, pedido_id, dados.observacao, ctx
    )
    return pedido_admin_saida(pedido)


@roteador.post("/admin/pedidos/{pedido_id}/status", summary="Muda o status do pedido")
async def alterar_status(
    pedido_id: int, dados: AlterarStatus, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> PedidoAdminSaida:
    pedido = await servico.alterar_status_admin(
        db, admin.usuario, pedido_id, StatusPedido(dados.status), dados.observacao, ctx
    )
    return pedido_admin_saida(pedido)


@roteador.put("/admin/pedidos/{pedido_id}/observacao", summary="Observação interna")
async def salvar_observacao(
    pedido_id: int, dados: ObservacaoInterna, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> PedidoAdminSaida:
    pedido = await servico.salvar_observacao_interna(db, admin.usuario, pedido_id, dados.texto, ctx)
    return pedido_admin_saida(pedido)


@roteador.get("/admin/pedidos/{pedido_id}/comprovante", summary="Baixa o comprovante enviado")
async def baixar_comprovante(pedido_id: int, _admin: AdminLogado, db: BancoDados) -> FileResponse:
    pedido = await servico.obter_pedido_admin(db, pedido_id)
    caminho = servico.caminho_comprovante(pedido.pagamentos[-1]) if pedido.pagamentos else None
    if caminho is None or not caminho.is_file():
        raise NaoEncontradoErro("Comprovante não encontrado.")
    return FileResponse(
        caminho,
        filename=f"comprovante-{pedido.numero}{caminho.suffix}",
        headers={"Cache-Control": "no-store"},
    )


@roteador.post(
    "/admin/pedidos/{pedido_id}/simular-pagamento",
    summary="[Somente desenvolvimento] Simula o aviso do gateway",
)
async def simular_pagamento(
    pedido_id: int, dados: SimularAprovacao, _admin: AdminLogado, db: BancoDados
) -> PedidoAdminSaida:
    """Assina e processa um aviso exatamente como o gateway faria — bloqueado em produção."""
    config = obter_configuracoes()
    if config.eh_producao or config.gateway_pagamento != "simulado" or not config.webhook_segredo:
        raise NaoEncontradoErro("Recurso indisponível.")
    pedido = await servico.obter_pedido_admin(db, pedido_id)
    pagamento = pedido.pagamentos[-1] if pedido.pagamentos else None
    if pagamento is None or pagamento.provedor != "SIMULADO" or not pagamento.id_externo:
        raise DadosInvalidosErro("Este pedido não foi pago pelo gateway simulado.")
    corpo = servico.montar_aviso_simulado(pagamento.id_externo, dados.status)
    await servico.processar_webhook(
        db, "SIMULADO", corpo, servico.assinar(corpo, config.webhook_segredo)
    )
    return pedido_admin_saida(await servico.obter_pedido_admin(db, pedido_id))


# ---------------------------------------------------------------------------------- webhook


@roteador.post("/webhooks/pagamentos/simulado", summary="Aviso do gateway de pagamento")
async def webhook_simulado(
    request: Request,
    db: BancoDados,
    ctx: Contexto,
    assinatura: Annotated[str | None, Header(alias="X-Assinatura")] = None,
) -> dict[str, str]:
    config = obter_configuracoes()
    if config.eh_producao or config.gateway_pagamento != "simulado":
        raise NaoEncontradoErro("Recurso indisponível.")
    limitador.registrar(f"webhook:{ctx.ip}", 120)
    corpo = await request.body()
    if len(corpo) > TAMANHO_MAXIMO_AVISO:
        raise DadosInvalidosErro("Aviso grande demais.")
    resultado = await servico.processar_webhook(db, "SIMULADO", corpo, assinatura)
    return {"resultado": resultado}
