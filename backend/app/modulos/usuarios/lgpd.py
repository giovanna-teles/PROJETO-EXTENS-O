"""LGPD (doc 05 §5) — dados dos pedidos e do pós-venda na exportação e na exclusão de conta.

Etapa 10: a exportação (art. 18, II e V) passa a trazer pedidos, devoluções e estornos; a
exclusão (art. 18, VI) passa a limpar o que as Etapas 5–8 criaram:
- chaves Pix dos estornos JÁ CONCLUÍDOS e das devoluções encerradas (a finalidade acabou);
  as de estornos pendentes ficam, porque a loja ainda precisa devolver o dinheiro;
- e-mail e telefone copiados nos pedidos (não são exigidos pela legislação fiscal). Nome,
  documento e endereço de entrega ficam, pelo prazo fiscal de 5 anos (LGPD art. 16, I);
- as cópias dos e-mails automáticos enviados ao titular e dos avisos ao admin sobre os pedidos
  dele (fila de saída).
"""

from datetime import date, datetime
from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modulos.notificacoes.modelos import EmailSaida
from app.modulos.pedidos.modelos import Pedido
from app.modulos.posvenda.modelos import Devolucao, Estorno, StatusDevolucao, StatusEstorno

ENCERRADAS = (StatusDevolucao.ESTORNADA, StatusDevolucao.RECUSADA)


def _valor(v: Any) -> Any:
    return v.isoformat() if isinstance(v, (date, datetime)) else v


async def pedidos_do_titular(db: AsyncSession, usuario_id: int) -> list[dict[str, Any]]:
    pedidos = await db.scalars(
        select(Pedido)
        .where(Pedido.usuario_id == usuario_id)
        .options(
            selectinload(Pedido.itens),
            selectinload(Pedido.estornos),
            selectinload(Pedido.devolucoes).selectinload(Devolucao.itens),
        )
        .order_by(Pedido.id)
    )
    resultado = []
    for p in pedidos:
        resultado.append({
            "numero": p.numero, "status": p.status, "criado_em": _valor(p.criado_em),
            "pago_em": _valor(p.pago_em), "entregue_em": _valor(p.entregue_em),
            "cancelado_em": _valor(p.cancelado_em), "forma_pagamento": p.forma_pagamento,
            "total_centavos": p.total_centavos, "frete_centavos": p.frete_centavos,
            "entrega": {
                "destinatario": p.entrega_destinatario, "cep": p.entrega_cep,
                "logradouro": p.entrega_logradouro, "numero": p.entrega_numero,
                "complemento": p.entrega_complemento, "bairro": p.entrega_bairro,
                "cidade": p.entrega_cidade, "uf": p.entrega_uf,
            },
            "itens": [
                {"sku": i.sku, "nome": i.nome, "quantidade": i.quantidade,
                 "total_centavos": i.total_centavos}
                for i in p.itens
            ],
            "devolucoes": [
                {"tipo": d.tipo, "status": d.status, "motivo": d.motivo,
                 "criado_em": _valor(d.criado_em),
                 "valor_estorno_centavos": d.valor_estorno_centavos}
                for d in p.devolucoes
            ],
            # A chave Pix fica de fora: está cifrada e não é necessária para o titular.
            "estornos": [
                {"valor_centavos": e.valor_centavos, "status": e.status,
                 "concluido_em": _valor(e.concluido_em)}
                for e in p.estornos
            ],
        })  # fmt: skip
    return resultado


async def anonimizar_relacionados(
    db: AsyncSession, usuario_id: int, email_original: str, email_anonimo: str
) -> None:
    """Chamada dentro da transação de exclusão de conta (não faz commit)."""
    ids_pedidos = select(Pedido.id).where(Pedido.usuario_id == usuario_id)
    await db.execute(
        update(Pedido)
        .where(Pedido.usuario_id == usuario_id)
        .values(cliente_email=email_anonimo, cliente_telefone="")
    )
    await db.execute(
        update(Estorno)
        .where(Estorno.pedido_id.in_(ids_pedidos), Estorno.status == StatusEstorno.CONCLUIDO)
        .values(chave_pix_cifrada=None)
    )
    await db.execute(
        update(Devolucao)
        .where(Devolucao.pedido_id.in_(ids_pedidos), Devolucao.status.in_(ENCERRADAS))
        .values(chave_pix_cifrada=None)
    )
    removido = "(conteúdo removido — conta excluída pelo titular, LGPD)"
    # E-mails ao titular e os avisos ao admin sobre os pedidos dele (citam nome e endereço).
    await db.execute(
        update(EmailSaida)
        .where(EmailSaida.destinatario == email_original)
        .values(destinatario=email_anonimo)
    )
    await db.execute(
        update(EmailSaida)
        .where(or_(EmailSaida.destinatario == email_anonimo, EmailSaida.pedido_id.in_(ids_pedidos)))
        .values(texto=removido, html=f"<p>{removido}</p>")
    )
