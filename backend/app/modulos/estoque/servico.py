"""Regras de estoque (RN-EST-01..08).

Toda alteração de saldo passa por `movimentar`, que:
  1. altera o saldo com UM ÚNICO UPDATE condicional (atômico) — dois pedidos simultâneos nunca
     levam a mesma última unidade (RN-EST-06);
  2. registra a movimentação com saldos antes/depois (RN-EST-02).

`movimentar` NÃO faz commit: participa da transação de quem chama (ex.: criação do pedido).
"""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import ColumnElement, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.compartilhado.esquemas import ParametrosPaginacao
from app.modulos.auditoria import servico as auditoria
from app.modulos.catalogo.cache import cache_catalogo
from app.modulos.catalogo.modelos import Produto
from app.modulos.estoque.modelos import (
    TIPOS_COM_MOTIVO_OBRIGATORIO,
    TIPOS_MANUAIS,
    MovimentacaoEstoque,
    TipoMovimentacao,
)
from app.modulos.financeiro import servico as financeiro
from app.modulos.notificacoes import eventos
from app.nucleo.erros import DadosInvalidosErro, NaoEncontradoErro, RegraNegocioErro
from app.nucleo.logs import obter_logger
from app.nucleo.requisicao import ContextoRequisicao

logger = obter_logger(__name__)

FISICO = Produto.estoque_fisico
RESERVADO = Produto.estoque_reservado


@dataclass(frozen=True)
class ContaDaCompra:
    """Conta a pagar opcional gerada pela entrada de estoque (decisão da PO, Etapa 8)."""

    fornecedor_id: int | None
    vencimento_em: date


class EstoqueInsuficienteErro(RegraNegocioErro):
    codigo = "ESTOQUE_INSUFICIENTE"


@dataclass(frozen=True)
class _Efeito:
    delta_fisico: int
    delta_reservado: int


def _efeito(tipo: TipoMovimentacao, q: int) -> _Efeito:
    return {
        TipoMovimentacao.ENTRADA: _Efeito(q, 0),
        TipoMovimentacao.AJUSTE_POSITIVO: _Efeito(q, 0),
        TipoMovimentacao.DEVOLUCAO: _Efeito(q, 0),
        TipoMovimentacao.AJUSTE_NEGATIVO: _Efeito(-q, 0),
        TipoMovimentacao.PERDA: _Efeito(-q, 0),
        TipoMovimentacao.RESERVA: _Efeito(0, q),
        TipoMovimentacao.LIBERACAO_RESERVA: _Efeito(0, -q),
        TipoMovimentacao.SAIDA: _Efeito(-q, -q),
    }[tipo]


def _condicao(tipo: TipoMovimentacao, q: int) -> ColumnElement[bool]:
    """Condição para a movimentação ser permitida (avaliada dentro do próprio UPDATE)."""
    if tipo == TipoMovimentacao.RESERVA:
        return q <= FISICO - RESERVADO  # RN-EST-01: só reserva o que está disponível
    if tipo in (TipoMovimentacao.LIBERACAO_RESERVA, TipoMovimentacao.SAIDA):
        return q <= RESERVADO
    if tipo in (TipoMovimentacao.AJUSTE_NEGATIVO, TipoMovimentacao.PERDA):
        return q <= FISICO - RESERVADO  # não pode remover unidades já reservadas para pedidos
    return FISICO >= 0  # entradas sempre permitidas


