"""Consultas dos relatórios REL-01..15 (docs/01-requisitos.md §4).

Definições (pendência P-23 — confirmar com a PO):
- "Venda" = pedido PAGO no período (data do pagamento), sem compras de teste (RN-ADM-03) e sem
  os pedidos depois cancelados (o dinheiro voltou). Devoluções aparecem no REL-14 e na DRE.
- Curva ABC: A = produtos que somam até 80% do faturamento; B = até 95%; C = o restante.
"""

from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.datas import FUSO_BRASILIA, data_local
from app.modulos.catalogo.modelos import Categoria, Marca, Produto
from app.modulos.configuracoes.servico import obter_configuracoes_financeiro
from app.modulos.estoque.modelos import MovimentacaoEstoque
from app.modulos.financeiro import servico as financeiro
from app.modulos.financeiro.modelos import CategoriaFinanceira, Fornecedor, Lancamento
from app.modulos.pedidos.estados import NOMES
from app.modulos.pedidos.modelos import HistoricoStatusPedido, ItemPedido, Pedido, StatusPedido
from app.modulos.posvenda.modelos import Devolucao, Envio, Estorno, NotaFiscal
from app.modulos.relatorios.base import Coluna, Relatorio, percentual

LIMITE_A, LIMITE_B = 80.0, 95.0  # curva ABC (% acumulado do faturamento)
Linhas = list[dict[str, Any]]


def _somar(linhas: Linhas, *chaves: str) -> dict[str, int]:
    return {k: sum(int(x[k] or 0) for x in linhas) for k in chaves}


@dataclass(frozen=True)
class Filtros:
    inicio: date
    fim: date
    agrupar: str | None = None
    visao: str | None = None


def _limites(f: Filtros) -> tuple[datetime, datetime]:
    """O período é em dias de Brasília; o banco guarda UTC."""
    return (
        datetime.combine(f.inicio, time.min, FUSO_BRASILIA),
        datetime.combine(f.fim + timedelta(days=1), time.min, FUSO_BRASILIA),
    )


def _vendas(f: Filtros) -> list[Any]:
    de, ate = _limites(f)
    return [
        Pedido.pago_em >= de, Pedido.pago_em < ate, Pedido.eh_teste.is_(False),
        Pedido.status != StatusPedido.CANCELADO,
    ]  # fmt: skip


NOTA_VENDAS = (
    "Vendas = pedidos pagos no período (data do pagamento), sem compras de teste e sem pedidos "
    "cancelados. Devoluções: veja o REL-14."
)


# ---------------------------------------------------------------------------- REL-01 vendas


def _chave_periodo(dia: date, agrupar: str) -> str:
    if agrupar == "mes":
        return f"{dia:%m/%Y}"
    if agrupar == "semana":
        ano, semana, _ = dia.isocalendar()
        return f"{ano}-S{semana:02d}"
    return f"{dia:%d/%m/%Y}"


async def rel01_vendas(db: AsyncSession, f: Filtros) -> Relatorio:
    agrupar = f.agrupar if f.agrupar in ("dia", "semana", "mes") else "dia"
    pedidos = list(await db.scalars(select(Pedido).where(*_vendas(f)).order_by(Pedido.pago_em)))
    grupos: dict[str, dict[str, int]] = {}
    for p in pedidos:
        assert p.pago_em  # noqa: S101 — filtrado acima
        g = grupos.setdefault(
            _chave_periodo(data_local(p.pago_em), agrupar),
            {"pedidos": 0, "bruto": 0, "descontos": 0, "frete": 0, "total": 0},
        )
        g["pedidos"] += 1
        g["bruto"] += p.subtotal_bruto_centavos
        g["descontos"] += (p.desconto_quantidade_centavos + p.desconto_cupom_centavos
                           + p.desconto_pagamento_centavos)  # fmt: skip
        g["frete"] += p.frete_centavos
        g["total"] += p.total_centavos
    linhas: Linhas = [
        {"periodo": chave, **g, "ticket_medio": round(g["total"] / g["pedidos"])}
        for chave, g in grupos.items()
    ]
    soma = _somar(linhas, "pedidos", "bruto", "descontos", "frete", "total")
    return Relatorio(
        codigo="REL-01", titulo="Vendas por período", inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("periodo", "Período"), Coluna("pedidos", "Pedidos", "inteiro"),
            Coluna("bruto", "Produtos (bruto)", "moeda"),
            Coluna("descontos", "Descontos", "moeda"), Coluna("frete", "Frete", "moeda"),
            Coluna("total", "Faturamento", "moeda"),
            Coluna("ticket_medio", "Ticket médio", "moeda"),
        ],
        linhas=linhas,
        totais={"periodo": "Total", **soma,
                "ticket_medio": round(soma["total"] / soma["pedidos"]) if soma["pedidos"] else 0},
        observacoes=[NOTA_VENDAS],
    )  # fmt: skip


# ------------------------------------------------------------------- REL-02 produtos (ABC)


