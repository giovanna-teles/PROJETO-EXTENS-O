"""E-mails dos eventos de negócio (requisitos §5: EM-03 a EM-12) — todos pela fila.

Cada função só ENFILEIRA (na transação de quem chama); o envio acontece depois do commit.
EM-01/EM-02 (segurança) ficam em `servico.py`. EM-13 (contas a pagar) entra com o
financeiro (Etapa 8).
"""

from collections.abc import Sequence
from datetime import date, datetime, timedelta
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.datas import FUSO_BRASILIA, data_local
from app.integracoes.email import MensagemEmail
from app.modulos.configuracoes.servico import obter_configuracoes_empresa
from app.modulos.notificacoes.fila import enfileirar
from app.modulos.notificacoes.layout import ConteudoEmail, montar_html, montar_texto, reais
from app.modulos.usuarios.modelos import PerfilUsuario, Usuario
from app.nucleo.config import obter_configuracoes

PRAZO_ARREPENDIMENTO_DIAS = 7  # CDC art. 49 (mesmo valor de posvenda.regras)
NOMES_FORMA = {"PIX": "Pix", "PIX_MANUAL": "Pix (chave)", "TRANSFERENCIA": "Transferência"}


class _Item(Protocol):
    nome: str
    quantidade: int
    total_centavos: int


def _data_hora(momento: datetime | None) -> str:
    return f"{momento.astimezone(FUSO_BRASILIA):%d/%m/%Y às %H:%M}" if momento else "-"


def _primeiro_nome(nome: str) -> str:
    return nome.split(maxsplit=1)[0] if nome else ""


def _link(caminho: str) -> str:
    return f"{obter_configuracoes().url_publica}{caminho}"


async def _rodape(db: AsyncSession) -> list[str]:
    """Identificação da loja (Dec. 7.962/2013) — só o que a empresa já preencheu."""
    empresa = await obter_configuracoes_empresa(db)
    linhas = [empresa.razao_social or "Elicibelts"]
    if empresa.cnpj:
        linhas.append(f"CNPJ {empresa.cnpj}")
    contato = " · ".join(x for x in (empresa.email_atendimento, empresa.telefone) if x)
    if contato:
        linhas.append(f"Atendimento: {contato}")
    return linhas


async def email_admin(db: AsyncSession) -> str | None:
    """RN-ADM-01: existe um único administrador; ele recebe os avisos da loja."""
    return await db.scalar(
        select(Usuario.email)
        .where(Usuario.perfil == PerfilUsuario.ADMIN, Usuario.anonimizado_em.is_(None))
        .order_by(Usuario.id)
        .limit(1)
    )


async def _enfileirar(
    db: AsyncSession, evento: str, destinatario: str | None, assunto: str,
    conteudo: ConteudoEmail, pedido_id: int | None = None,
) -> None:  # fmt: skip
    if not destinatario:
        return
    conteudo.rodape = await _rodape(db)
    enfileirar(
        db, evento,
        MensagemEmail(destinatario, assunto, montar_texto(conteudo), montar_html(conteudo)),
        pedido_id,
    )  # fmt: skip


def _itens(itens: Sequence[_Item]) -> list[tuple[str, str]]:
    return [(f"{i.quantidade} × {i.nome}", reais(i.total_centavos)) for i in itens]


def _valores(pedido: Any) -> list[tuple[str, str]]:
    linhas = []
    descontos = pedido.desconto_cupom_centavos + pedido.desconto_pagamento_centavos
    if descontos:
        linhas.append(("Descontos", f"− {reais(descontos)}"))
    linhas.append((f"Frete ({pedido.frete_servico})", reais(pedido.frete_centavos)))
    linhas.append(("Total", reais(pedido.total_centavos)))
    return linhas


# ------------------------------------------------------------------------------ pedido criado


