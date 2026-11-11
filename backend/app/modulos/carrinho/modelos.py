"""Carrinho salvo do cliente logado (o do visitante fica no navegador e é unido no login).

RN-EST-06: o carrinho NÃO reserva estoque; a disponibilidade é revalidada no checkout e,
de forma atômica, na criação do pedido.
"""

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.nucleo.banco import Base, ComDatasMixin


class Carrinho(ComDatasMixin, Base):
    __tablename__ = "carrinhos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), unique=True
    )
    cupom_codigo: Mapped[str | None] = mapped_column(String(30))


class ItemCarrinho(ComDatasMixin, Base):
    __tablename__ = "itens_carrinho"
    __table_args__ = (
        UniqueConstraint("carrinho_id", "produto_id"),
        CheckConstraint("quantidade > 0", name="quantidade_positiva"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    carrinho_id: Mapped[int] = mapped_column(
        ForeignKey("carrinhos.id", ondelete="CASCADE"), index=True
    )
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id", ondelete="CASCADE"))
    quantidade: Mapped[int]
