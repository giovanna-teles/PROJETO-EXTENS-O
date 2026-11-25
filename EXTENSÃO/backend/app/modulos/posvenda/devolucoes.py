"""Cancelamento com estorno, estornos e devoluções (RF-CLI-14, RF-ADM-12 · RN-DEV-01..08).

Decisões da PO (11/11/2026):
- Mesma política do CDC para PF e PJ (P-04).
- Pix pela chave/transferência: o cliente informa uma chave Pix; o admin faz o Pix e registra
  o estorno com o comprovante. Pagamento por gateway: o estorno é pedido ao próprio gateway.
- Devolução parcial por item e quantidade; o pedido só vira DEVOLVIDO quando tudo volta.
- Frete de retorno por conta da loja: o admin escreve as instruções de envio ao aprovar.
"""

from dataclasses import dataclass
from datetime import date

import anyio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.compartilhado.datas import hoje_local
from app.compartilhado.esquemas import ParametrosPaginacao
from app.integracoes.pagamento import obter_gateway
from app.modulos.auditoria import servico as auditoria
from app.modulos.estoque.modelos import TipoMovimentacao
from app.modulos.estoque.servico import movimentar
from app.modulos.financeiro import servico as financeiro
from app.modulos.notificacoes import eventos
from app.modulos.pedidos.estados import validar_transicao
from app.modulos.pedidos.modelos import Pagamento, Pedido, StatusPagamento, StatusPedido
from app.modulos.pedidos.servico import (
    anotar,
    cancelar_nao_pago,
    mudar_status,
    obter_pedido_admin,
    obter_pedido_do_cliente,
    pagamento_atual,
    validar_comprovante,
)
from app.modulos.posvenda import documentos
from app.modulos.posvenda.modelos import (
    DestinoItemDevolvido,
    Devolucao,
    Estorno,
    ItemDevolucao,
    MetodoEstorno,
    StatusDevolucao,
    StatusEstorno,
    TipoDevolucao,
)
from app.modulos.posvenda.regras import (
    quantidades_devolviveis,
    validar_prazo,
    valor_maximo_estorno,
    valor_sugerido,
)
from app.modulos.usuarios.modelos import Usuario
from app.nucleo.banco import agora_utc
from app.nucleo.criptografia import cifrar
from app.nucleo.erros import (
    DadosInvalidosErro,
    NaoEncontradoErro,
    RegraNegocioErro,
    ServicoIndisponivelErro,
)
from app.nucleo.requisicao import ContextoRequisicao

STATUS_PAGO_NAO_ENVIADO = frozenset({StatusPedido.PAGO, StatusPedido.EM_SEPARACAO})
TAMANHO_MAXIMO_COMPROVANTE = 5 * 1024 * 1024


def _reais(centavos: int) -> str:
    return f"R$ {centavos / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pago_por_gateway(pedido: Pedido) -> bool:
    pagamento = pagamento_atual(pedido)
    return pagamento is not None and pagamento.provedor != "MANUAL"


def _chave_obrigatoria() -> DadosInvalidosErro:
    return DadosInvalidosErro(
        "Informe a chave Pix para receber o estorno.",
        detalhes=[{"campo": "chave_pix", "mensagem": "Obrigatória para receber o estorno."}],
    )


async def _estornar_no_gateway(estorno: Estorno, pagamento: Pagamento | None) -> None:
    gateway = obter_gateway()
    if gateway is None or pagamento is None or not pagamento.id_externo:
        raise ServicoIndisponivelErro(
            "O gateway de pagamento não está disponível para o estorno. Tente novamente."
        )
    estorno.id_externo = await gateway.estornar(pagamento.id_externo, estorno.valor_centavos)
    estorno.status = StatusEstorno.CONCLUIDO
    estorno.concluido_em = agora_utc()


# ------------------------------------------------------------------------------- cancelamento