async def pedido_criado(
    db: AsyncSession, pedido: Any, itens: Sequence[_Item], instrucoes: dict[str, Any] | None
) -> None:
    """EM-03 (cliente: pedido recebido + como pagar) e EM-09 (admin: novo pedido)."""
    instrucoes = instrucoes or {}
    como_pagar = []
    if instrucoes.get("pix_chave"):
        como_pagar.append(f"Chave Pix: {instrucoes['pix_chave']}")
        if instrucoes.get("pix_titular"):
            como_pagar.append(f"Titular: {instrucoes['pix_titular']}")
    if instrucoes.get("transferencia"):
        como_pagar.append(f"Dados para transferência:\n{instrucoes['transferencia']}")
    if instrucoes.get("pix_copia_e_cola"):
        como_pagar.append("Pix copia e cola: disponível na página do pedido.")
    if pedido.expira_em:
        como_pagar.append(f"Pague até {_data_hora(pedido.expira_em)}.")
    await _enfileirar(
        db, "EM-03", pedido.cliente_email, f"Recebemos seu pedido {pedido.numero} — Elicibelts",
        ConteudoEmail(
            titulo=f"Pedido {pedido.numero} recebido",
            preheader=f"Total {reais(pedido.total_centavos)} — veja como pagar.",
            paragrafos=[
                f"Olá, {_primeiro_nome(pedido.cliente_nome)}! Recebemos seu pedido.",
                "Os produtos ficam reservados para você até o prazo de pagamento.",
            ],
            destaque="\n".join(como_pagar) or None,
            linhas_tabela=[*_itens(itens), *_valores(pedido)],
            botao_texto="Ver pedido e pagar",
            botao_link=_link(f"/minha-conta/pedidos/{pedido.numero}"),
        ),
        pedido.id,
    )  # fmt: skip
    await _enfileirar(
        db, "EM-09", await email_admin(db),
        f"Novo pedido {pedido.numero} — {reais(pedido.total_centavos)}",
        ConteudoEmail(
            titulo=f"Novo pedido {pedido.numero}",
            preheader=f"{pedido.cliente_nome} — {reais(pedido.total_centavos)}",
            paragrafos=[
                f"Cliente: {pedido.cliente_nome}.",
                f"Forma de pagamento: {NOMES_FORMA.get(pedido.forma_pagamento, '-')} "
                "(aguardando pagamento).",
            ],
            linhas_tabela=[*_itens(itens), *_valores(pedido)],
            botao_texto="Abrir pedido no painel",
            botao_link=_link(f"/admin/pedidos/{pedido.id}"),
        ),
        pedido.id,
    )  # fmt: skip


async def pagamento_aprovado(db: AsyncSession, pedido: Any) -> None:
    """EM-04 (cliente) e EM-10 (admin)."""
    await _enfileirar(
        db, "EM-04", pedido.cliente_email, f"Pagamento aprovado — pedido {pedido.numero}",
        ConteudoEmail(
            titulo="Pagamento aprovado",
            preheader="Já estamos preparando seu pedido.",
            paragrafos=[
                f"Olá, {_primeiro_nome(pedido.cliente_nome)}! O pagamento de "
                f"{reais(pedido.total_centavos)} do pedido {pedido.numero} foi aprovado.",
                "Vamos separar os produtos e avisar quando forem enviados.",
            ],
            botao_texto="Acompanhar pedido",
            botao_link=_link(f"/minha-conta/pedidos/{pedido.numero}"),
        ),
        pedido.id,
    )  # fmt: skip
    await _enfileirar(
        db, "EM-10", await email_admin(db), f"Pagamento aprovado — {pedido.numero}",
        ConteudoEmail(
            titulo=f"Pagamento aprovado — {pedido.numero}",
            paragrafos=[
                f"{pedido.cliente_nome} · {reais(pedido.total_centavos)}.",
                "Próximo passo: separar o pedido, emitir a NF-e e enviar.",
            ],
            botao_texto="Abrir pedido no painel",
            botao_link=_link(f"/admin/pedidos/{pedido.id}"),
        ),
        pedido.id,
    )  # fmt: skip


async def pedido_enviado(db: AsyncSession, pedido: Any, nota: Any | None) -> None:
    """EM-05: enviado + rastreio + NF-e (RN-PED-04)."""
    envio = pedido.envio
    destaque = [
        f"{envio.transportadora} {envio.servico}",
        f"Código de rastreio: {envio.codigo_rastreio}",
    ]
    if envio.url_rastreio:
        destaque.append(f"Acompanhe: {envio.url_rastreio}")
    if nota is not None:
        destaque.append(f"NF-e nº {nota.numero} — chave {nota.chave_acesso}")
    await _enfileirar(
        db, "EM-05", pedido.cliente_email, f"Seu pedido {pedido.numero} foi enviado",
        ConteudoEmail(
            titulo="Pedido enviado",
            preheader=f"Rastreio {envio.codigo_rastreio}",
            paragrafos=[
                f"Olá, {_primeiro_nome(pedido.cliente_nome)}! Seu pedido {pedido.numero} "
                "saiu para entrega.",
                f"Prazo estimado: até {pedido.prazo_entrega_dias_uteis} dia(s) útil(eis). "
                "A nota fiscal (DANFE e XML) está disponível na página do pedido.",
            ],
            destaque="\n".join(destaque),
            botao_texto="Ver pedido e nota fiscal",
            botao_link=_link(f"/minha-conta/pedidos/{pedido.numero}"),
        ),
        pedido.id,
    )  # fmt: skip


