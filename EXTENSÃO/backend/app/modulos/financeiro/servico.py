"""Regras do financeiro (RF-ADM-13..17 · RN-FIN-01..08).

Decisões da PO (11/11/2026): custo médio ponderado (P-12, em `estoque.servico`); impostos por
percentual estimado só para a DRE gerencial; "gerar conta a pagar" opcional na entrada de
estoque; recorrência mensal mantém 3 ocorrências à frente.
"""

import calendar
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.datas import FUSO_BRASILIA, data_local, hoje_local
from app.compartilhado.esquemas import ParametrosPaginacao
from app.modulos.auditoria import servico as auditoria
from app.modulos.financeiro.modelos import (
    CategoriaFinanceira,
    CodigoCategoria,
    Fornecedor,
    GrupoDre,
    Lancamento,
    Recorrencia,
    StatusLancamento,
    TipoCategoria,
    TipoLancamento,
)
from app.modulos.pedidos.modelos import ItemPedido, Pagamento, Pedido, StatusPedido
from app.modulos.posvenda.modelos import (
    DestinoItemDevolvido,
    Devolucao,
    ItemDevolucao,
    StatusDevolucao,
)
from app.nucleo.erros import DadosInvalidosErro, NaoEncontradoErro, RegraNegocioErro
from app.nucleo.requisicao import ContextoRequisicao

OCORRENCIAS_A_FRENTE = 3  # decisão da PO: recorrência mensal mantém 3 meses à frente

# Carga inicial do plano de contas (doc 04 §6). O admin pode criar outras e desativar as que
# não têm código de sistema.
_R, _D, _C, _G = TipoCategoria.RECEITA, TipoCategoria.DESPESA, CodigoCategoria, GrupoDre
PLANO_PADRAO: list[tuple[str, TipoCategoria, GrupoDre, CodigoCategoria | None]] = [
    ("Venda de produtos", _R, _G.RECEITA_BRUTA, _C.VENDA_PRODUTOS),
    ("Frete cobrado", _R, _G.RECEITA_BRUTA, _C.FRETE_COBRADO),
    ("Outras receitas", _R, _G.OUTRAS_RECEITAS, None),
    ("Devoluções", _D, _G.DEDUCOES, _C.DEVOLUCOES),
    ("Impostos sobre vendas", _D, _G.DEDUCOES, _C.IMPOSTOS),
    ("CMV (ajustes)", _D, _G.CMV, None),
    ("Frete pago", _D, _G.DESPESAS_OPERACIONAIS, _C.FRETE_PAGO),
    ("Taxas de pagamento", _D, _G.DESPESAS_FINANCEIRAS, _C.TAXAS_PAGAMENTO),
    ("Aluguel", _D, _G.DESPESAS_OPERACIONAIS, None),
    ("Energia", _D, _G.DESPESAS_OPERACIONAIS, None),
    ("Internet/Telefone", _D, _G.DESPESAS_OPERACIONAIS, None),
    ("Salários", _D, _G.DESPESAS_OPERACIONAIS, None),
    ("Pró-labore", _D, _G.DESPESAS_OPERACIONAIS, None),
    ("Marketing", _D, _G.DESPESAS_OPERACIONAIS, None),
    ("Compra de mercadorias", _D, _G.FORA_DA_DRE, _C.COMPRA_MERCADORIAS),
    ("Tarifas bancárias", _D, _G.DESPESAS_FINANCEIRAS, None),
    ("Outras despesas", _D, _G.DESPESAS_OPERACIONAIS, None),
]  # fmt: skip


class LancamentoNaoPermitidoErro(RegraNegocioErro):
    codigo = "LANCAMENTO_NAO_PERMITIDO"


# ------------------------------------------------------------------------------ plano de contas


async def garantir_plano_de_contas(db: AsyncSession) -> None:
    """Cria a carga inicial uma única vez (tabela vazia). Não faz commit."""
    if await db.scalar(select(func.count(CategoriaFinanceira.id))):
        return
    try:
        # Duas requisições simultâneas num banco novo: só uma cria; a outra segue em frente.
        async with db.begin_nested():
            for nome, tipo, grupo, codigo in PLANO_PADRAO:
                db.add(
                    CategoriaFinanceira(
                        nome=nome, tipo=tipo, grupo_dre=grupo, codigo_sistema=codigo
                    )
                )
    except IntegrityError:
        return


async def categoria_por_codigo(db: AsyncSession, codigo: CodigoCategoria) -> CategoriaFinanceira:
    await garantir_plano_de_contas(db)
    categoria = await db.scalar(
        select(CategoriaFinanceira).where(CategoriaFinanceira.codigo_sistema == codigo)
    )
    if categoria is None:  # admin não pode apagar essas, mas o banco pode ter sido editado à mão
        nome, tipo, grupo, _ = next(c for c in PLANO_PADRAO if c[3] == codigo)
        categoria = CategoriaFinanceira(
            nome=f"{nome} (sistema)", tipo=tipo, grupo_dre=grupo, codigo_sistema=codigo
        )
        db.add(categoria)
        await db.flush()
    return categoria


# --------------------------------------------------------------------- lançamentos automáticos


