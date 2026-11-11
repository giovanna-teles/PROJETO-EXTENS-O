"""Regras de pedidos e pagamentos.

Requisitos: RF-CLI-12/13, RF-ADM-08/09 · Regras: RN-PED-01..08, RN-EST-04/05/06, RN-PAG-01..05,
RN-DES-02 (uso do cupom), RN-PRO-04 (snapshots).
"""

import hashlib
import hmac
import json
import uuid
from dataclasses import dataclass
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from typing import Any

import anyio
from PIL import Image, UnidentifiedImageError
from sqlalchemy import Select, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.compartilhado.esquemas import ParametrosPaginacao
from app.integracoes.pagamento import obter_gateway
from app.modulos.auditoria import servico as auditoria
from app.modulos.carrinho import servico as carrinho
from app.modulos.configuracoes.servico import obter_configuracoes_pagamento
from app.modulos.descontos.modelos import Cupom, UsoCupom
from app.modulos.estoque.modelos import TipoMovimentacao
from app.modulos.estoque.servico import movimentar
from app.modulos.pedidos.estados import validar_transicao
from app.modulos.pedidos.modelos import (
    EventoWebhook,
    FormaPagamento,
    HistoricoStatusPedido,
    ItemPedido,
    Pagamento,
    Pedido,
    StatusPagamento,
    StatusPedido,
)
from app.modulos.sistema.modelos import Sequencia
from app.modulos.usuarios.modelos import Usuario
from app.nucleo.banco import agora_utc
from app.nucleo.config import obter_configuracoes
from app.nucleo.erros import (
    DadosInvalidosErro,
    NaoAutenticadoErro,
    NaoEncontradoErro,
    RegraNegocioErro,
)
from app.nucleo.logs import obter_logger
from app.nucleo.requisicao import ContextoRequisicao

logger = obter_logger(__name__)

PEDIDO_COMPLETO = (
    selectinload(Pedido.itens),
    selectinload(Pedido.historico),
    selectinload(Pedido.pagamentos),
)
TAMANHO_MAXIMO_COMPROVANTE = 5 * 1024 * 1024
FORMATOS_COMPROVANTE = frozenset({"JPEG", "PNG", "WEBP"})


class PedidoNaoFinalizavelErro(RegraNegocioErro):
    codigo = "PEDIDO_NAO_FINALIZAVEL"


# -------------------------------------------------------------------------------- utilitários


async def proximo_numero(db: AsyncSession) -> str:
    """RN-PED-07: ELC-AAAA-NNNNNN, sequencial por ano, sem colisão entre requisições."""
    ano = agora_utc().year
    nome = f"pedido_{ano}"
    valor = await db.scalar(
        update(Sequencia)
        .where(Sequencia.nome == nome)
        .values(ultimo_valor=Sequencia.ultimo_valor + 1)
        .returning(Sequencia.ultimo_valor)
    )
    if valor is None:
        try:
            async with db.begin_nested():
                db.add(Sequencia(nome=nome, ultimo_valor=1))
            valor = 1
        except IntegrityError:  # outra requisição criou a sequência no mesmo instante
            return await proximo_numero(db)
    return f"ELC-{ano}-{valor:06d}"


def _anotar(db: AsyncSession, pedido: Pedido, usuario_id: int | None, observacao: str) -> None:
    """Registra um evento na linha do tempo sem mudar o status (ex.: comprovante enviado)."""
    db.add(
        HistoricoStatusPedido(
            pedido_id=pedido.id, status_anterior=pedido.status, status_novo=pedido.status,
            usuario_id=usuario_id, observacao=observacao,
        )
    )  # fmt: skip


async def _mudar_status(
    db: AsyncSession, pedido: Pedido, novo: StatusPedido, usuario_id: int | None,
    observacao: str | None = None,
) -> None:  # fmt: skip
    validar_transicao(pedido.status, novo)
    db.add(
        HistoricoStatusPedido(
            pedido_id=pedido.id, status_anterior=pedido.status, status_novo=novo,
            usuario_id=usuario_id, observacao=observacao,
        )
    )  # fmt: skip
    pedido.status = novo