async def movimentar(
    db: AsyncSession,
    produto_id: int,
    tipo: TipoMovimentacao,
    quantidade: int,
    *,
    usuario_id: int | None = None,
    motivo: str | None = None,
    pedido_id: int | None = None,
    custo_unitario_centavos: int | None = None,
    documento_referencia: str | None = None,
) -> MovimentacaoEstoque:
    """Aplica a movimentação de forma atômica e registra o histórico."""
    if quantidade <= 0:
        raise DadosInvalidosErro(
            "A quantidade deve ser maior que zero.",
            detalhes=[{"campo": "quantidade", "mensagem": "Deve ser maior que zero."}],
        )
    efeito = _efeito(tipo, quantidade)
    resultado = await db.execute(
        update(Produto)
        .where(Produto.id == produto_id, _condicao(tipo, quantidade))
        .values(
            estoque_fisico=FISICO + efeito.delta_fisico,
            estoque_reservado=RESERVADO + efeito.delta_reservado,
        )
        .returning(
            Produto.estoque_fisico,
            Produto.estoque_reservado,
            Produto.estoque_minimo,
            Produto.sku,
            Produto.nome,
        )
        .execution_options(synchronize_session=False)
    )
    linha = resultado.first()
    if linha is None:
        if await db.get(Produto, produto_id) is None:
            raise NaoEncontradoErro("Produto não encontrado.")
        raise EstoqueInsuficienteErro(_mensagem_insuficiente(tipo))

    fisico, reservado, minimo, sku, nome = linha
    movimentacao = MovimentacaoEstoque(
        produto_id=produto_id,
        tipo=tipo,
        quantidade=quantidade,
        fisico_antes=fisico - efeito.delta_fisico,
        fisico_depois=fisico,
        reservado_antes=reservado - efeito.delta_reservado,
        reservado_depois=reservado,
        custo_unitario_centavos=custo_unitario_centavos,
        pedido_id=pedido_id,
        documento_referencia=documento_referencia,
        motivo=motivo,
        usuario_id=usuario_id,
    )
    db.add(movimentacao)
    await db.flush()

    # Mantém o objeto em memória (se carregado) coerente com o banco.
    for objeto in db.identity_map.values():
        if isinstance(objeto, Produto) and objeto.id == produto_id:
            objeto.estoque_fisico = fisico
            objeto.estoque_reservado = reservado

    disponivel = fisico - reservado
    disponivel_antes = (fisico - efeito.delta_fisico) - (reservado - efeito.delta_reservado)
    if disponivel < minimo <= disponivel_antes:
        # RN-EST-07: alerta no painel + e-mail ao admin (EM-11) só quando CRUZA o mínimo.
        logger.info("estoque_abaixo_do_minimo", produto_id=produto_id, disponivel=disponivel)
        await eventos.estoque_abaixo_do_minimo(db, sku, nome, disponivel, minimo)
    cache_catalogo.limpar()
    return movimentacao


def _mensagem_insuficiente(tipo: TipoMovimentacao) -> str:
    if tipo in (TipoMovimentacao.AJUSTE_NEGATIVO, TipoMovimentacao.PERDA):
        return (
            "Quantidade maior que o estoque disponível "
            "(unidades reservadas para pedidos não podem ser baixadas)."
        )
    if tipo in (TipoMovimentacao.LIBERACAO_RESERVA, TipoMovimentacao.SAIDA):
        return "Quantidade maior que a reservada."
    return "Estoque insuficiente para esta quantidade."