async def rel02_abc(db: AsyncSession, f: Filtros) -> Relatorio:
    agrupar = f.agrupar if f.agrupar in ("produto", "categoria", "marca") else "produto"
    if agrupar == "produto":
        chave: Any = ItemPedido.sku + " — " + ItemPedido.nome
    elif agrupar == "categoria":
        chave = Categoria.nome
    else:
        chave = Marca.nome
    consulta = (
        select(chave, func.sum(ItemPedido.quantidade), func.sum(ItemPedido.total_centavos))
        .join(Pedido, Pedido.id == ItemPedido.pedido_id)
        .join(Produto, Produto.id == ItemPedido.produto_id)
        .join(Categoria, Categoria.id == Produto.categoria_id)
        .join(Marca, Marca.id == Produto.marca_id)
        .where(*_vendas(f))
        .group_by(chave)
        .order_by(func.sum(ItemPedido.total_centavos).desc())
    )
    dados = [(str(n), int(q), int(v)) for n, q, v in await db.execute(consulta)]
    total = sum(v for _, _, v in dados)
    acumulado = 0
    linhas: Linhas = []
    for posicao, (nome, quantidade, valor) in enumerate(dados, start=1):
        acumulado += valor
        perc_acum = percentual(acumulado, total) or 0.0
        anterior = perc_acum - (percentual(valor, total) or 0.0)
        classe = "A" if anterior < LIMITE_A else "B" if anterior < LIMITE_B else "C"
        linhas.append({
            "posicao": posicao, "nome": nome, "quantidade": quantidade, "faturamento": valor,
            "participacao": percentual(valor, total), "acumulado": perc_acum, "classe": classe,
        })  # fmt: skip
    titulos = {"produto": "Produto", "categoria": "Categoria", "marca": "Marca"}
    return Relatorio(
        codigo="REL-02", titulo=f"Vendas por {titulos[agrupar].lower()} (curva ABC)",
        inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("posicao", "#", "inteiro"), Coluna("nome", titulos[agrupar]),
            Coluna("quantidade", "Unidades", "inteiro"),
            Coluna("faturamento", "Faturamento (itens)", "moeda"),
            Coluna("participacao", "Participação", "percentual"),
            Coluna("acumulado", "Acumulado", "percentual"), Coluna("classe", "Curva"),
        ],
        linhas=linhas,
        totais={"nome": "Total", "quantidade": sum(x["quantidade"] for x in linhas),
                "faturamento": total} if linhas else None,
        observacoes=[
            NOTA_VENDAS,
            "Faturamento dos itens com desconto por quantidade e cupom; o desconto da forma de "
            "pagamento e o frete ficam no total do pedido (REL-01).",
            "Curva ABC: A até 80% do faturamento acumulado, B até 95%, C o restante.",
        ],
    )  # fmt: skip


# ------------------------------------------------------------------------- REL-03 clientes


async def rel03_clientes(db: AsyncSession, f: Filtros) -> Relatorio:
    condicoes = _vendas(f)
    if f.agrupar in ("PF", "PJ"):
        condicoes.append(Pedido.cliente_tipo_pessoa == f.agrupar)
    consulta = (
        select(
            Pedido.usuario_id, func.max(Pedido.cliente_nome), func.max(Pedido.cliente_tipo_pessoa),
            func.count(Pedido.id), func.sum(Pedido.total_centavos), func.max(Pedido.pago_em),
        )
        .where(*condicoes)
        .group_by(Pedido.usuario_id)
        .order_by(func.sum(Pedido.total_centavos).desc())
    )  # fmt: skip
    linhas: Linhas = []
    total = 0
    for posicao, (_, nome, tipo, pedidos, valor, ultimo) in enumerate(
        await db.execute(consulta), start=1
    ):
        total += int(valor)
        linhas.append({
            "posicao": posicao, "cliente": nome, "tipo": tipo or "-", "pedidos": int(pedidos),
            "faturamento": int(valor), "ticket_medio": round(int(valor) / int(pedidos)),
            "ultimo": data_local(ultimo) if ultimo else None,
        })  # fmt: skip
    for linha in linhas:
        linha["participacao"] = percentual(linha["faturamento"], total)
    return Relatorio(
        codigo="REL-03", titulo="Vendas por cliente (ranking)", inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("posicao", "#", "inteiro"), Coluna("cliente", "Cliente"),
            Coluna("tipo", "PF/PJ"), Coluna("pedidos", "Pedidos", "inteiro"),
            Coluna("faturamento", "Faturamento", "moeda"),
            Coluna("ticket_medio", "Ticket médio", "moeda"),
            Coluna("participacao", "Participação", "percentual"),
            Coluna("ultimo", "Última compra", "data"),
        ],
        linhas=linhas,
        totais={"cliente": "Total", "pedidos": sum(x["pedidos"] for x in linhas),
                "faturamento": total} if linhas else None,
        observacoes=[NOTA_VENDAS],
    )  # fmt: skip