async def pedido_entregue(db: AsyncSession, pedido: Any) -> None:
    """EM-06 — informa o prazo de arrependimento (CDC art. 49)."""
    limite = data_local(pedido.entregue_em) + timedelta(days=PRAZO_ARREPENDIMENTO_DIAS)
    await _enfileirar(
        db, "EM-06", pedido.cliente_email, f"Pedido {pedido.numero} entregue",
        ConteudoEmail(
            titulo="Pedido entregue",
            preheader="Obrigado por comprar na Elicibelts.",
            paragrafos=[
                f"Olá, {_primeiro_nome(pedido.cliente_nome)}! O pedido {pedido.numero} foi "
                "entregue.",
                f"Se precisar, você pode desistir da compra até {limite:%d/%m/%Y} "
                "(7 dias do recebimento). Para defeitos, o prazo é de 90 dias.",
            ],
            botao_texto="Ver pedido",
            botao_link=_link(f"/minha-conta/pedidos/{pedido.numero}"),
        ),
        pedido.id,
    )  # fmt: skip


# ----------------------------------------------------------------- cancelamento e estorno


async def pedido_cancelado(
    db: AsyncSession, pedido: Any, motivo: str, estorno_centavos: int | None,
    situacao_estorno: str | None, *, por_cliente: bool,
) -> None:  # fmt: skip
    """EM-07 (cliente) e, se o cliente pediu, EM-12 (admin)."""
    paragrafos = [
        f"Olá, {_primeiro_nome(pedido.cliente_nome)}! O pedido {pedido.numero} foi cancelado.",
        f"Motivo: {motivo}",
    ]
    if estorno_centavos:
        paragrafos.append(f"Estorno de {reais(estorno_centavos)}: {situacao_estorno}")
    await _enfileirar(
        db, "EM-07", pedido.cliente_email, f"Pedido {pedido.numero} cancelado",
        ConteudoEmail(
            titulo="Pedido cancelado",
            paragrafos=paragrafos,
            botao_texto="Ver pedido",
            botao_link=_link(f"/minha-conta/pedidos/{pedido.numero}"),
        ),
        pedido.id,
    )  # fmt: skip
    if por_cliente:
        texto = (
            f"Estorno de {reais(estorno_centavos)} a fazer."
            if estorno_centavos and situacao_estorno and "pendente" in situacao_estorno
            else "Nenhuma ação de estorno pendente."
        )
        await _enfileirar(
            db, "EM-12", await email_admin(db), f"Cliente cancelou o pedido {pedido.numero}",
            ConteudoEmail(
                titulo=f"Cancelamento pelo cliente — {pedido.numero}",
                paragrafos=[f"{pedido.cliente_nome} cancelou o pedido.", texto],
                botao_texto="Abrir pedido no painel",
                botao_link=_link(f"/admin/pedidos/{pedido.id}"),
            ),
            pedido.id,
        )  # fmt: skip


async def estorno_realizado(db: AsyncSession, pedido: Any, valor_centavos: int) -> None:
    """EM-07: confirmação do estorno feito."""
    await _enfileirar(
        db, "EM-07", pedido.cliente_email, f"Estorno realizado — pedido {pedido.numero}",
        ConteudoEmail(
            titulo="Estorno realizado",
            paragrafos=[
                f"Olá, {_primeiro_nome(pedido.cliente_nome)}! Devolvemos "
                f"{reais(valor_centavos)} referentes ao pedido {pedido.numero}.",
                "O comprovante está disponível na página do pedido.",
            ],
            botao_texto="Ver pedido",
            botao_link=_link(f"/minha-conta/pedidos/{pedido.numero}"),
        ),
        pedido.id,
    )  # fmt: skip


# -------------------------------------------------------------------------------- devoluções

SITUACOES_DEVOLUCAO = {
    "SOLICITADA": (
        "Recebemos sua solicitação de devolução",
        "Vamos analisar e enviar as instruções para devolver o produto.",
    ),
    "APROVADA": (
        "Devolução aprovada",
        "Siga as instruções abaixo para enviar o produto. O frete de retorno é por nossa conta.",
    ),
    "RECUSADA": ("Devolução recusada", "Veja o motivo abaixo. Em caso de dúvida, fale conosco."),
    "PRODUTO_RECEBIDO": (
        "Recebemos o produto devolvido",
        "O estorno do valor está em andamento.",
    ),
}