async def cancelar_pedido(
    db: AsyncSession, pedido: Pedido, usuario_id: int, motivo: str, chave_pix: str | None,
    *, por_cliente: bool, ctx_ip: str | None,
) -> None:  # fmt: skip
    """RN-DEV-03: pedido ainda não enviado pode ser cancelado; se pago, o estorno é integral."""
    if pedido.status == StatusPedido.AGUARDANDO_PAGAMENTO:
        await cancelar_nao_pago(db, pedido, usuario_id, motivo, ctx_ip, por_cliente=por_cliente)
        return
    if pedido.status not in STATUS_PAGO_NAO_ENVIADO:
        raise RegraNegocioErro(
            "Pedido já enviado não pode ser cancelado. Depois de recebê-lo, você pode solicitar "
            "a devolução (arrependimento em até 7 dias ou defeito).",
            codigo="CANCELAMENTO_NAO_PERMITIDO",
        )
    gateway = pago_por_gateway(pedido)
    if por_cliente and not gateway and not chave_pix:
        raise _chave_obrigatoria()
    validar_transicao(pedido.status, StatusPedido.CANCELADO)

    # As unidades nunca saíram da loja: voltam ao estoque vendável.
    for item in pedido.itens:
        await movimentar(
            db, item.produto_id, TipoMovimentacao.DEVOLUCAO, item.quantidade,
            usuario_id=usuario_id, pedido_id=pedido.id,
            motivo="Pedido pago cancelado antes do envio.",
        )  # fmt: skip
    estorno = Estorno(
        pedido_id=pedido.id, valor_centavos=pedido.total_centavos,
        metodo=MetodoEstorno.GATEWAY if gateway else MetodoEstorno.PIX_MANUAL,
        status=StatusEstorno.PENDENTE, motivo="Cancelamento do pedido",
        chave_pix_cifrada=cifrar(chave_pix) if chave_pix else None,
    )  # fmt: skip
    db.add(estorno)
    await db.flush()  # id do estorno para o lançamento financeiro
    pagamento = pagamento_atual(pedido)
    if gateway:
        await _estornar_no_gateway(estorno, pagamento)
        await financeiro.registrar_estorno(db, pedido, estorno.id, estorno.valor_centavos)
        if pagamento:
            pagamento.status = StatusPagamento.ESTORNADO
        situacao = "devolvido pelo gateway de pagamento."
    elif chave_pix:
        situacao = "pendente: a loja fará o Pix para a chave informada."
    else:
        situacao = "pendente: informe a chave Pix para receber."
    pedido.cancelado_em = agora_utc()
    pedido.motivo_cancelamento = motivo
    await mudar_status(
        db, pedido, StatusPedido.CANCELADO, usuario_id,
        f"{motivo} Estorno de {_reais(estorno.valor_centavos)} {situacao}",
    )  # fmt: skip
    await eventos.pedido_cancelado(
        db, pedido, motivo, estorno.valor_centavos, situacao, por_cliente=por_cliente
    )  # EM-07/EM-12
    await auditoria.registrar(
        db, acao="PEDIDO_CANCELADO", usuario_id=usuario_id, entidade="pedidos",
        entidade_id=pedido.id,
        depois={"numero": pedido.numero, "motivo": motivo, "pago": True,
                "estorno": estorno.valor_centavos, "por_cliente": por_cliente},
        ip=ctx_ip,
    )  # fmt: skip