# --------------------------------------------------------------- REL-04 status e tempo médio

ETAPAS = (
    StatusPedido.AGUARDANDO_PAGAMENTO, StatusPedido.PAGO, StatusPedido.EM_SEPARACAO,
    StatusPedido.ENVIADO, StatusPedido.ENTREGUE, StatusPedido.CANCELADO, StatusPedido.DEVOLVIDO,
)  # fmt: skip


async def rel04_status(db: AsyncSession, f: Filtros) -> Relatorio:
    """Pedidos CRIADOS no período: situação atual e tempo médio parado em cada etapa."""
    de, ate = _limites(f)
    ids = select(Pedido.id).where(
        Pedido.criado_em >= de, Pedido.criado_em < ate, Pedido.eh_teste.is_(False)
    )
    contagem = dict(
        (await db.execute(
            select(Pedido.status, func.count(Pedido.id)).where(Pedido.id.in_(ids))
            .group_by(Pedido.status)
        )).all()
    )  # fmt: skip
    historico = await db.execute(
        select(HistoricoStatusPedido.pedido_id, HistoricoStatusPedido.status_novo,
               HistoricoStatusPedido.status_anterior, HistoricoStatusPedido.criado_em)
        .where(HistoricoStatusPedido.pedido_id.in_(ids))
        .order_by(HistoricoStatusPedido.pedido_id, HistoricoStatusPedido.id)
    )  # fmt: skip
    entradas: dict[tuple[int, str], datetime] = {}
    duracoes: dict[str, list[float]] = defaultdict(list)
    for pedido_id, novo, anterior, momento in historico:
        if novo == anterior:
            continue  # anotação na linha do tempo, sem mudança de status
        if anterior and (inicio_etapa := entradas.get((pedido_id, anterior))):
            duracoes[anterior].append((momento - inicio_etapa).total_seconds() / 3600)
        entradas[(pedido_id, novo)] = momento
    total = sum(contagem.values())
    linhas = [
        {
            "status": NOMES[s], "pedidos": int(contagem.get(s, 0)),
            "participacao": percentual(int(contagem.get(s, 0)), total),
            "tempo_medio_h": (round(sum(duracoes[s]) / len(duracoes[s]), 1)
                              if duracoes.get(s) else None),
            "amostra": len(duracoes.get(s, [])),
        }
        for s in ETAPAS
    ]  # fmt: skip
    return Relatorio(
        codigo="REL-04", titulo="Pedidos por status e tempo médio em cada etapa",
        inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("status", "Status atual"), Coluna("pedidos", "Pedidos", "inteiro"),
            Coluna("participacao", "Participação", "percentual"),
            Coluna("tempo_medio_h", "Tempo médio na etapa (horas)"),
            Coluna("amostra", "Pedidos que passaram pela etapa", "inteiro"),
        ],
        linhas=linhas,
        totais={"status": "Total", "pedidos": total},
        observacoes=["Pedidos criados no período. O tempo médio vai da entrada até a saída de "
                     "cada etapa (só conta pedidos que já saíram dela)."],
    )  # fmt: skip


# ---------------------------------------------------------------------------- REL-05/06/07


async def rel05_estoque(db: AsyncSession, _f: Filtros) -> Relatorio:
    produtos = await db.execute(
        select(Produto, Categoria.nome)
        .join(Categoria, Categoria.id == Produto.categoria_id)
        .order_by(Categoria.nome, Produto.nome)
    )
    linhas: Linhas = []
    for p, categoria in produtos:
        disponivel = p.estoque_fisico - p.estoque_reservado
        linhas.append({
            "sku": p.sku, "nome": p.nome, "categoria": categoria,
            "ativo": "Sim" if p.eh_ativo else "Não",
            "fisico": p.estoque_fisico, "reservado": p.estoque_reservado, "disponivel": disponivel,
            "custo": p.preco_custo_centavos,
            "valor_custo": p.estoque_fisico * p.preco_custo_centavos,
            "valor_venda": p.estoque_fisico * p.preco_venda_centavos,
        })  # fmt: skip
    soma = _somar(linhas, "fisico", "reservado", "disponivel", "valor_custo", "valor_venda")
    return Relatorio(
        codigo="REL-05", titulo="Posição de estoque e valorização",
        colunas=[
            Coluna("sku", "SKU"), Coluna("nome", "Produto"), Coluna("categoria", "Categoria"),
            Coluna("ativo", "Ativo"), Coluna("fisico", "Físico", "inteiro"),
            Coluna("reservado", "Reservado", "inteiro"),
            Coluna("disponivel", "Disponível", "inteiro"), Coluna("custo", "Custo unit.", "moeda"),
            Coluna("valor_custo", "Valor a custo", "moeda"),
            Coluna("valor_venda", "Valor a preço de venda", "moeda"),
        ],
        linhas=linhas, totais={"sku": "Total", **soma},
        observacoes=["Valorização = estoque físico × custo atual (custo médio ponderado)."],
    )  # fmt: skip