async def devolucao_atualizada(db: AsyncSession, pedido: Any, devolucao: Any) -> None:
    """EM-08 (cliente) — e EM-12 (admin) quando a devolução é solicitada.

    RN-DEV-05: a confirmação da solicitação de arrependimento é imediata.
    """
    titulo, explicacao = SITUACOES_DEVOLUCAO[devolucao.status]
    destaque = None
    if devolucao.status == "APROVADA":
        destaque = devolucao.instrucoes_envio
    elif devolucao.status == "RECUSADA":
        destaque = devolucao.justificativa_recusa
    paragrafos = [
        f"Olá, {_primeiro_nome(pedido.cliente_nome)}! {titulo} (nº {devolucao.id}, "
        f"pedido {pedido.numero}).",
        explicacao,
    ]
    if devolucao.valor_estorno_centavos and devolucao.status != "RECUSADA":
        paragrafos.append(f"Valor a ser estornado: {reais(devolucao.valor_estorno_centavos)}.")
    await _enfileirar(
        db, "EM-08", pedido.cliente_email, f"{titulo} — pedido {pedido.numero}",
        ConteudoEmail(
            titulo=titulo,
            paragrafos=paragrafos,
            destaque=destaque,
            botao_texto="Acompanhar devolução",
            botao_link=_link(f"/minha-conta/pedidos/{pedido.numero}"),
        ),
        pedido.id,
    )  # fmt: skip
    if devolucao.status == "SOLICITADA":
        tipo = "arrependimento" if devolucao.tipo == "ARREPENDIMENTO" else "defeito"
        await _enfileirar(
            db, "EM-12", await email_admin(db),
            f"Nova solicitação de devolução — {pedido.numero}",
            ConteudoEmail(
                titulo=f"Devolução nº {devolucao.id} ({tipo})",
                paragrafos=[f"{pedido.cliente_nome}: {devolucao.motivo}"],
                botao_texto="Analisar no painel",
                botao_link=_link(f"/admin/pedidos/{pedido.id}"),
            ),
            pedido.id,
        )  # fmt: skip


# ------------------------------------------------------------------------------- estoque


async def estoque_abaixo_do_minimo(
    db: AsyncSession, sku: str, nome: str, disponivel: int, minimo: int
) -> None:
    """EM-11 (RN-EST-07): enviado quando o disponível CRUZA o mínimo (não a cada venda)."""
    await _enfileirar(
        db, "EM-11", await email_admin(db), f"Estoque baixo: {sku} — {nome}",
        ConteudoEmail(
            titulo="Produto abaixo do estoque mínimo",
            paragrafos=[
                f"{nome} (SKU {sku}) está com {disponivel} unidade(s) disponível(is); "
                f"o mínimo definido é {minimo}.",
            ],
            botao_texto="Ver estoque",
            botao_link=_link("/admin/estoque"),
        ),
    )  # fmt: skip


# ------------------------------------------------------------------------------- financeiro


async def contas_a_pagar_vencendo(
    db: AsyncSession, contas: Sequence[Any], hoje: date, dias: int
) -> None:
    """EM-13: resumo diário das contas a pagar vencidas e que vencem nos próximos dias."""
    if not contas:
        return
    vencidas = [c for c in contas if c.vencimento_em < hoje]
    total = sum(c.valor_centavos for c in contas)
    linhas = [
        (
            f"{c.vencimento_em:%d/%m}{' (VENCIDA)' if c.vencimento_em < hoje else ''} — "
            f"{c.descricao}",
            reais(c.valor_centavos),
        )
        for c in contas
    ]
    await _enfileirar(
        db, "EM-13", await email_admin(db),
        f"Contas a pagar: {len(contas)} conta(s), {reais(total)}"
        + (f" — {len(vencidas)} vencida(s)" if vencidas else ""),
        ConteudoEmail(
            titulo="Contas a pagar vencendo",
            preheader=f"{len(contas)} conta(s) somando {reais(total)}",
            paragrafos=[
                "Contas a pagar vencidas ou com vencimento até "
                f"{hoje + timedelta(days=dias):%d/%m/%Y}.",
            ],
            linhas_tabela=[*linhas, ("Total", reais(total))],
            botao_texto="Abrir o financeiro",
            botao_link=_link("/admin/financeiro?tipo=PAGAR"),
        ),
    )  # fmt: skip