def _pagamento_atual(pedido: Pedido) -> Pagamento | None:
    return pedido.pagamentos[-1] if pedido.pagamentos else None


# ---------------------------------------------------------------------------- criação do pedido


@dataclass
class DadosNovoPedido:
    endereco_id: int | None
    opcao_frete: str | None
    forma_pagamento: str | None
    chave_idempotencia: str | None


async def criar_pedido(
    db: AsyncSession, usuario: Usuario, dados: DadosNovoPedido, ctx: ContextoRequisicao
) -> Pedido:
    """Fecha o pedido a partir do carrinho (RF-CLI-11/12), numa ÚNICA transação:

    1. Revalida tudo (o mesmo cálculo da revisão do checkout).
    2. RN-EST-04/06: reserva o estoque de cada item com UPDATE atômico — se algum item acabou
       entre a revisão e o clique, nada é gravado.
    3. Grava pedido, itens e endereço como cópias (RN-PRO-04), histórico, pagamento e uso do cupom.
    4. Esvazia o carrinho.
    """
    if dados.chave_idempotencia:  # duplo clique / reenvio: devolve o mesmo pedido
        existente = await db.scalar(
            select(Pedido).where(
                Pedido.usuario_id == usuario.id,
                Pedido.chave_idempotencia == dados.chave_idempotencia,
            )
        )
        if existente:
            return await obter_pedido_do_cliente(db, usuario, existente.numero)

    preparado = await carrinho.preparar_checkout(
        db, usuario, dados.endereco_id, dados.opcao_frete, dados.forma_pagamento
    )
    if preparado.pendencias:
        raise PedidoNaoFinalizavelErro(
            "Não foi possível finalizar: " + " ".join(preparado.pendencias)
        )
    assert preparado.endereco  # noqa: S101 — garantido pela ausência de pendências
    assert preparado.frete  # noqa: S101
    assert preparado.forma_pagamento  # noqa: S101
    calculo = preparado.calculo
    agora = agora_utc()
    config_pagamento = await obter_configuracoes_pagamento(db)
    forma = FormaPagamento(preparado.forma_pagamento.codigo)
    validade = (
        timedelta(hours=config_pagamento.expiracao_transferencia_horas)
        if forma == FormaPagamento.TRANSFERENCIA
        else timedelta(minutes=config_pagamento.expiracao_pix_minutos)
    )

    endereco = preparado.endereco
    cupom_id = None
    if calculo.cupom_codigo:
        cupom_id = await db.scalar(select(Cupom.id).where(Cupom.codigo == calculo.cupom_codigo))
    precos = calculo.precificacao
    pedido = Pedido(
        numero=await proximo_numero(db),
        usuario_id=usuario.id,
        status=StatusPedido.AGUARDANDO_PAGAMENTO,
        chave_idempotencia=dados.chave_idempotencia,
        cliente_nome=usuario.razao_social or usuario.nome,
        cliente_tipo_pessoa=usuario.tipo_pessoa,
        cliente_documento=usuario.cnpj or usuario.cpf,
        cliente_inscricao_estadual=usuario.inscricao_estadual,
        cliente_email=usuario.email,
        cliente_telefone=usuario.telefone,
        entrega_destinatario=endereco.destinatario,
        entrega_cep=endereco.cep,
        entrega_logradouro=endereco.logradouro,
        entrega_numero=endereco.numero,
        entrega_complemento=endereco.complemento,
        entrega_bairro=endereco.bairro,
        entrega_cidade=endereco.cidade,
        entrega_uf=endereco.uf,
        entrega_codigo_ibge=endereco.codigo_ibge,
        subtotal_bruto_centavos=precos.subtotal_bruto_centavos,
        desconto_quantidade_centavos=precos.desconto_quantidade_centavos,
        subtotal_centavos=precos.subtotal_centavos,
        cupom_id=cupom_id,
        cupom_codigo=calculo.cupom_codigo,
        desconto_cupom_centavos=precos.desconto_cupom_centavos,
        desconto_pagamento_centavos=preparado.desconto_pagamento_centavos,
        frete_centavos=preparado.frete.preco_centavos,
        total_centavos=preparado.total_centavos,
        frete_codigo=preparado.frete.codigo,
        frete_servico=preparado.frete.servico,
        frete_transportadora=preparado.frete.transportadora,
        prazo_entrega_dias_uteis=preparado.frete.prazo_dias_uteis,
        forma_pagamento=forma,
        expira_em=agora + validade,
    )
    db.add(pedido)
    try:
        await db.flush()
    except IntegrityError:  # duas requisições simultâneas com a mesma chave de idempotência
        await db.rollback()
        existente = await db.scalar(
            select(Pedido.numero).where(
                Pedido.usuario_id == usuario.id,
                Pedido.chave_idempotencia == dados.chave_idempotencia,
            )
        )
        if existente is None:
            raise
        return await obter_pedido_do_cliente(db, usuario, existente)

    for item in precos.itens:
        produto = calculo.produtos[item.produto_id]
        # RN-EST-04: a reserva falha (e desfaz TUDO) se outro cliente levou a última unidade.
        await movimentar(
            db, item.produto_id, TipoMovimentacao.RESERVA, item.quantidade,
            usuario_id=usuario.id, pedido_id=pedido.id,
        )  # fmt: skip
        db.add(
            ItemPedido(
                pedido_id=pedido.id, produto_id=item.produto_id, sku=produto.sku,
                nome=produto.nome, ncm=produto.ncm, quantidade=item.quantidade,
                preco_unitario_centavos=item.preco_unitario_centavos,
                percentual_desconto_quantidade=item.percentual_desconto_quantidade,
                preco_unitario_final_centavos=item.preco_unitario_com_desconto_centavos,
                desconto_cupom_centavos=item.desconto_cupom_centavos,
                custo_unitario_centavos=produto.preco_custo_centavos,
                total_centavos=item.total_centavos,
            )
        )  # fmt: skip

    db.add(
        HistoricoStatusPedido(
            pedido_id=pedido.id, status_anterior=None,
            status_novo=StatusPedido.AGUARDANDO_PAGAMENTO, usuario_id=usuario.id,
            observacao="Pedido realizado.",
        )
    )  # fmt: skip
    db.add(await _criar_pagamento(pedido, forma, config_pagamento))
    if cupom_id:
        db.add(UsoCupom(cupom_id=cupom_id, usuario_id=usuario.id, pedido_id=pedido.id))
    await carrinho.esvaziar(db, usuario.id)
    await auditoria.registrar(
        db, acao="PEDIDO_CRIADO", usuario_id=usuario.id, entidade="pedidos",
        entidade_id=pedido.id, depois={"numero": pedido.numero, "total": pedido.total_centavos},
        ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_do_cliente(db, usuario, pedido.numero)


async def _criar_pagamento(pedido: Pedido, forma: FormaPagamento, config: Any) -> Pagamento:
    """Instruções exibidas ao cliente conforme a forma escolhida."""
    if forma == FormaPagamento.PIX:
        gateway = obter_gateway()
        if gateway is None:
            raise PedidoNaoFinalizavelErro("Pix automático indisponível no momento.")
        cobranca = await gateway.criar_cobranca_pix(
            pedido.numero, pedido.total_centavos, pedido.cliente_email
        )
        return Pagamento(
            pedido_id=pedido.id, provedor=cobranca.provedor, metodo=forma,
            id_externo=cobranca.id_externo, status=StatusPagamento.PENDENTE,
            valor_centavos=pedido.total_centavos,
            instrucoes={"pix_copia_e_cola": cobranca.pix_copia_e_cola},
        )  # fmt: skip
    instrucoes = (
        {"pix_chave": config.pix_chave, "pix_titular": config.pix_titular}
        if forma == FormaPagamento.PIX_MANUAL
        else {"transferencia": config.transferencia_instrucoes}
    )
    return Pagamento(
        pedido_id=pedido.id, provedor="MANUAL", metodo=forma, status=StatusPagamento.PENDENTE,
        valor_centavos=pedido.total_centavos, instrucoes=instrucoes,
    )  # fmt: skip


# ---------------------------------------------------------------------------------- consultas


def _consulta_completa() -> Select[Pedido]:
    return select(Pedido).options(*PEDIDO_COMPLETO).execution_options(populate_existing=True)


async def obter_pedido_do_cliente(db: AsyncSession, usuario: Usuario, numero: str) -> Pedido:
    """Sempre filtra pelo dono — um cliente nunca vê pedido de outro (IDOR, doc 05)."""
    pedido = await db.scalar(
        _consulta_completa().where(Pedido.numero == numero, Pedido.usuario_id == usuario.id)
    )
    if pedido is None:
        raise NaoEncontradoErro("Pedido não encontrado.")
    return pedido


async def obter_pedido_admin(db: AsyncSession, pedido_id: int) -> Pedido:
    pedido = await db.scalar(_consulta_completa().where(Pedido.id == pedido_id))
    if pedido is None:
        raise NaoEncontradoErro("Pedido não encontrado.")
    return pedido


async def listar_pedidos(
    db: AsyncSession,
    paginacao: ParametrosPaginacao,
    *,
    usuario_id: int | None = None,
    status: str | None = None,
    busca: str | None = None,
    pagamento_em_analise: bool = False,
) -> tuple[list[Pedido], int]:
    filtros = []
    if usuario_id is not None:
        filtros.append(Pedido.usuario_id == usuario_id)
    if status:
        filtros.append(Pedido.status == status)
    if busca and (termo := busca.strip()):
        filtros.append(
            or_(
                Pedido.numero.icontains(termo, autoescape=True),
                Pedido.cliente_nome.icontains(termo, autoescape=True),
                Pedido.cliente_email.icontains(termo, autoescape=True),
            )
        )
    if pagamento_em_analise:
        filtros.append(Pedido.pagamentos.any(Pagamento.status == StatusPagamento.EM_ANALISE))
    total = await db.scalar(select(func.count(Pedido.id)).where(*filtros)) or 0
    pedidos = await db.scalars(
        select(Pedido)
        .where(*filtros)
        .options(selectinload(Pedido.pagamentos), selectinload(Pedido.itens))
        .order_by(Pedido.id.desc())
        .offset(paginacao.deslocamento)
        .limit(paginacao.tamanho)
    )
    return list(pedidos), total


# ------------------------------------------------------------------------ pagamento confirmado


async def _confirmar_pagamento(
    db: AsyncSession, pedido: Pedido, usuario_id: int | None, observacao: str | None,
    ctx_ip: str | None,
) -> None:  # fmt: skip
    """RN-PED-02: AGUARDANDO_PAGAMENTO → PAGO. Baixa definitiva do estoque reservado (SAIDA)."""
    if pedido.status != StatusPedido.AGUARDANDO_PAGAMENTO:
        validar_transicao(pedido.status, StatusPedido.PAGO)
    for item in pedido.itens:
        await movimentar(
            db, item.produto_id, TipoMovimentacao.SAIDA, item.quantidade,
            usuario_id=usuario_id, pedido_id=pedido.id,
        )  # fmt: skip
    agora = agora_utc()
    pagamento = _pagamento_atual(pedido)
    if pagamento:
        pagamento.status = StatusPagamento.APROVADO
        pagamento.aprovado_em = agora
        pagamento.aprovado_por_id = usuario_id
        pagamento.observacao = observacao
    pedido.pago_em = agora
    pedido.expira_em = None
    await _mudar_status(
        db, pedido, StatusPedido.PAGO, usuario_id, observacao or "Pagamento confirmado."
    )
    await auditoria.registrar(
        db, acao="PAGAMENTO_CONFIRMADO", usuario_id=usuario_id, entidade="pedidos",
        entidade_id=pedido.id,
        depois={"numero": pedido.numero, "valor": pedido.total_centavos,
                "origem": "admin" if usuario_id else "gateway"},
        ip=ctx_ip,
    )  # fmt: skip


async def confirmar_pagamento_manual(
    db: AsyncSession, admin: Usuario, pedido_id: int, observacao: str | None,
    ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    """Confirmação feita pelo administrador após conferir o comprovante (RN-PAG-03)."""
    pedido = await obter_pedido_admin(db, pedido_id)
    await _confirmar_pagamento(db, pedido, admin.id, observacao, ctx.ip)
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


# ------------------------------------------------------------------------------- cancelamento


async def _cancelar(
    db: AsyncSession, pedido: Pedido, usuario_id: int | None, motivo: str, ctx_ip: str | None
) -> None:
    """Cancela pedido NÃO pago e devolve a reserva ao estoque (RN-EST-05)."""
    if pedido.status != StatusPedido.AGUARDANDO_PAGAMENTO:
        raise RegraNegocioErro(
            "Só é possível cancelar por aqui pedidos aguardando pagamento. "
            "Pedidos pagos são cancelados com estorno (disponível na próxima etapa).",
            codigo="CANCELAMENTO_NAO_PERMITIDO",
        )
    for item in pedido.itens:
        await movimentar(
            db, item.produto_id, TipoMovimentacao.LIBERACAO_RESERVA, item.quantidade,
            usuario_id=usuario_id, pedido_id=pedido.id,
        )  # fmt: skip
    pagamento = _pagamento_atual(pedido)
    if pagamento:
        pagamento.status = StatusPagamento.CANCELADO
    pedido.cancelado_em = agora_utc()
    pedido.motivo_cancelamento = motivo
    pedido.expira_em = None
    await _mudar_status(db, pedido, StatusPedido.CANCELADO, usuario_id, motivo)
    await auditoria.registrar(
        db, acao="PEDIDO_CANCELADO", usuario_id=usuario_id, entidade="pedidos",
        entidade_id=pedido.id, depois={"numero": pedido.numero, "motivo": motivo}, ip=ctx_ip,
    )  # fmt: skip


async def cancelar_pelo_cliente(
    db: AsyncSession, usuario: Usuario, numero: str, ctx: ContextoRequisicao
) -> Pedido:
    """RN-DEV-03: o cliente cancela pelo site o pedido ainda não pago."""
    pedido = await obter_pedido_do_cliente(db, usuario, numero)
    await _cancelar(db, pedido, usuario.id, "Cancelado pelo cliente.", ctx.ip)
    await db.commit()
    return await obter_pedido_do_cliente(db, usuario, numero)


async def alterar_status_admin(
    db: AsyncSession, admin: Usuario, pedido_id: int, novo: StatusPedido,
    observacao: str | None, ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    """RF-ADM-09: mudanças manuais permitidas nesta etapa (as demais exigem NF-e/rastreio)."""
    pedido = await obter_pedido_admin(db, pedido_id)
    if novo == StatusPedido.CANCELADO:
        await _cancelar(db, pedido, admin.id, observacao or "Cancelado pela loja.", ctx.ip)
    elif novo == StatusPedido.EM_SEPARACAO:
        await _mudar_status(db, pedido, novo, admin.id, observacao)
        await auditoria.registrar(
            db, acao="PEDIDO_EM_SEPARACAO", usuario_id=admin.id, entidade="pedidos",
            entidade_id=pedido.id, ip=ctx.ip,
        )  # fmt: skip
    else:
        raise RegraNegocioErro(
            "Esta mudança de status ainda não está disponível pela tela.",
            codigo="TRANSICAO_NAO_DISPONIVEL",
        )
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


async def salvar_observacao_interna(
    db: AsyncSession, admin: Usuario, pedido_id: int, texto: str | None, ctx: ContextoRequisicao
) -> Pedido:
    pedido = await obter_pedido_admin(db, pedido_id)
    pedido.observacao_interna = texto or None
    await auditoria.registrar(
        db, acao="PEDIDO_OBSERVACAO", usuario_id=admin.id, entidade="pedidos",
        entidade_id=pedido.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)


# ------------------------------------------------------------------------------- expiração


async def expirar_pedidos(db: AsyncSession) -> int:
    """RN-EST-05: cancela pedidos não pagos fora do prazo e libera a reserva.

    Pedidos com comprovante enviado (pagamento EM ANÁLISE) não expiram: aguardam o admin.
    Seguro com vários processos: cada pedido é "reivindicado" por um UPDATE condicional.
    """
    agora = agora_utc()
    vencidos = list(
        await db.scalars(
            select(Pedido.id).where(
                Pedido.status == StatusPedido.AGUARDANDO_PAGAMENTO,
                Pedido.expira_em.is_not(None),
                Pedido.expira_em <= agora,
                ~Pedido.pagamentos.any(Pagamento.status == StatusPagamento.EM_ANALISE),
            )
        )
    )
    cancelados = 0
    for pedido_id in vencidos:
        reivindicado = await db.execute(
            update(Pedido)
            .where(Pedido.id == pedido_id, Pedido.expira_em.is_not(None))
            .values(expira_em=None)
            .returning(Pedido.id)
        )
        if reivindicado.first() is None:
            continue  # outro processo já tratou este pedido
        pedido = await obter_pedido_admin(db, pedido_id)
        await _cancelar(db, pedido, None, "Prazo de pagamento expirado.", None)
        await db.commit()
        cancelados += 1
    if cancelados:
        logger.info("pedidos_expirados", quantidade=cancelados)
    return cancelados


# ------------------------------------------------------------------------------- comprovante


def _validar_comprovante(conteudo: bytes) -> str:
    """Aceita PDF ou imagem (JPG/PNG/WebP), conferindo o conteúdo real do arquivo."""
    if conteudo.startswith(b"%PDF-"):
        return ".pdf"
    try:
        with Image.open(BytesIO(conteudo)) as imagem:
            formato = imagem.format
            imagem.verify()
    except (UnidentifiedImageError, OSError) as erro:
        raise DadosInvalidosErro(
            "Envie o comprovante em PDF, JPG, PNG ou WebP.",
            detalhes=[{"campo": "arquivo", "mensagem": "Formato não aceito."}],
        ) from erro
    if formato not in FORMATOS_COMPROVANTE:
        raise DadosInvalidosErro("Envie o comprovante em PDF, JPG, PNG ou WebP.")
    return ".jpg" if formato == "JPEG" else f".{formato.lower()}"


async def enviar_comprovante(
    db: AsyncSession, usuario: Usuario, numero: str, conteudo: bytes, ctx: ContextoRequisicao
) -> Pedido:
    """O cliente informa que pagou (Pix manual/transferência): o pagamento fica EM ANÁLISE e o
    pedido deixa de expirar até o admin conferir (RN-PAG-03)."""
    pedido = await obter_pedido_do_cliente(db, usuario, numero)
    pagamento = _pagamento_atual(pedido)
    if (
        pedido.status != StatusPedido.AGUARDANDO_PAGAMENTO
        or pagamento is None
        or pagamento.provedor != "MANUAL"
    ):
        raise RegraNegocioErro(
            "Este pedido não aceita envio de comprovante.", codigo="COMPROVANTE_NAO_PERMITIDO"
        )
    if len(conteudo) > TAMANHO_MAXIMO_COMPROVANTE:
        raise DadosInvalidosErro("O comprovante deve ter no máximo 5 MB.")
    extensao = await anyio.to_thread.run_sync(_validar_comprovante, conteudo)
    nome = f"{uuid.uuid4().hex}{extensao}"
    pasta = anyio.Path(obter_configuracoes().pasta_comprovantes)
    await pasta.mkdir(parents=True, exist_ok=True)
    await (pasta / nome).write_bytes(conteudo)

    pagamento.comprovante_arquivo = nome
    pagamento.comprovante_enviado_em = agora_utc()
    pagamento.status = StatusPagamento.EM_ANALISE
    _anotar(
        db, pedido, usuario.id,
        "Comprovante de pagamento enviado. Aguardando conferência da loja.",
    )  # fmt: skip
    await auditoria.registrar(
        db, acao="COMPROVANTE_ENVIADO", usuario_id=usuario.id, entidade="pedidos",
        entidade_id=pedido.id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter_pedido_do_cliente(db, usuario, numero)


def caminho_comprovante(pagamento: Pagamento) -> Path | None:
    """Arquivo privado: fica fora da pasta pública e só sai pela rota do admin."""
    if not pagamento.comprovante_arquivo:
        return None
    pasta = obter_configuracoes().pasta_comprovantes
    return pasta / Path(pagamento.comprovante_arquivo).name


# ---------------------------------------------------------------------------------- webhook


def montar_aviso_simulado(id_pagamento: str, status: str) -> bytes:
    """Corpo do aviso no formato do gateway simulado (usado em desenvolvimento e testes)."""
    return json.dumps(
        {"id_evento": f"evt_{uuid.uuid4().hex}", "id_pagamento": id_pagamento, "status": status}
    ).encode()


def assinar(corpo: bytes, segredo: str) -> str:
    return hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()


async def processar_webhook(
    db: AsyncSession, provedor: str, corpo: bytes, assinatura: str | None
) -> str:
    """RN-PAG-05: aviso do gateway — assinatura obrigatória e processamento ÚNICO por evento."""
    segredo = obter_configuracoes().webhook_segredo
    if (
        not segredo
        or not assinatura
        or not hmac.compare_digest(assinar(corpo, segredo), assinatura)
    ):
        raise NaoAutenticadoErro("Assinatura do aviso inválida.", codigo="ASSINATURA_INVALIDA")
    try:
        dados = json.loads(corpo)
        id_evento = str(dados["id_evento"])
        id_pagamento = str(dados["id_pagamento"])
        status = str(dados["status"])
    except (ValueError, KeyError, TypeError) as erro:
        raise DadosInvalidosErro("Aviso de pagamento malformado.") from erro

    try:
        async with db.begin_nested():
            evento = EventoWebhook(provedor=provedor, id_evento=id_evento, payload=dados)
            db.add(evento)
    except IntegrityError:
        await db.rollback()
        return "duplicado"  # já processado: responde OK para o gateway parar de reenviar

    pagamento = await db.scalar(select(Pagamento).where(Pagamento.id_externo == id_pagamento))
    if pagamento is None:
        evento.erro = "Pagamento desconhecido."
        await db.commit()
        return "ignorado"
    pedido = await obter_pedido_admin(db, pagamento.pedido_id)
    if status == "APROVADO" and pedido.status == StatusPedido.AGUARDANDO_PAGAMENTO:
        await _confirmar_pagamento(db, pedido, None, "Pagamento aprovado pelo gateway.", None)
    elif status == "RECUSADO":
        atual = _pagamento_atual(pedido)
        if atual:
            atual.status = StatusPagamento.RECUSADO
    evento.processado_em = agora_utc()
    await db.commit()
    return "processado"