NOMES_MOVIMENTACAO = {
    "ENTRADA": "Entrada", "RESERVA": "Reserva", "LIBERACAO_RESERVA": "Liberação de reserva",
    "SAIDA": "Saída (venda)", "DEVOLUCAO": "Devolução", "AJUSTE_POSITIVO": "Ajuste +",
    "AJUSTE_NEGATIVO": "Ajuste −", "PERDA": "Perda",
}  # fmt: skip


async def rel06_movimentacoes(db: AsyncSession, f: Filtros) -> Relatorio:
    de, ate = _limites(f)
    movimentos = await db.execute(
        select(MovimentacaoEstoque, Produto.sku, Produto.nome, Pedido.numero)
        .join(Produto, Produto.id == MovimentacaoEstoque.produto_id)
        .outerjoin(Pedido, Pedido.id == MovimentacaoEstoque.pedido_id)
        .where(MovimentacaoEstoque.criado_em >= de, MovimentacaoEstoque.criado_em < ate)
        .order_by(MovimentacaoEstoque.id)
        .limit(20_000)
    )
    linhas = [
        {
            "data": data_local(m.criado_em), "sku": sku, "nome": nome,
            "tipo": NOMES_MOVIMENTACAO.get(m.tipo, m.tipo), "quantidade": m.quantidade,
            "antes": m.fisico_antes, "depois": m.fisico_depois, "pedido": numero or "",
            "motivo": m.motivo or m.documento_referencia or "",
        }
        for m, sku, nome, numero in movimentos
    ]  # fmt: skip
    return Relatorio(
        codigo="REL-06", titulo="Movimentações de estoque", inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("data", "Data", "data"), Coluna("sku", "SKU"), Coluna("nome", "Produto"),
            Coluna("tipo", "Tipo"), Coluna("quantidade", "Qtd.", "inteiro"),
            Coluna("antes", "Físico antes", "inteiro"),
            Coluna("depois", "Físico depois", "inteiro"),
            Coluna("pedido", "Pedido"), Coluna("motivo", "Motivo / documento"),
        ],
        linhas=linhas,
    )  # fmt: skip


async def rel07_minimo(db: AsyncSession, _f: Filtros) -> Relatorio:
    disponivel = Produto.estoque_fisico - Produto.estoque_reservado
    produtos = await db.execute(
        select(Produto, Categoria.nome)
        .join(Categoria, Categoria.id == Produto.categoria_id)
        .where(Produto.eh_ativo.is_(True), Produto.estoque_minimo > disponivel)
        .order_by(disponivel - Produto.estoque_minimo, Produto.nome)
    )
    linhas = [
        {"sku": p.sku, "nome": p.nome, "categoria": c,
         "disponivel": p.estoque_fisico - p.estoque_reservado, "minimo": p.estoque_minimo,
         "falta": p.estoque_minimo - (p.estoque_fisico - p.estoque_reservado),
         "custo_reposicao": (p.estoque_minimo - (p.estoque_fisico - p.estoque_reservado))
         * p.preco_custo_centavos}
        for p, c in produtos
    ]  # fmt: skip
    return Relatorio(
        codigo="REL-07", titulo="Produtos abaixo do estoque mínimo",
        colunas=[
            Coluna("sku", "SKU"), Coluna("nome", "Produto"), Coluna("categoria", "Categoria"),
            Coluna("disponivel", "Disponível", "inteiro"), Coluna("minimo", "Mínimo", "inteiro"),
            Coluna("falta", "Falta para o mínimo", "inteiro"),
            Coluna("custo_reposicao", "Custo para repor", "moeda"),
        ],
        linhas=linhas,
        totais={"sku": "Total", "custo_reposicao": sum(x["custo_reposicao"] for x in linhas)}
        if linhas else None,
    )  # fmt: skip


# ------------------------------------------------------------------------------ REL-08 margem