async def cancelar_pelo_cliente(
    db: AsyncSession, usuario: Usuario, numero: str, chave_pix: str | None,
    ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    pedido = await obter_pedido_do_cliente(db, usuario, numero)
    await cancelar_pedido(
        db, pedido, usuario.id, "Cancelado pelo cliente.", chave_pix,
        por_cliente=True, ctx_ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_do_cliente(db, usuario, numero)


# ------------------------------------------------------------------------------------ estornos


def _estorno_do_pedido(pedido: Pedido, estorno_id: int) -> Estorno:
    estorno = next((e for e in pedido.estornos if e.id == estorno_id), None)
    if estorno is None:
        raise NaoEncontradoErro("Estorno não encontrado.")
    return estorno


async def informar_chave_pix(
    db: AsyncSession, usuario: Usuario, numero: str, estorno_id: int, chave_pix: str,
    ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    pedido = await obter_pedido_do_cliente(db, usuario, numero)
    estorno = _estorno_do_pedido(pedido, estorno_id)
    if estorno.status != StatusEstorno.PENDENTE or estorno.metodo != MetodoEstorno.PIX_MANUAL:
        raise RegraNegocioErro("Este estorno não aceita chave Pix.", codigo="ESTORNO_SEM_CHAVE")
    estorno.chave_pix_cifrada = cifrar(chave_pix)
    anotar(db, pedido, usuario.id, "Chave Pix para o estorno informada pelo cliente.")
    await auditoria.registrar(
        db, acao="CHAVE_PIX_ESTORNO_INFORMADA", usuario_id=usuario.id, entidade="pedidos",
        entidade_id=pedido.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_do_cliente(db, usuario, numero)


def _tudo_devolvido(pedido: Pedido) -> bool:
    """Todas as unidades estão em devoluções já estornadas."""
    estornadas: dict[int, int] = {}
    for devolucao in pedido.devolucoes:
        if devolucao.status == StatusDevolucao.ESTORNADA:
            for item in devolucao.itens:
                estornadas[item.item_pedido_id] = (
                    estornadas.get(item.item_pedido_id, 0) + item.quantidade
                )
    return all(estornadas.get(i.id, 0) >= i.quantidade for i in pedido.itens)


async def concluir_estorno(
    db: AsyncSession, admin: Usuario, pedido_id: int, estorno_id: int,
    comprovante: bytes | None, ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    """Pix manual: o admin anexa o comprovante do Pix feito. Gateway: pede o estorno a ele."""
    pedido = await obter_pedido_admin(db, pedido_id)
    estorno = _estorno_do_pedido(pedido, estorno_id)
    if estorno.status != StatusEstorno.PENDENTE:
        raise RegraNegocioErro("Este estorno já foi concluído.", codigo="ESTORNO_CONCLUIDO")
    if estorno.metodo == MetodoEstorno.GATEWAY:
        await _estornar_no_gateway(estorno, pagamento_atual(pedido))
    else:
        if not comprovante:
            raise DadosInvalidosErro(
                "Anexe o comprovante do Pix feito ao cliente.",
                detalhes=[{"campo": "comprovante", "mensagem": "Obrigatório."}],
            )
        if len(comprovante) > TAMANHO_MAXIMO_COMPROVANTE:
            raise DadosInvalidosErro("O comprovante deve ter no máximo 5 MB.")
        extensao = await anyio.to_thread.run_sync(validar_comprovante, comprovante)
        estorno.comprovante_arquivo = await documentos.guardar(comprovante, extensao)
        estorno.status = StatusEstorno.CONCLUIDO
        estorno.concluido_em = agora_utc()
    estorno.concluido_por_id = admin.id
    anotar(db, pedido, admin.id, f"Estorno de {_reais(estorno.valor_centavos)} realizado.")
    await eventos.estorno_realizado(db, pedido, estorno.valor_centavos)  # EM-07
    await financeiro.registrar_estorno(db, pedido, estorno.id, estorno.valor_centavos)  # RN-FIN-04

    if estorno.devolucao_id is not None:
        devolucao = next(d for d in pedido.devolucoes if d.id == estorno.devolucao_id)
        devolucao.status = StatusDevolucao.ESTORNADA
        devolucao.estornado_em = agora_utc()
        if pedido.status == StatusPedido.ENTREGUE and _tudo_devolvido(pedido):
            await mudar_status(
                db, pedido, StatusPedido.DEVOLVIDO, admin.id, "Todos os itens foram devolvidos."
            )
    elif (pagamento := pagamento_atual(pedido)) is not None:
        pagamento.status = StatusPagamento.ESTORNADO
    await auditoria.registrar(
        db, acao="ESTORNO_CONCLUIDO", usuario_id=admin.id, entidade="pedidos",
        entidade_id=pedido.id, depois={"estorno_id": estorno.id, "valor": estorno.valor_centavos},
        ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


# ---------------------------------------------------------------------------------- devoluções


@dataclass
class DadosSolicitacaoDevolucao:
    tipo: TipoDevolucao
    motivo: str
    data_constatacao: date | None
    itens: dict[int, int]  # item do pedido → quantidade
    chave_pix: str | None


async def solicitar_devolucao(
    db: AsyncSession, usuario: Usuario, numero: str, dados: DadosSolicitacaoDevolucao,
    ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    """RF-CLI-14: arrependimento (7 dias) ou defeito (90 dias). RN-DEV-05: confirma na hora."""
    pedido = await obter_pedido_do_cliente(db, usuario, numero)
    if pedido.status != StatusPedido.ENTREGUE or pedido.entregue_em is None:
        raise RegraNegocioErro(
            "A devolução pode ser solicitada depois que o pedido for entregue.",
            codigo="DEVOLUCAO_NAO_PERMITIDA",
        )
    validar_prazo(dados.tipo, pedido.entregue_em, hoje_local(), dados.data_constatacao)
    devolviveis = quantidades_devolviveis(pedido)
    itens = {i: q for i, q in dados.itens.items() if q > 0}
    if not itens:
        raise DadosInvalidosErro(
            "Escolha ao menos um item para devolver.",
            detalhes=[{"campo": "itens", "mensagem": "Escolha ao menos um item."}],
        )
    for item_id, quantidade in itens.items():
        if item_id not in devolviveis:
            raise DadosInvalidosErro("Item não pertence a este pedido.")
        if quantidade > devolviveis[item_id]:
            raise DadosInvalidosErro(
                "Quantidade maior do que a disponível para devolução.",
                detalhes=[{"campo": f"itens.{item_id}", "mensagem": "Quantidade indisponível."}],
            )
    if not pago_por_gateway(pedido) and not dados.chave_pix:
        raise _chave_obrigatoria()

    devolucao = Devolucao(
        pedido_id=pedido.id, tipo=dados.tipo, status=StatusDevolucao.SOLICITADA,
        motivo=dados.motivo, data_constatacao=dados.data_constatacao,
        chave_pix_cifrada=cifrar(dados.chave_pix) if dados.chave_pix else None,
        itens=[ItemDevolucao(item_pedido_id=i, quantidade=q) for i, q in itens.items()],
    )  # fmt: skip
    db.add(devolucao)
    await db.flush()
    rotulo = "arrependimento" if dados.tipo == TipoDevolucao.ARREPENDIMENTO else "defeito"
    anotar(
        db, pedido, usuario.id,
        f"Solicitação de devolução nº {devolucao.id} ({rotulo}) recebida. "
        "A loja vai analisar e enviar as instruções.",
    )  # fmt: skip
    await eventos.devolucao_atualizada(db, pedido, devolucao)  # EM-08/EM-12 (RN-DEV-05)
    await auditoria.registrar(
        db, acao="DEVOLUCAO_SOLICITADA", usuario_id=usuario.id, entidade="pedidos",
        entidade_id=pedido.id, depois={"devolucao_id": devolucao.id, "tipo": dados.tipo},
        ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_do_cliente(db, usuario, numero)


def _devolucao_do_pedido(pedido: Pedido, devolucao_id: int) -> Devolucao:
    devolucao = next((d for d in pedido.devolucoes if d.id == devolucao_id), None)
    if devolucao is None:
        raise NaoEncontradoErro("Devolução não encontrada.")
    return devolucao


def _exigir_status(devolucao: Devolucao, *permitidos: StatusDevolucao) -> None:
    if devolucao.status not in permitidos:
        raise RegraNegocioErro(
            "Esta ação não está disponível para a devolução na situação atual.",
            codigo="DEVOLUCAO_SITUACAO_INVALIDA",
        )


async def aprovar_devolucao(
    db: AsyncSession, admin: Usuario, pedido_id: int, devolucao_id: int, instrucoes: str,
    valor_estorno_centavos: int | None, ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    pedido = await obter_pedido_admin(db, pedido_id)
    devolucao = _devolucao_do_pedido(pedido, devolucao_id)
    _exigir_status(devolucao, StatusDevolucao.SOLICITADA)
    maximo = valor_maximo_estorno(pedido)
    if valor_estorno_centavos is None:
        valor_estorno_centavos = valor_sugerido_devolucao(pedido, devolucao)
    if not 1 <= valor_estorno_centavos <= maximo:
        raise DadosInvalidosErro(
            f"O valor do estorno deve ficar entre R$ 0,01 e {_reais(maximo)}.",
            detalhes=[{"campo": "valor_estorno_centavos", "mensagem": "Valor fora do permitido."}],
        )
    devolucao.status = StatusDevolucao.APROVADA
    devolucao.instrucoes_envio = instrucoes
    devolucao.valor_estorno_centavos = valor_estorno_centavos
    devolucao.aprovada_em = agora_utc()
    anotar(
        db, pedido, admin.id,
        f"Devolução nº {devolucao.id} aprovada. Veja as instruções para enviar o produto.",
    )  # fmt: skip
    await eventos.devolucao_atualizada(db, pedido, devolucao)  # EM-08
    await auditoria.registrar(
        db, acao="DEVOLUCAO_APROVADA", usuario_id=admin.id, entidade="pedidos",
        entidade_id=pedido.id,
        depois={"devolucao_id": devolucao.id, "valor": valor_estorno_centavos}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


def valor_sugerido_devolucao(pedido: Pedido, devolucao: Devolucao) -> int:
    itens = {i.item_pedido_id: i.quantidade for i in devolucao.itens}
    return valor_sugerido(pedido, itens, ja_registrada=True)


async def recusar_devolucao(
    db: AsyncSession, admin: Usuario, pedido_id: int, devolucao_id: int, justificativa: str,
    ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    pedido = await obter_pedido_admin(db, pedido_id)
    devolucao = _devolucao_do_pedido(pedido, devolucao_id)
    _exigir_status(devolucao, StatusDevolucao.SOLICITADA, StatusDevolucao.APROVADA)
    devolucao.status = StatusDevolucao.RECUSADA
    devolucao.justificativa_recusa = justificativa
    devolucao.recusada_em = agora_utc()
    anotar(db, pedido, admin.id, f"Devolução nº {devolucao.id} recusada: {justificativa}")
    await eventos.devolucao_atualizada(db, pedido, devolucao)  # EM-08
    await auditoria.registrar(
        db, acao="DEVOLUCAO_RECUSADA", usuario_id=admin.id, entidade="pedidos",
        entidade_id=pedido.id, depois={"devolucao_id": devolucao.id}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


async def receber_devolucao(
    db: AsyncSession, admin: Usuario, pedido_id: int, devolucao_id: int,
    destinos: dict[int, DestinoItemDevolvido], ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    """Produto chegou: volta ao estoque (vendável) ou entra como perda (avariado — RN-EST-08).
    Abre o estorno do valor aprovado."""
    pedido = await obter_pedido_admin(db, pedido_id)
    devolucao = _devolucao_do_pedido(pedido, devolucao_id)
    _exigir_status(devolucao, StatusDevolucao.APROVADA)
    if set(destinos) != {i.id for i in devolucao.itens}:
        raise DadosInvalidosErro(
            "Informe o destino de cada item devolvido.",
            detalhes=[{"campo": "itens", "mensagem": "Destino obrigatório para cada item."}],
        )
    produtos = {i.id: i.produto_id for i in pedido.itens}
    for item in devolucao.itens:
        item.destino = destinos[item.id]
        produto_id = produtos[item.item_pedido_id]
        await movimentar(
            db, produto_id, TipoMovimentacao.DEVOLUCAO, item.quantidade, usuario_id=admin.id,
            pedido_id=pedido.id, motivo=f"Devolução nº {devolucao.id} recebida.",
        )  # fmt: skip
        if item.destino == DestinoItemDevolvido.AVARIADO:
            await movimentar(
                db, produto_id, TipoMovimentacao.PERDA, item.quantidade, usuario_id=admin.id,
                pedido_id=pedido.id,
                motivo=f"Devolução nº {devolucao.id}: produto avariado, fora da venda.",
            )  # fmt: skip
    devolucao.status = StatusDevolucao.PRODUTO_RECEBIDO
    devolucao.recebido_em = agora_utc()
    assert devolucao.valor_estorno_centavos  # noqa: S101 — definido na aprovação
    valor = min(devolucao.valor_estorno_centavos, valor_maximo_estorno(pedido))
    if valor > 0:
        db.add(
            Estorno(
                pedido_id=pedido.id, devolucao_id=devolucao.id, valor_centavos=valor,
                metodo=(MetodoEstorno.GATEWAY if pago_por_gateway(pedido)
                        else MetodoEstorno.PIX_MANUAL),
                status=StatusEstorno.PENDENTE, motivo=f"Devolução nº {devolucao.id}",
                chave_pix_cifrada=devolucao.chave_pix_cifrada,
            )
        )  # fmt: skip
    anotar(
        db, pedido, admin.id,
        f"Produto da devolução nº {devolucao.id} recebido. "
        f"Estorno de {_reais(valor)} em andamento.",
    )  # fmt: skip
    await eventos.devolucao_atualizada(db, pedido, devolucao)  # EM-08
    await auditoria.registrar(
        db, acao="DEVOLUCAO_RECEBIDA", usuario_id=admin.id, entidade="pedidos",
        entidade_id=pedido.id,
        depois={"devolucao_id": devolucao.id, "destinos": {str(k): v for k, v in destinos.items()}},
        ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


# ------------------------------------------------------------------------------ listas (admin)


async def listar_devolucoes(
    db: AsyncSession, paginacao: ParametrosPaginacao, status: str | None
) -> tuple[list[tuple[Devolucao, Pedido]], int]:
    filtros = [Devolucao.status == status] if status else []
    total = await db.scalar(select(func.count(Devolucao.id)).where(*filtros)) or 0
    linhas = await db.execute(
        select(Devolucao, Pedido)
        .join(Pedido, Pedido.id == Devolucao.pedido_id)
        .where(*filtros)
        .options(selectinload(Devolucao.itens))
        .order_by(Devolucao.id.desc())
        .offset(paginacao.deslocamento)
        .limit(paginacao.tamanho)
    )
    return [(d, p) for d, p in linhas], total


async def listar_estornos_pendentes(db: AsyncSession) -> list[tuple[Estorno, Pedido]]:
    linhas = await db.execute(
        select(Estorno, Pedido)
        .join(Pedido, Pedido.id == Estorno.pedido_id)
        .where(Estorno.status == StatusEstorno.PENDENTE)
        .order_by(Estorno.id)
        .limit(200)
    )
    return [(e, p) for e, p in linhas]


async def contar_pendencias(db: AsyncSession) -> dict[str, int]:
    """Alertas do painel: devoluções a analisar e estornos a fazer."""
    devolucoes = await db.scalar(
        select(func.count(Devolucao.id)).where(Devolucao.status == StatusDevolucao.SOLICITADA)
    )
    estornos = await db.scalar(
        select(func.count(Estorno.id)).where(Estorno.status == StatusEstorno.PENDENTE)
    )
    return {"devolucoes_solicitadas": devolucoes or 0, "estornos_pendentes": estornos or 0}