async def _automatico(
    db: AsyncSession, *, chave: str, tipo: TipoLancamento, codigo: CodigoCategoria,
    descricao: str, valor: int, dia: date, pedido_id: int | None,
    fornecedor_id: int | None = None, pago: bool = True, vencimento: date | None = None,
) -> Lancamento | None:  # fmt: skip
    """Cria (ou atualiza o valor de) um lançamento automático — idempotente pela chave."""
    existente = await db.scalar(select(Lancamento).where(Lancamento.chave_automatica == chave))
    if valor <= 0:
        if existente and existente.status != StatusLancamento.CANCELADA:
            existente.status = StatusLancamento.CANCELADA
            existente.motivo_cancelamento = "Valor zerado pela operação de origem."
        return existente
    if existente is not None:
        if existente.status != StatusLancamento.CANCELADA:
            existente.valor_centavos = valor
            if existente.status == StatusLancamento.PAGA:
                existente.valor_pago_centavos = valor
        return existente
    categoria = await categoria_por_codigo(db, codigo)
    lancamento = Lancamento(
        tipo=tipo, descricao=descricao[:200], categoria_id=categoria.id, pedido_id=pedido_id,
        fornecedor_id=fornecedor_id, valor_centavos=valor, competencia_em=dia,
        vencimento_em=vencimento or dia, pago_em=dia if pago else None,
        valor_pago_centavos=valor if pago else None,
        status=StatusLancamento.PAGA if pago else StatusLancamento.ABERTA,
        recorrencia=Recorrencia.NENHUMA, eh_automatico=True, chave_automatica=chave,
    )  # fmt: skip
    db.add(lancamento)
    await db.flush()
    return lancamento


async def registrar_venda(db: AsyncSession, pedido: Pedido) -> None:
    """RN-FIN-02: pedido pago gera a conta a receber já liquidada (produtos e frete separados,
    para a DRE) e a taxa do gateway como despesa (RN-FIN-03)."""
    if pedido.eh_teste or pedido.pago_em is None:
        return  # RN-ADM-03: compras de teste não entram nos números
    dia = data_local(pedido.pago_em)
    frete = pedido.frete_centavos
    await _automatico(
        db, chave=f"pedido:{pedido.id}:produtos", tipo=TipoLancamento.RECEBER,
        codigo=CodigoCategoria.VENDA_PRODUTOS, descricao=f"Venda — pedido {pedido.numero}",
        valor=pedido.total_centavos - frete, dia=dia, pedido_id=pedido.id,
    )  # fmt: skip
    await _automatico(
        db, chave=f"pedido:{pedido.id}:frete", tipo=TipoLancamento.RECEBER,
        codigo=CodigoCategoria.FRETE_COBRADO, descricao=f"Frete cobrado — pedido {pedido.numero}",
        valor=frete, dia=dia, pedido_id=pedido.id,
    )  # fmt: skip
    taxa = int(
        await db.scalar(
            select(func.coalesce(func.sum(Pagamento.taxa_centavos), 0)).where(
                Pagamento.pedido_id == pedido.id
            )
        )
        or 0
    )
    await _automatico(
        db, chave=f"pedido:{pedido.id}:taxa", tipo=TipoLancamento.PAGAR,
        codigo=CodigoCategoria.TAXAS_PAGAMENTO,
        descricao=f"Taxa do meio de pagamento — pedido {pedido.numero}", valor=taxa, dia=dia,
        pedido_id=pedido.id,
    )  # fmt: skip


async def registrar_frete_pago(db: AsyncSession, pedido: Pedido, custo: int | None) -> None:
    """RN-FIN-03 / RN-FRE-03: custo real da etiqueta como despesa do pedido."""
    if pedido.eh_teste or custo is None:
        return
    await _automatico(
        db, chave=f"pedido:{pedido.id}:frete_pago", tipo=TipoLancamento.PAGAR,
        codigo=CodigoCategoria.FRETE_PAGO, descricao=f"Etiqueta de envio — pedido {pedido.numero}",
        valor=custo, dia=hoje_local(), pedido_id=pedido.id,
    )  # fmt: skip


async def registrar_estorno(db: AsyncSession, pedido: Pedido, estorno_id: int, valor: int) -> None:
    """RN-FIN-04: estorno é devolução de receita (dedução na DRE) e saída de caixa."""
    if pedido.eh_teste:
        return
    await _automatico(
        db, chave=f"estorno:{estorno_id}", tipo=TipoLancamento.PAGAR,
        codigo=CodigoCategoria.DEVOLUCOES, descricao=f"Estorno ao cliente — pedido {pedido.numero}",
        valor=valor, dia=hoje_local(), pedido_id=pedido.id,
    )  # fmt: skip


async def registrar_compra(
    db: AsyncSession, *, movimentacao_id: int, descricao: str, valor: int,
    fornecedor_id: int | None, vencimento: date, usuario_id: int,
) -> Lancamento | None:  # fmt: skip
    """Decisão da PO: a entrada de estoque pode gerar a conta a pagar ao fornecedor."""
    lancamento = await _automatico(
        db, chave=f"entrada:{movimentacao_id}", tipo=TipoLancamento.PAGAR,
        codigo=CodigoCategoria.COMPRA_MERCADORIAS, descricao=descricao, valor=valor,
        dia=hoje_local(), pedido_id=None, fornecedor_id=fornecedor_id, pago=False,
        vencimento=vencimento,
    )  # fmt: skip
    if lancamento is not None:
        lancamento.usuario_id = usuario_id
    return lancamento