async def rel08_margem(db: AsyncSession, f: Filtros) -> Relatorio:
    """RN-FIN-07: margem = (líquido − custo) ÷ líquido."""
    custo = ItemPedido.custo_unitario_centavos * ItemPedido.quantidade
    if f.visao == "pedido":
        consulta = (
            select(Pedido.numero, Pedido.pago_em, Pedido.total_centavos - Pedido.frete_centavos,
                   func.sum(custo))
            .join(ItemPedido, ItemPedido.pedido_id == Pedido.id)
            .where(*_vendas(f))
            .group_by(Pedido.id)
            .order_by(Pedido.pago_em)
        )  # fmt: skip
        linhas: Linhas = [
            {"nome": numero, "data": data_local(pago) if pago else None, "receita": int(receita),
             "custo": int(c), "margem": int(receita) - int(c),
             "margem_perc": percentual(int(receita) - int(c), int(receita))}
            for numero, pago, receita, c in await db.execute(consulta)
        ]  # fmt: skip
        colunas_extra = [Coluna("data", "Pago em", "data")]
        titulo, nota = (
            "Margem por pedido",
            ("Receita = valor pago pelos produtos (com todos os descontos, sem o frete)."),
        )
    else:
        consulta_produto = (
            select(ItemPedido.sku + " — " + ItemPedido.nome, func.sum(ItemPedido.quantidade),
                   func.sum(ItemPedido.total_centavos), func.sum(custo))
            .join(Pedido, Pedido.id == ItemPedido.pedido_id)
            .where(*_vendas(f))
            .group_by(ItemPedido.sku, ItemPedido.nome)
            .order_by((func.sum(ItemPedido.total_centavos) - func.sum(custo)).desc())
        )  # fmt: skip
        linhas = [
            {"nome": nome, "quantidade": int(q), "receita": int(r), "custo": int(c),
             "margem": int(r) - int(c), "margem_perc": percentual(int(r) - int(c), int(r))}
            for nome, q, r, c in await db.execute(consulta_produto)
        ]  # fmt: skip
        colunas_extra = [Coluna("quantidade", "Unidades", "inteiro")]
        titulo, nota = (
            "Margem por produto",
            (
                "Receita dos itens com desconto por quantidade e cupom (o desconto da forma de "
                "pagamento fica no pedido). Custo = custo do produto na data da venda."
            ),
        )
    soma = _somar(linhas, "receita", "custo", "margem")
    return Relatorio(
        codigo="REL-08", titulo=titulo, inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("nome", "Pedido" if f.visao == "pedido" else "Produto"), *colunas_extra,
            Coluna("receita", "Receita", "moeda"), Coluna("custo", "Custo (CMV)", "moeda"),
            Coluna("margem", "Margem", "moeda"), Coluna("margem_perc", "Margem %", "percentual"),
        ],
        linhas=linhas,
        totais={"nome": "Total", **soma,
                "margem_perc": percentual(soma["margem"], soma["receita"])} if linhas else None,
        observacoes=[NOTA_VENDAS, nota],
    )  # fmt: skip


# ----------------------------------------------------------------------- REL-09/10/11 finanças


async def rel09_contas(db: AsyncSession, f: Filtros) -> Relatorio:
    tipo = f.agrupar if f.agrupar in ("PAGAR", "RECEBER") else None
    condicoes: list[Any] = [Lancamento.vencimento_em >= f.inicio, Lancamento.vencimento_em <= f.fim]
    if tipo:
        condicoes.append(Lancamento.tipo == tipo)
    linhas_bd = await db.execute(
        select(Lancamento, CategoriaFinanceira.nome, Fornecedor.razao_social)
        .join(CategoriaFinanceira, CategoriaFinanceira.id == Lancamento.categoria_id)
        .outerjoin(Fornecedor, Fornecedor.id == Lancamento.fornecedor_id)
        .where(*condicoes)
        .order_by(Lancamento.vencimento_em, Lancamento.id)
    )
    nomes = {"ABERTA": "Em aberto", "VENCIDA": "Vencida", "PAGA": "Paga",
             "CANCELADA": "Cancelada"}  # fmt: skip
    linhas = [
        {"vencimento": x.vencimento_em, "tipo": "A pagar" if x.tipo == "PAGAR" else "A receber",
         "descricao": x.descricao, "categoria": cat, "fornecedor": forn or "",
         "valor": x.valor_centavos, "situacao": nomes[financeiro.situacao(x)],
         "pago_em": x.pago_em, "valor_pago": x.valor_pago_centavos}
        for x, cat, forn in linhas_bd
    ]  # fmt: skip
    return Relatorio(
        codigo="REL-09", titulo="Contas a pagar e a receber", inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("vencimento", "Vencimento", "data"), Coluna("tipo", "Tipo"),
            Coluna("descricao", "Descrição"), Coluna("categoria", "Categoria"),
            Coluna("fornecedor", "Fornecedor"), Coluna("valor", "Valor", "moeda"),
            Coluna("situacao", "Situação"), Coluna("pago_em", "Pago em", "data"),
            Coluna("valor_pago", "Valor pago", "moeda"),
        ],
        linhas=linhas,
        observacoes=["Lançamentos com vencimento no período (inclui pagos e cancelados)."],
    )  # fmt: skip


async def rel10_fluxo(db: AsyncSession, f: Filtros) -> Relatorio:
    agrupar = "mes" if f.agrupar == "mes" else "dia"
    fluxo = await financeiro.fluxo_de_caixa(db, f.inicio, f.fim, agrupar)
    linhas = [
        {**p, "periodo": (p["periodo"][5:] + "/" + p["periodo"][:4]) if agrupar == "mes"
         else f"{date.fromisoformat(p['periodo']):%d/%m/%Y}"}
        for p in fluxo["periodos"]
    ]  # fmt: skip
    return Relatorio(
        codigo="REL-10", titulo="Fluxo de caixa", inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("periodo", "Período"),
            Coluna("entradas_realizadas", "Entradas realizadas", "moeda"),
            Coluna("saidas_realizadas", "Saídas realizadas", "moeda"),
            Coluna("entradas_previstas", "Entradas previstas", "moeda"),
            Coluna("saidas_previstas", "Saídas previstas", "moeda"),
            Coluna("saldo_acumulado", "Saldo acumulado", "moeda"),
        ],
        linhas=linhas,
        observacoes=[
            f"Saldo no início do período: R$ {fluxo['saldo_inicial'] / 100:,.2f}"
            .replace(",", "X").replace(".", ",").replace("X", "."),
            "Contas em aberto já vencidas antes do período não entram no previsto.",
        ],
    )  # fmt: skip


