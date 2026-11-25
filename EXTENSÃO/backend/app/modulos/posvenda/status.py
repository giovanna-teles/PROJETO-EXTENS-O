"""Mudanças manuais de status pelo administrador (RF-ADM-09, RN-PED-01..05)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.auditoria import servico as auditoria
from app.modulos.pedidos.modelos import Pedido, StatusPedido
from app.modulos.pedidos.servico import mudar_status, obter_pedido_admin
from app.modulos.posvenda.devolucoes import cancelar_pedido
from app.modulos.posvenda.envios import marcar_entregue, marcar_enviado
from app.modulos.usuarios.modelos import Usuario
from app.nucleo.requisicao import ContextoRequisicao


async def alterar_status_admin(
    db: AsyncSession, admin: Usuario, pedido_id: int, novo: StatusPedido,
    observacao: str | None, ctx: ContextoRequisicao,
) -> Pedido:  # fmt: skip
    pedido = await obter_pedido_admin(db, pedido_id)
    if novo == StatusPedido.CANCELADO:
        await cancelar_pedido(
            db, pedido, admin.id, observacao or "Cancelado pela loja.", None,
            por_cliente=False, ctx_ip=ctx.ip,
        )  # fmt: skip
    elif novo == StatusPedido.EM_SEPARACAO:
        await mudar_status(db, pedido, novo, admin.id, observacao)
        await auditoria.registrar(
            db, acao="PEDIDO_EM_SEPARACAO", usuario_id=admin.id, entidade="pedidos",
            entidade_id=pedido.id, ip=ctx.ip,
        )  # fmt: skip
    elif novo == StatusPedido.ENVIADO:
        await marcar_enviado(db, admin, pedido, observacao, ctx.ip)
    else:  # ENTREGUE (o esquema de entrada só aceita estes quatro)
        await marcar_entregue(db, admin.id, pedido, observacao, ctx.ip)
    await db.commit()
    return await obter_pedido_admin(db, pedido_id)