async def sincronizar_vendas(db: AsyncSession, limite: int = 200) -> int:
    """Recupera pedidos pagos sem lançamento (ex.: pagos antes da Etapa 8). Idempotente."""
    sem_lancamento = (
        ~select(Lancamento.id)
        .where(Lancamento.chave_automatica == func.concat("pedido:", Pedido.id, ":produtos"))
        .exists()
    )
    pedidos = list(
        await db.scalars(
            select(Pedido)
            .where(Pedido.pago_em.is_not(None), Pedido.eh_teste.is_(False), sem_lancamento)
            .limit(limite)
        )
    )
    for pedido in pedidos:
        await registrar_venda(db, pedido)
    if pedidos:
        await db.commit()
    return len(pedidos)


# ---------------------------------------------------------------------- lançamentos manuais


@dataclass
class DadosLancamento:
    tipo: TipoLancamento
    descricao: str
    categoria_id: int
    valor_centavos: int
    vencimento_em: date
    competencia_em: date | None
    fornecedor_id: int | None
    recorrencia: Recorrencia
    observacao: str | None


async def _validar_categoria(
    db: AsyncSession, categoria_id: int, tipo: TipoLancamento
) -> CategoriaFinanceira:
    categoria = await db.get(CategoriaFinanceira, categoria_id)
    if categoria is None or not categoria.eh_ativo:
        raise DadosInvalidosErro(
            "Categoria inválida.", detalhes=[{"campo": "categoria_id", "mensagem": "Inválida."}]
        )
    esperado = TipoCategoria.RECEITA if tipo == TipoLancamento.RECEBER else TipoCategoria.DESPESA
    if categoria.tipo != esperado:
        raise DadosInvalidosErro(
            "A categoria não combina com o tipo do lançamento.",
            detalhes=[{"campo": "categoria_id", "mensagem": "Use uma categoria de "
                       f"{'receita' if esperado == TipoCategoria.RECEITA else 'despesa'}."}],
        )  # fmt: skip
    return categoria


async def _validar_fornecedor(db: AsyncSession, fornecedor_id: int | None) -> None:
    if fornecedor_id is not None and await db.get(Fornecedor, fornecedor_id) is None:
        raise DadosInvalidosErro(
            "Fornecedor inválido.", detalhes=[{"campo": "fornecedor_id", "mensagem": "Inválido."}]
        )