async def rel11_dre(db: AsyncSession, f: Filtros) -> Relatorio:
    config = await obter_configuracoes_financeiro(db)
    d = await financeiro.dre(db, f.inicio, f.fim, config.aliquota_imposto_estimada_bp)
    estrutura = [
        ("Receita bruta", "receita_bruta"), ("(−) Deduções", "deducoes"),
        ("(=) Receita líquida", "receita_liquida"), ("(−) CMV", "cmv"),
        ("(=) Lucro bruto", "lucro_bruto"), ("(−) Despesas operacionais", "despesas_operacionais"),
        ("(−) Despesas financeiras", "despesas_financeiras"),
        ("(+) Outras receitas", "outras_receitas"), ("(=) Resultado do período", "resultado"),
    ]  # fmt: skip
    linhas: list[dict[str, Any]] = [{"linha": r, "valor": d[k]} for r, k in estrutura]
    margem = d["margem_bruta_bp"]
    linhas.append({"linha": "Margem bruta", "valor": None,
                   "percentual": margem / 100 if margem is not None else None})  # fmt: skip
    return Relatorio(
        codigo="REL-11", titulo="DRE gerencial", inicio=f.inicio, fim=f.fim,
        colunas=[Coluna("linha", "Linha"), Coluna("valor", "Valor", "moeda"),
                 Coluna("percentual", "%", "percentual")],
        linhas=linhas,
        observacoes=["Regime de competência (RN-FIN-06)."]
        + (["Impostos pela alíquota estimada (Financeiro → Cadastros)."]
           if d["impostos_estimados"] else []),
    )  # fmt: skip


# ------------------------------------------------------------------------- REL-12 fretes


async def rel12_fretes(db: AsyncSession, f: Filtros) -> Relatorio:
    consulta = (
        select(
            Pedido.frete_transportadora, Pedido.frete_servico, func.count(Pedido.id),
            func.sum(Pedido.frete_centavos),
            func.sum(func.coalesce(Envio.custo_real_centavos, 0)),
            func.sum(case((Envio.custo_real_centavos.is_(None), 1), else_=0)),
        )
        .outerjoin(Envio, Envio.pedido_id == Pedido.id)
        .where(*_vendas(f))
        .group_by(Pedido.frete_transportadora, Pedido.frete_servico)
        .order_by(func.count(Pedido.id).desc())
    )  # fmt: skip
    linhas: Linhas = [
        {"servico": f"{transp} {serv}".strip(), "pedidos": int(n), "cobrado": int(cobrado),
         "custo": int(custo), "diferenca": int(cobrado) - int(custo), "sem_custo": int(sem)}
        for transp, serv, n, cobrado, custo, sem in await db.execute(consulta)
    ]  # fmt: skip
    soma = _somar(linhas, "pedidos", "cobrado", "custo", "diferenca", "sem_custo")  # fmt: skip
    return Relatorio(
        codigo="REL-12", titulo="Fretes: cobrado × custo real", inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("servico", "Serviço"), Coluna("pedidos", "Pedidos", "inteiro"),
            Coluna("cobrado", "Frete cobrado", "moeda"), Coluna("custo", "Custo real", "moeda"),
            Coluna("diferenca", "Diferença", "moeda"),
            Coluna("sem_custo", "Pedidos sem custo informado", "inteiro"),
        ],
        linhas=linhas, totais={"servico": "Total", **soma} if linhas else None,
        observacoes=[NOTA_VENDAS, "Custo real = valor da etiqueta (RN-FRE-03). Pedidos ainda "
                     "sem etiqueta entram com custo zero e aparecem na última coluna."],
    )  # fmt: skip


# -------------------------------------------------------------------------- REL-13 descontos