async def registrar_movimentacao_manual(
    db: AsyncSession,
    *,
    produto_id: int,
    tipo: TipoMovimentacao,
    quantidade: int,
    motivo: str | None,
    custo_unitario_centavos: int | None,
    documento_referencia: str | None,
    usuario_id: int,
    ctx: ContextoRequisicao,
    conta_pagar: ContaDaCompra | None = None,
) -> MovimentacaoEstoque:
    """Movimentação lançada pelo administrador (entrada, ajuste de inventário ou perda).

    ENTRADA com custo (decisões da PO, Etapa 8):
    - atualiza o preço de custo do produto pelo CUSTO MÉDIO PONDERADO (P-12);
    - opcionalmente gera a conta a pagar ao fornecedor.
    """
    if conta_pagar is not None and (
        tipo != TipoMovimentacao.ENTRADA or not custo_unitario_centavos
    ):
        raise DadosInvalidosErro(
            "Para gerar a conta a pagar, registre uma entrada com o custo unitário.",
            detalhes=[{"campo": "custo_unitario_centavos", "mensagem": "Informe o custo."}],
        )
    if tipo not in TIPOS_MANUAIS:
        raise DadosInvalidosErro(
            "Este tipo de movimentação é gerado automaticamente pelos pedidos.",
            detalhes=[{"campo": "tipo", "mensagem": "Tipo não permitido para lançamento manual."}],
        )
    if tipo in TIPOS_COM_MOTIVO_OBRIGATORIO and not (motivo and motivo.strip()):
        raise DadosInvalidosErro(
            "Informe o motivo.",
            detalhes=[{"campo": "motivo", "mensagem": "Obrigatório para ajustes e perdas."}],
        )
    movimentacao = await movimentar(
        db,
        produto_id,
        tipo,
        quantidade,
        usuario_id=usuario_id,
        motivo=motivo,
        custo_unitario_centavos=custo_unitario_centavos
        if tipo == TipoMovimentacao.ENTRADA
        else None,
        documento_referencia=documento_referencia,
    )
    depois: dict[str, object] = {
        "tipo": tipo, "quantidade": quantidade, "fisico": movimentacao.fisico_depois,
    }  # fmt: skip
    if tipo == TipoMovimentacao.ENTRADA and custo_unitario_centavos is not None:
        produto = await db.get(Produto, produto_id)
        assert produto is not None  # noqa: S101 — a movimentação acabou de validar o produto
        novo = custo_medio_ponderado(
            movimentacao.fisico_antes, produto.preco_custo_centavos, quantidade,
            custo_unitario_centavos,
        )  # fmt: skip
        depois |= {"custo_antes": produto.preco_custo_centavos, "custo_depois": novo}
        produto.preco_custo_centavos = novo
        if conta_pagar is not None:
            await financeiro.registrar_compra(
                db, movimentacao_id=movimentacao.id,
                descricao=f"Compra de {quantidade} × {produto.sku}"
                + (f" — {documento_referencia}" if documento_referencia else ""),
                valor=quantidade * custo_unitario_centavos,
                fornecedor_id=conta_pagar.fornecedor_id, vencimento=conta_pagar.vencimento_em,
                usuario_id=usuario_id,
            )  # fmt: skip
            depois["conta_a_pagar"] = True
    await auditoria.registrar(
        db, acao="ESTOQUE_MOVIMENTADO", usuario_id=usuario_id, entidade="produtos",
        entidade_id=produto_id, depois=depois, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return movimentacao


def custo_medio_ponderado(
    estoque_antes: int, custo_atual: int, quantidade: int, custo_entrada: int
) -> int:
    """P-12: (estoque × custo atual + entrada × custo da entrada) ÷ estoque total.

    Sem estoque anterior (ou saldo negativo por ajuste), vale o custo da entrada.
    """
    if estoque_antes <= 0:
        return custo_entrada
    total = estoque_antes * custo_atual + quantidade * custo_entrada
    return round(total / (estoque_antes + quantidade))


async def listar_movimentacoes(
    db: AsyncSession,
    paginacao: ParametrosPaginacao,
    *,
    produto_id: int | None = None,
    tipo: str | None = None,
) -> tuple[list[tuple[MovimentacaoEstoque, str, str]], int]:
    filtros = []
    if produto_id is not None:
        filtros.append(MovimentacaoEstoque.produto_id == produto_id)
    if tipo:
        filtros.append(MovimentacaoEstoque.tipo == tipo)
    total = await db.scalar(select(func.count(MovimentacaoEstoque.id)).where(*filtros)) or 0
    linhas = await db.execute(
        select(MovimentacaoEstoque, Produto.sku, Produto.nome)
        .join(Produto, Produto.id == MovimentacaoEstoque.produto_id)
        .where(*filtros)
        .order_by(MovimentacaoEstoque.id.desc())
        .offset(paginacao.deslocamento)
        .limit(paginacao.tamanho)
    )
    return [(m, sku, nome) for m, sku, nome in linhas], total


async def produtos_abaixo_do_minimo(db: AsyncSession, limite: int = 100) -> list[Produto]:
    """RN-EST-07: produtos ativos com disponível abaixo do estoque mínimo."""
    return list(
        await db.scalars(
            select(Produto)
            .where(Produto.eh_ativo.is_(True), Produto.estoque_minimo > FISICO - RESERVADO)
            .options(selectinload(Produto.categoria), selectinload(Produto.marca))
            .order_by((FISICO - RESERVADO) - Produto.estoque_minimo, Produto.nome)
            .limit(limite)
        )
    )