async def criar_lancamento(
    db: AsyncSession, dados: DadosLancamento, usuario_id: int, ctx: ContextoRequisicao
) -> Lancamento:
    await garantir_plano_de_contas(db)
    await _validar_categoria(db, dados.categoria_id, dados.tipo)
    await _validar_fornecedor(db, dados.fornecedor_id)
    mensal = dados.recorrencia == Recorrencia.MENSAL
    lancamento = Lancamento(
        tipo=dados.tipo, descricao=dados.descricao, categoria_id=dados.categoria_id,
        fornecedor_id=dados.fornecedor_id, valor_centavos=dados.valor_centavos,
        competencia_em=dados.competencia_em or dados.vencimento_em,
        vencimento_em=dados.vencimento_em, status=StatusLancamento.ABERTA,
        recorrencia=dados.recorrencia, recorrencia_ativa=mensal, observacao=dados.observacao,
        usuario_id=usuario_id,
    )  # fmt: skip
    db.add(lancamento)
    await db.flush()
    if mensal:
        await _completar_recorrencia(db, lancamento)
    await auditoria.registrar(
        db, acao="LANCAMENTO_CRIADO", usuario_id=usuario_id, entidade="lancamentos_financeiros",
        entidade_id=lancamento.id,
        depois={"tipo": dados.tipo, "valor": dados.valor_centavos,
                "recorrencia": dados.recorrencia},
        ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter(db, lancamento.id)


async def obter(db: AsyncSession, lancamento_id: int) -> Lancamento:
    lancamento = await db.get(Lancamento, lancamento_id, populate_existing=True)
    if lancamento is None:
        raise NaoEncontradoErro("Lançamento não encontrado.")
    return lancamento


def _exigir_aberto(lancamento: Lancamento) -> None:
    if lancamento.status != StatusLancamento.ABERTA:
        raise LancamentoNaoPermitidoErro("Só é possível alterar lançamentos em aberto.")


async def editar_lancamento(
    db: AsyncSession, lancamento_id: int, dados: DadosLancamento, usuario_id: int,
    ctx: ContextoRequisicao,
) -> Lancamento:  # fmt: skip
    lancamento = await obter(db, lancamento_id)
    _exigir_aberto(lancamento)
    if lancamento.eh_automatico:
        raise LancamentoNaoPermitidoErro("Lançamentos automáticos não podem ser editados.")
    await _validar_categoria(db, dados.categoria_id, TipoLancamento(lancamento.tipo))
    await _validar_fornecedor(db, dados.fornecedor_id)
    antes = {"valor": lancamento.valor_centavos, "vencimento": str(lancamento.vencimento_em)}
    lancamento.descricao = dados.descricao
    lancamento.categoria_id = dados.categoria_id
    lancamento.fornecedor_id = dados.fornecedor_id
    lancamento.valor_centavos = dados.valor_centavos
    lancamento.vencimento_em = dados.vencimento_em
    lancamento.competencia_em = dados.competencia_em or dados.vencimento_em
    lancamento.observacao = dados.observacao
    await auditoria.registrar(
        db, acao="LANCAMENTO_EDITADO", usuario_id=usuario_id, entidade="lancamentos_financeiros",
        entidade_id=lancamento.id, antes=antes,
        depois={"valor": dados.valor_centavos, "vencimento": str(dados.vencimento_em)}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter(db, lancamento_id)


async def baixar(
    db: AsyncSession, lancamento_id: int, pago_em: date, valor_pago: int | None, usuario_id: int,
    ctx: ContextoRequisicao,
) -> Lancamento:  # fmt: skip
    """Registra o pagamento/recebimento (data de caixa — RN-FIN-06). O valor pago pode diferir
    do previsto (juros, multa, desconto)."""
    lancamento = await obter(db, lancamento_id)
    _exigir_aberto(lancamento)
    if pago_em > hoje_local():
        raise DadosInvalidosErro(
            "A data do pagamento não pode estar no futuro.",
            detalhes=[{"campo": "pago_em", "mensagem": "Data no futuro."}],
        )
    lancamento.status = StatusLancamento.PAGA
    lancamento.pago_em = pago_em
    lancamento.valor_pago_centavos = (
        valor_pago if valor_pago is not None else lancamento.valor_centavos
    )
    await auditoria.registrar(
        db, acao="LANCAMENTO_BAIXADO", usuario_id=usuario_id, entidade="lancamentos_financeiros",
        entidade_id=lancamento.id,
        depois={"pago_em": str(pago_em), "valor_pago": lancamento.valor_pago_centavos}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter(db, lancamento_id)


async def cancelar(
    db: AsyncSession, lancamento_id: int, motivo: str, usuario_id: int, ctx: ContextoRequisicao
) -> Lancamento:
    """RN-FIN-08: nunca exclui — cancela com motivo. Desfaz também uma baixa (estorno)."""
    lancamento = await obter(db, lancamento_id)
    if lancamento.status == StatusLancamento.CANCELADA:
        raise LancamentoNaoPermitidoErro("Este lançamento já está cancelado.")
    if lancamento.eh_automatico:
        raise LancamentoNaoPermitidoErro(
            "Lançamentos automáticos acompanham o pedido: cancele ou estorne pelo pedido."
        )
    antes = lancamento.status
    lancamento.status = StatusLancamento.CANCELADA
    lancamento.motivo_cancelamento = motivo
    await auditoria.registrar(
        db, acao="LANCAMENTO_CANCELADO", usuario_id=usuario_id,
        entidade="lancamentos_financeiros", entidade_id=lancamento.id, antes={"status": antes},
        depois={"motivo": motivo}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter(db, lancamento_id)


# --------------------------------------------------------------------------- recorrência


def somar_meses(base: date, meses: int, dia: int) -> date:
    """Mesmo dia do mês; em meses mais curtos, o último dia (ex.: 31 → 28/02)."""
    total = base.month - 1 + meses
    ano, mes = base.year + total // 12, total % 12 + 1
    return date(ano, mes, min(dia, calendar.monthrange(ano, mes)[1]))


async def _completar_recorrencia(db: AsyncSession, origem: Lancamento) -> int:
    """Mantém OCORRENCIAS_A_FRENTE ocorrências futuras (vencimento > hoje)."""
    serie = list(
        await db.scalars(
            select(Lancamento)
            .where(or_(Lancamento.id == origem.id, Lancamento.lancamento_origem_id == origem.id))
            .order_by(Lancamento.vencimento_em)
        )
    )
    hoje = hoje_local()
    futuras = [x for x in serie if x.vencimento_em > hoje]
    ultima = serie[-1]
    criadas = 0
    passo = 1
    while len(futuras) + criadas < OCORRENCIAS_A_FRENTE:
        vencimento = somar_meses(ultima.vencimento_em, passo, origem.vencimento_em.day)
        competencia = somar_meses(ultima.competencia_em, passo, origem.competencia_em.day)
        passo += 1
        db.add(
            Lancamento(
                tipo=origem.tipo, descricao=origem.descricao, categoria_id=origem.categoria_id,
                fornecedor_id=origem.fornecedor_id, valor_centavos=origem.valor_centavos,
                competencia_em=competencia, vencimento_em=vencimento,
                status=StatusLancamento.ABERTA, recorrencia=Recorrencia.MENSAL,
                lancamento_origem_id=origem.id, observacao=origem.observacao,
                usuario_id=origem.usuario_id,
            )
        )  # fmt: skip
        if vencimento > hoje:
            criadas += 1
    await db.flush()
    return criadas


async def manter_recorrencias(db: AsyncSession) -> int:
    """Tarefa automática: completa as séries mensais ativas."""
    origens = list(
        await db.scalars(
            select(Lancamento).where(
                Lancamento.recorrencia_ativa.is_(True), Lancamento.lancamento_origem_id.is_(None)
            )
        )
    )
    criadas = 0
    for origem in origens:
        criadas += await _completar_recorrencia(db, origem)
    if criadas:
        await db.commit()
    return criadas


async def encerrar_recorrencia(
    db: AsyncSession, lancamento_id: int, usuario_id: int, ctx: ContextoRequisicao
) -> Lancamento:
    """Para de gerar novas ocorrências e cancela as futuras ainda em aberto."""
    lancamento = await obter(db, lancamento_id)
    origem_id = lancamento.lancamento_origem_id or lancamento.id
    origem = await obter(db, origem_id)
    if not origem.recorrencia_ativa:
        raise LancamentoNaoPermitidoErro("Esta recorrência já está encerrada.")
    origem.recorrencia_ativa = False
    hoje = hoje_local()
    futuras = await db.scalars(
        select(Lancamento).where(
            Lancamento.lancamento_origem_id == origem_id,
            Lancamento.status == StatusLancamento.ABERTA,
            Lancamento.vencimento_em > hoje,
        )
    )
    for futura in futuras:
        futura.status = StatusLancamento.CANCELADA
        futura.motivo_cancelamento = "Recorrência encerrada."
    await auditoria.registrar(
        db, acao="RECORRENCIA_ENCERRADA", usuario_id=usuario_id,
        entidade="lancamentos_financeiros", entidade_id=origem_id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await obter(db, lancamento_id)


# --------------------------------------------------------------------------------- consultas


@dataclass
class FiltroLancamentos:
    tipo: str | None = None
    situacao: str | None = None  # ABERTA | VENCIDA | PAGA | CANCELADA
    categoria_id: int | None = None
    fornecedor_id: int | None = None
    vencimento_de: date | None = None
    vencimento_ate: date | None = None
    busca: str | None = None


def _filtros(filtro: FiltroLancamentos) -> list[Any]:
    hoje = hoje_local()
    condicoes: list[Any] = []
    if filtro.tipo:
        condicoes.append(Lancamento.tipo == filtro.tipo)
    if filtro.situacao == "VENCIDA":
        condicoes += [Lancamento.status == StatusLancamento.ABERTA, Lancamento.vencimento_em < hoje]
    elif filtro.situacao == "ABERTA":
        condicoes += [
            Lancamento.status == StatusLancamento.ABERTA,
            Lancamento.vencimento_em >= hoje,
        ]
    elif filtro.situacao:
        condicoes.append(Lancamento.status == filtro.situacao)
    if filtro.categoria_id:
        condicoes.append(Lancamento.categoria_id == filtro.categoria_id)
    if filtro.fornecedor_id:
        condicoes.append(Lancamento.fornecedor_id == filtro.fornecedor_id)
    if filtro.vencimento_de:
        condicoes.append(Lancamento.vencimento_em >= filtro.vencimento_de)
    if filtro.vencimento_ate:
        condicoes.append(Lancamento.vencimento_em <= filtro.vencimento_ate)
    if filtro.busca and (termo := filtro.busca.strip()):
        condicoes.append(Lancamento.descricao.icontains(termo, autoescape=True))
    return condicoes


async def listar(
    db: AsyncSession, paginacao: ParametrosPaginacao, filtro: FiltroLancamentos
) -> tuple[list[Lancamento], int]:
    condicoes = _filtros(filtro)
    total = await db.scalar(select(func.count(Lancamento.id)).where(*condicoes)) or 0
    consulta: Select[Lancamento] = (
        select(Lancamento)
        .where(*condicoes)
        .order_by(Lancamento.vencimento_em.desc(), Lancamento.id.desc())
        .offset(paginacao.deslocamento)
        .limit(paginacao.tamanho)
    )
    return list(await db.scalars(consulta)), total


async def resumo(db: AsyncSession) -> dict[str, int]:
    """Totais em aberto (a vencer e vencidos) por tipo — cabeçalho da tela."""
    hoje = hoje_local()
    resultado: dict[str, int] = {}
    for tipo in TipoLancamento:
        for nome, condicao in (
            ("a_vencer", Lancamento.vencimento_em >= hoje),
            ("vencido", Lancamento.vencimento_em < hoje),
        ):
            valor = await db.scalar(
                select(func.coalesce(func.sum(Lancamento.valor_centavos), 0)).where(
                    Lancamento.tipo == tipo, Lancamento.status == StatusLancamento.ABERTA,
                    condicao,
                )
            )  # fmt: skip
            resultado[f"{tipo.lower()}_{nome}_centavos"] = int(valor or 0)
    return resultado


async def contas_vencendo(db: AsyncSession, dias: int) -> list[Lancamento]:
    """EM-13: contas a PAGAR vencidas ou que vencem nos próximos `dias`."""
    limite = hoje_local() + timedelta(days=dias)
    return list(
        await db.scalars(
            select(Lancamento)
            .where(
                Lancamento.tipo == TipoLancamento.PAGAR,
                Lancamento.status == StatusLancamento.ABERTA,
                Lancamento.vencimento_em <= limite,
            )
            .order_by(Lancamento.vencimento_em)
            .limit(100)
        )
    )


# ----------------------------------------------------------------------------- fluxo de caixa


def _chave_periodo(dia: date, agrupar: str) -> str:
    return dia.strftime("%Y-%m") if agrupar == "mes" else dia.isoformat()


async def fluxo_de_caixa(db: AsyncSession, inicio: date, fim: date, agrupar: str) -> dict[str, Any]:
    """RF-ADM-15: realizado (data do pagamento) e previsto (vencimento) — RN-FIN-06."""
    if fim < inicio:
        raise DadosInvalidosErro("A data final deve ser depois da inicial.")
    sinal = {TipoLancamento.RECEBER: 1, TipoLancamento.PAGAR: -1}

    def valor_pago() -> Any:
        return func.coalesce(Lancamento.valor_pago_centavos, Lancamento.valor_centavos)

    saldo_inicial = 0
    for tipo in TipoLancamento:
        anterior = await db.scalar(
            select(func.coalesce(func.sum(valor_pago()), 0)).where(
                Lancamento.status == StatusLancamento.PAGA, Lancamento.tipo == tipo,
                Lancamento.pago_em < inicio,
            )
        )  # fmt: skip
        saldo_inicial += sinal[tipo] * int(anterior or 0)

    periodos: dict[str, dict[str, int]] = {}

    def periodo(dia: date) -> dict[str, int]:
        return periodos.setdefault(
            _chave_periodo(dia, agrupar),
            {"entradas_realizadas": 0, "saidas_realizadas": 0,
             "entradas_previstas": 0, "saidas_previstas": 0},
        )  # fmt: skip

    realizados = await db.execute(
        select(Lancamento.tipo, Lancamento.pago_em, valor_pago()).where(
            Lancamento.status == StatusLancamento.PAGA,
            Lancamento.pago_em >= inicio, Lancamento.pago_em <= fim,
        )
    )  # fmt: skip
    for tipo, dia, valor in realizados:
        chave = "entradas_realizadas" if tipo == TipoLancamento.RECEBER else "saidas_realizadas"
        periodo(dia)[chave] += int(valor)
    previstos = await db.execute(
        select(Lancamento.tipo, Lancamento.vencimento_em, Lancamento.valor_centavos).where(
            Lancamento.status == StatusLancamento.ABERTA,
            Lancamento.vencimento_em >= inicio, Lancamento.vencimento_em <= fim,
        )
    )  # fmt: skip
    for tipo_previsto, dia, valor in previstos:
        chave = (
            "entradas_previstas" if tipo_previsto == TipoLancamento.RECEBER else "saidas_previstas"
        )
        periodo(dia)[chave] += int(valor)

    saldo = saldo_inicial
    linhas = []
    for chave in sorted(periodos):
        p = periodos[chave]
        saldo += (
            p["entradas_realizadas"] - p["saidas_realizadas"]
            + p["entradas_previstas"] - p["saidas_previstas"]
        )  # fmt: skip
        linhas.append({"periodo": chave, **p, "saldo_acumulado": saldo})
    # Contas em aberto e já vencidas antes do início: aparecem à parte (não somem do previsto).
    atrasado = await db.execute(
        select(Lancamento.tipo, func.coalesce(func.sum(Lancamento.valor_centavos), 0))
        .where(Lancamento.status == StatusLancamento.ABERTA, Lancamento.vencimento_em < inicio)
        .group_by(Lancamento.tipo)
    )
    atrasos = {t: int(v) for t, v in atrasado}
    return {
        "inicio": inicio, "fim": fim, "agrupamento": agrupar, "saldo_inicial": saldo_inicial,
        "saldo_final": saldo, "periodos": linhas,
        "receber_atrasado_centavos": atrasos.get(TipoLancamento.RECEBER, 0),
        "pagar_atrasado_centavos": atrasos.get(TipoLancamento.PAGAR, 0),
    }  # fmt: skip


# ------------------------------------------------------------------------------------- DRE


CUSTO_VENDIDO = ItemPedido.custo_unitario_centavos * ItemPedido.quantidade
CUSTO_DEVOLVIDO = ItemPedido.custo_unitario_centavos * ItemDevolucao.quantidade


def _percentual(pontos_base: int) -> str:
    return f"{pontos_base / 100:.2f}%".replace(".", ",")


async def _cmv(db: AsyncSession, inicio: date, fim: date) -> int:
    """CMV = custo (snapshot) × quantidade dos pedidos pagos no período (RN-FIN-02), menos os
    itens que voltaram ao estoque vendável (cancelamento pago ou devolução em bom estado)."""

    def limite(dia: date) -> datetime:
        return datetime.combine(dia, time.min, FUSO_BRASILIA)

    de, ate = limite(inicio), limite(fim + timedelta(days=1))
    vendido = await db.scalar(
        select(func.coalesce(func.sum(CUSTO_VENDIDO), 0))
        .join(Pedido, Pedido.id == ItemPedido.pedido_id)
        .where(Pedido.pago_em >= de, Pedido.pago_em < ate, Pedido.eh_teste.is_(False))
    )  # fmt: skip
    # Pedido pago e cancelado antes do envio: o produto nunca saiu (volta todo o custo).
    cancelado = await db.scalar(
        select(func.coalesce(func.sum(CUSTO_VENDIDO), 0))
        .join(Pedido, Pedido.id == ItemPedido.pedido_id)
        .where(
            Pedido.pago_em.is_not(None), Pedido.status == StatusPedido.CANCELADO,
            Pedido.cancelado_em >= de, Pedido.cancelado_em < ate, Pedido.eh_teste.is_(False),
        )
    )  # fmt: skip
    devolvido = await db.scalar(
        select(func.coalesce(func.sum(CUSTO_DEVOLVIDO), 0))
        .select_from(ItemDevolucao)
        .join(Devolucao, Devolucao.id == ItemDevolucao.devolucao_id)
        .join(ItemPedido, ItemPedido.id == ItemDevolucao.item_pedido_id)
        .where(
            ItemDevolucao.destino == DestinoItemDevolvido.VENDAVEL,
            Devolucao.status.in_((StatusDevolucao.PRODUTO_RECEBIDO, StatusDevolucao.ESTORNADA)),
            Devolucao.recebido_em >= de, Devolucao.recebido_em < ate,
        )
    )  # fmt: skip
    return int(vendido or 0) - int(cancelado or 0) - int(devolvido or 0)


async def dre(
    db: AsyncSession, inicio: date, fim: date, aliquota_imposto_bp: int
) -> dict[str, Any]:
    """RF-ADM-16: DRE gerencial pelo regime de COMPETÊNCIA (RN-FIN-06).

    Impostos: com alíquota estimada (decisão da PO), a DRE usa a estimativa sobre a receita
    bruta e ignora as guias lançadas na categoria de impostos (que seguem no caixa).
    """
    await garantir_plano_de_contas(db)
    linhas = await db.execute(
        select(CategoriaFinanceira.grupo_dre, CategoriaFinanceira.codigo_sistema,
               CategoriaFinanceira.nome, Lancamento.tipo, func.sum(Lancamento.valor_centavos))
        .join(CategoriaFinanceira, CategoriaFinanceira.id == Lancamento.categoria_id)
        .where(
            Lancamento.status != StatusLancamento.CANCELADA,
            Lancamento.competencia_em >= inicio, Lancamento.competencia_em <= fim,
        )
        .group_by(CategoriaFinanceira.grupo_dre, CategoriaFinanceira.codigo_sistema,
                  CategoriaFinanceira.nome, Lancamento.tipo)
    )  # fmt: skip
    grupos: dict[str, list[dict[str, Any]]] = {g: [] for g in GrupoDre}
    impostos_lancados = 0
    for grupo, codigo, nome, tipo, total in linhas:
        valor = int(total or 0)
        # Receita lançada como "pagar" (ou o contrário) inverte o sinal dentro do grupo.
        receita = grupo in (GrupoDre.RECEITA_BRUTA, GrupoDre.OUTRAS_RECEITAS)
        if (tipo == TipoLancamento.RECEBER) != receita:
            valor = -valor
        if codigo == CodigoCategoria.IMPOSTOS:
            impostos_lancados += valor
            if aliquota_imposto_bp > 0:
                continue
        grupos[grupo].append({"categoria": nome, "valor_centavos": valor})

    def soma(grupo: GrupoDre) -> int:
        return sum(x["valor_centavos"] for x in grupos[grupo])

    receita_bruta = soma(GrupoDre.RECEITA_BRUTA)
    impostos_estimados = round(receita_bruta * aliquota_imposto_bp / 10_000)
    if aliquota_imposto_bp > 0 and impostos_estimados:
        grupos[GrupoDre.DEDUCOES].append(
            {"categoria": f"Impostos estimados ({_percentual(aliquota_imposto_bp)})",
             "valor_centavos": impostos_estimados}
        )  # fmt: skip
    deducoes = soma(GrupoDre.DEDUCOES)
    receita_liquida = receita_bruta - deducoes
    cmv = await _cmv(db, inicio, fim) + soma(GrupoDre.CMV)
    lucro_bruto = receita_liquida - cmv
    despesas_operacionais = soma(GrupoDre.DESPESAS_OPERACIONAIS)
    despesas_financeiras = soma(GrupoDre.DESPESAS_FINANCEIRAS)
    outras_receitas = soma(GrupoDre.OUTRAS_RECEITAS)
    resultado = lucro_bruto - despesas_operacionais - despesas_financeiras + outras_receitas
    return {
        "inicio": inicio, "fim": fim,
        "receita_bruta": receita_bruta, "deducoes": deducoes, "receita_liquida": receita_liquida,
        "cmv": cmv, "lucro_bruto": lucro_bruto,
        # RN-FIN-07: margem = (líquido − custo) ÷ líquido
        "margem_bruta_bp": (
            round(lucro_bruto * 10_000 / receita_liquida) if receita_liquida else None
        ),
        "despesas_operacionais": despesas_operacionais,
        "despesas_financeiras": despesas_financeiras, "outras_receitas": outras_receitas,
        "resultado": resultado,
        "detalhes": {g.value: grupos[g] for g in GrupoDre if g != GrupoDre.FORA_DA_DRE},
        "impostos_estimados": aliquota_imposto_bp > 0,
        "impostos_lancados_fora_da_dre": impostos_lancados if aliquota_imposto_bp > 0 else 0,
    }  # fmt: skip


# ------------------------------------------------------------------------- cadastros simples


async def listar_categorias(db: AsyncSession) -> list[CategoriaFinanceira]:
    await garantir_plano_de_contas(db)
    await db.commit()
    return list(
        await db.scalars(
            select(CategoriaFinanceira).order_by(
                CategoriaFinanceira.tipo.desc(), CategoriaFinanceira.nome
            )
        )
    )


async def salvar_categoria(
    db: AsyncSession, categoria_id: int | None, nome: str, tipo: TipoCategoria, grupo: GrupoDre,
    eh_ativo: bool, usuario_id: int, ctx: ContextoRequisicao,
) -> CategoriaFinanceira:  # fmt: skip
    await garantir_plano_de_contas(db)
    receita = grupo in (GrupoDre.RECEITA_BRUTA, GrupoDre.OUTRAS_RECEITAS)
    if receita != (tipo == TipoCategoria.RECEITA):
        raise DadosInvalidosErro(
            "O grupo da DRE não combina com o tipo da categoria.",
            detalhes=[{"campo": "grupo_dre", "mensagem": "Grupo incompatível com o tipo."}],
        )
    duplicada = await db.scalar(
        select(CategoriaFinanceira.id).where(
            func.lower(CategoriaFinanceira.nome) == nome.lower(),
            CategoriaFinanceira.id != (categoria_id or 0),
        )
    )
    if duplicada:
        raise DadosInvalidosErro(
            "Já existe uma categoria com este nome.",
            detalhes=[{"campo": "nome", "mensagem": "Nome já usado."}],
        )
    if categoria_id is None:
        categoria = CategoriaFinanceira(nome=nome, tipo=tipo, grupo_dre=grupo, eh_ativo=eh_ativo)
        db.add(categoria)
    else:
        existente = await db.get(CategoriaFinanceira, categoria_id)
        if existente is None:
            raise NaoEncontradoErro("Categoria não encontrada.")
        if existente.codigo_sistema and (
            not eh_ativo or tipo != existente.tipo or grupo != existente.grupo_dre
        ):
            raise LancamentoNaoPermitidoErro(
                "Categoria usada pelos lançamentos automáticos: só o nome pode mudar."
            )
        categoria = existente
        categoria.nome, categoria.tipo, categoria.grupo_dre = nome, tipo, grupo
        categoria.eh_ativo = eh_ativo
    await db.flush()
    await auditoria.registrar(
        db, acao="CATEGORIA_FINANCEIRA_SALVA", usuario_id=usuario_id,
        entidade="categorias_financeiras", entidade_id=categoria.id,
        depois={"nome": nome, "tipo": tipo, "grupo": grupo, "ativo": eh_ativo}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return categoria


async def listar_fornecedores(db: AsyncSession, somente_ativos: bool) -> list[Fornecedor]:
    condicoes = [Fornecedor.eh_ativo.is_(True)] if somente_ativos else []
    return list(
        await db.scalars(select(Fornecedor).where(*condicoes).order_by(Fornecedor.razao_social))
    )


async def salvar_fornecedor(
    db: AsyncSession, fornecedor_id: int | None, dados: dict[str, Any], usuario_id: int,
    ctx: ContextoRequisicao,
) -> Fornecedor:  # fmt: skip
    documento = dados.get("cnpj_cpf")
    if documento:
        repetido = await db.scalar(
            select(Fornecedor.id).where(
                Fornecedor.cnpj_cpf == documento, Fornecedor.id != (fornecedor_id or 0)
            )
        )
        if repetido:
            raise DadosInvalidosErro(
                "Já existe um fornecedor com este CPF/CNPJ.",
                detalhes=[{"campo": "cnpj_cpf", "mensagem": "Documento já cadastrado."}],
            )
    if fornecedor_id is None:
        fornecedor = Fornecedor(**dados)
        db.add(fornecedor)
    else:
        existente = await db.get(Fornecedor, fornecedor_id)
        if existente is None:
            raise NaoEncontradoErro("Fornecedor não encontrado.")
        fornecedor = existente
        for campo, valor in dados.items():
            setattr(fornecedor, campo, valor)
    await db.flush()
    # Dados de contato de empresa (fornecedor) — a auditoria guarda só o nome.
    await auditoria.registrar(
        db, acao="FORNECEDOR_SALVO", usuario_id=usuario_id, entidade="fornecedores",
        entidade_id=fornecedor.id, depois={"razao_social": fornecedor.razao_social}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return fornecedor


def situacao(lancamento: Lancamento) -> str:
    if lancamento.status == StatusLancamento.ABERTA and lancamento.vencimento_em < hoje_local():
        return "VENCIDA"
    return lancamento.status