async def rel13_descontos(db: AsyncSession, f: Filtros) -> Relatorio:
    pedidos = list(await db.scalars(select(Pedido).where(*_vendas(f))))
    grupos: dict[str, dict[str, int]] = defaultdict(lambda: {"pedidos": 0, "desconto": 0,
                                                             "faturamento": 0})  # fmt: skip
    for p in pedidos:
        for nome, valor in (
            (f"Cupom {p.cupom_codigo}" if p.cupom_codigo else "", p.desconto_cupom_centavos),
            ("Desconto por quantidade", p.desconto_quantidade_centavos),
            ("Desconto da forma de pagamento (Pix)", p.desconto_pagamento_centavos),
        ):
            if nome and valor > 0:
                grupos[nome]["pedidos"] += 1
                grupos[nome]["desconto"] += valor
                grupos[nome]["faturamento"] += p.total_centavos
    faturamento_total = sum(p.total_centavos for p in pedidos)
    linhas: Linhas = [
        {"nome": nome, **g, "impacto": percentual(g["desconto"], faturamento_total + g["desconto"])}
        for nome, g in sorted(grupos.items(), key=lambda x: -x[1]["desconto"])
    ]
    return Relatorio(
        codigo="REL-13", titulo="Cupons e descontos: uso e impacto", inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("nome", "Desconto"), Coluna("pedidos", "Pedidos", "inteiro"),
            Coluna("desconto", "Total concedido", "moeda"),
            Coluna("faturamento", "Faturamento desses pedidos", "moeda"),
            Coluna("impacto", "Impacto no faturamento", "percentual"),
        ],
        linhas=linhas,
        totais={"nome": "Total", **_somar(linhas, "desconto")} if linhas else None,
        observacoes=[NOTA_VENDAS, "Preços promocionais já entram como preço do produto e não "
                     "aparecem como desconto."],
    )  # fmt: skip


# ----------------------------------------------------------------- REL-14 cancelamentos/devol.


async def rel14_cancelamentos(db: AsyncSession, f: Filtros) -> Relatorio:
    de, ate = _limites(f)
    estornado_pedido = dict(
        (await db.execute(
            select(Estorno.pedido_id, func.sum(Estorno.valor_centavos))
            .where(Estorno.devolucao_id.is_(None)).group_by(Estorno.pedido_id)
        )).all()
    )  # fmt: skip
    linhas: list[dict[str, Any]] = []
    for p in await db.scalars(
        select(Pedido).where(
            Pedido.cancelado_em >= de, Pedido.cancelado_em < ate, Pedido.eh_teste.is_(False)
        )
    ):
        assert p.cancelado_em  # noqa: S101
        linhas.append({
            "data": data_local(p.cancelado_em), "pedido": p.numero, "cliente": p.cliente_nome,
            "tipo": "Cancelamento" + (" (pago)" if p.pago_em else " (não pago)"),
            "motivo": p.motivo_cancelamento or "", "situacao": "Cancelado",
            "estorno": int(estornado_pedido.get(p.id, 0)),
        })  # fmt: skip
    nomes = {"SOLICITADA": "Solicitada", "APROVADA": "Aprovada",
             "PRODUTO_RECEBIDO": "Produto recebido", "ESTORNADA": "Estornada",
             "RECUSADA": "Recusada"}  # fmt: skip
    for d, numero, cliente in await db.execute(
        select(Devolucao, Pedido.numero, Pedido.cliente_nome)
        .join(Pedido, Pedido.id == Devolucao.pedido_id)
        .where(Devolucao.criado_em >= de, Devolucao.criado_em < ate)
    ):
        linhas.append({
            "data": data_local(d.criado_em), "pedido": numero, "cliente": cliente,
            "tipo": "Devolução — "
            + ("arrependimento" if d.tipo == "ARREPENDIMENTO" else "defeito"),
            "motivo": d.motivo, "situacao": nomes.get(d.status, d.status),
            "estorno": d.valor_estorno_centavos if d.status == "ESTORNADA" else 0,
        })  # fmt: skip
    linhas.sort(key=lambda x: (x["data"], x["pedido"]))
    return Relatorio(
        codigo="REL-14", titulo="Cancelamentos e devoluções", inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("data", "Data", "data"), Coluna("pedido", "Pedido"),
            Coluna("cliente", "Cliente"), Coluna("tipo", "Tipo"), Coluna("motivo", "Motivo"),
            Coluna("situacao", "Situação"), Coluna("estorno", "Estornado", "moeda"),
        ],
        linhas=linhas,
        totais={"data": None, "pedido": "Total", "estorno": sum(x["estorno"] for x in linhas)}
        if linhas else None,
    )  # fmt: skip


# -------------------------------------------------------------------------- REL-15 NF-e


async def rel15_notas(db: AsyncSession, f: Filtros) -> Relatorio:
    de, ate = _limites(f)
    notas = await db.execute(
        select(NotaFiscal, Pedido.numero, Pedido.cliente_nome, Pedido.total_centavos)
        .join(Pedido, Pedido.id == NotaFiscal.pedido_id)
        .where(or_(
            (NotaFiscal.autorizada_em >= de) & (NotaFiscal.autorizada_em < ate),
            (NotaFiscal.cancelada_em >= de) & (NotaFiscal.cancelada_em < ate),
        ))
        .order_by(NotaFiscal.serie, NotaFiscal.numero)
    )  # fmt: skip
    nomes = {"AUTORIZADA": "Autorizada", "CANCELADA": "Cancelada", "REJEITADA": "Rejeitada",
             "PROCESSANDO": "Processando"}  # fmt: skip
    linhas = [
        {"numero": n.numero, "serie": n.serie,
         "tipo": "Venda" if n.tipo == "SAIDA" else "Devolução",
         "pedido": numero, "cliente": cliente, "valor": total if n.tipo == "SAIDA" else None,
         "status": nomes.get(n.status, n.status),
         "origem": {"SIMULADO": "Simulada (sem valor fiscal)", "MANUAL": "Emitida fora"}.get(
             n.provedor, n.provedor),
         "autorizada": data_local(n.autorizada_em) if n.autorizada_em else None,
         "cancelada": data_local(n.cancelada_em) if n.cancelada_em else None,
         "chave": n.chave_acesso or ""}
        for n, numero, cliente, total in notas
    ]  # fmt: skip
    autorizadas = sum(1 for x in linhas if x["status"] == "Autorizada")
    canceladas = sum(1 for x in linhas if x["status"] == "Cancelada")
    return Relatorio(
        codigo="REL-15", titulo="Notas fiscais emitidas e canceladas", inicio=f.inicio, fim=f.fim,
        colunas=[
            Coluna("numero", "Número", "inteiro"), Coluna("serie", "Série", "inteiro"),
            Coluna("tipo", "Tipo"), Coluna("pedido", "Pedido"), Coluna("cliente", "Cliente"),
            Coluna("valor", "Valor", "moeda"), Coluna("status", "Situação"),
            Coluna("origem", "Origem"), Coluna("autorizada", "Autorizada em", "data"),
            Coluna("cancelada", "Cancelada em", "data"), Coluna("chave", "Chave de acesso"),
        ],
        linhas=linhas,
        observacoes=[f"{autorizadas} autorizada(s) e {canceladas} cancelada(s) no período."],
    )  # fmt: skip


# --------------------------------------------------------------------------------- catálogo


@dataclass(frozen=True)
class Definicao:
    codigo: str
    titulo: str
    descricao: str
    usa_periodo: bool
    gerar: Callable[[AsyncSession, Filtros], Awaitable[Relatorio]]
    opcoes: tuple[tuple[str, str], ...] = ()  # (valor, rótulo) do filtro "agrupar"/"visão"
    nome_opcao: str | None = None  # "agrupar" | "visao"


CATALOGO: tuple[Definicao, ...] = (
    Definicao("REL-01", "Vendas por período", "Totais, descontos, frete e ticket médio.", True,
              rel01_vendas, (("dia", "Dia"), ("semana", "Semana"), ("mes", "Mês")), "agrupar"),
    Definicao("REL-02", "Vendas por produto, categoria ou marca", "Ranking com curva ABC.", True,
              rel02_abc, (("produto", "Produto"), ("categoria", "Categoria"), ("marca", "Marca")),
              "agrupar"),
    Definicao("REL-03", "Vendas por cliente", "Ranking de clientes PF e PJ.", True,
              rel03_clientes, (("", "PF e PJ"), ("PF", "Só PF"), ("PJ", "Só PJ")), "agrupar"),
    Definicao("REL-04", "Pedidos por status", "Situação e tempo médio em cada etapa.", True,
              rel04_status),
    Definicao("REL-05", "Posição de estoque", "Quantidades e valor do estoque (posição atual).",
              False, rel05_estoque),
    Definicao("REL-06", "Movimentações de estoque", "Entradas, saídas, ajustes e perdas.", True,
              rel06_movimentacoes),
    Definicao("REL-07", "Abaixo do estoque mínimo", "O que precisa ser reposto (posição atual).",
              False, rel07_minimo),
    Definicao("REL-08", "Margem de lucro", "Receita, custo e margem.", True, rel08_margem,
              (("produto", "Por produto"), ("pedido", "Por pedido")), "visao"),
    Definicao("REL-09", "Contas a pagar e receber", "Abertas, vencidas e pagas.", True,
              rel09_contas, (("", "Todas"), ("PAGAR", "A pagar"), ("RECEBER", "A receber")),
              "agrupar"),
    Definicao("REL-10", "Fluxo de caixa", "Realizado e previsto.", True, rel10_fluxo,
              (("dia", "Dia"), ("mes", "Mês")), "agrupar"),
    Definicao("REL-11", "DRE", "Resultado do período por competência.", True, rel11_dre),
    Definicao("REL-12", "Fretes", "Frete cobrado × custo real, por serviço.", True,
              rel12_fretes),
    Definicao("REL-13", "Cupons e descontos", "Uso e impacto no faturamento.", True,
              rel13_descontos),
    Definicao("REL-14", "Cancelamentos e devoluções", "Motivos e valores estornados.", True,
              rel14_cancelamentos),
    Definicao("REL-15", "Notas fiscais", "NF-e emitidas e canceladas.", True, rel15_notas),
)  # fmt: skip
POR_CODIGO = {d.codigo: d for d in CATALOGO}
