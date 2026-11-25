"""Tabelas de descontos (doc 04 §3): cupons, usos de cupom e faixas por quantidade."""

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.nucleo.banco import Base, ComDatasMixin, DataHoraUTC


class Cupom(ComDatasMixin, Base):
    __tablename__ = "cupons"
    __table_args__ = (
        CheckConstraint("tipo IN ('PERCENTUAL', 'VALOR_FIXO')", name="tipo_valido"),
        CheckConstraint("escopo IN ('TODOS', 'CATEGORIAS', 'PRODUTOS')", name="escopo_valido"),
        CheckConstraint(
            "valor > 0 AND (tipo <> 'PERCENTUAL' OR valor <= 100)", name="valor_valido"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(30), unique=True)
    descricao: Mapped[str | None] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(12))
    valor: Mapped[int]  # % (1 a 100) ou centavos
    valido_de: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    valido_ate: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    valor_minimo_pedido_centavos: Mapped[int] = mapped_column(default=0)
    limite_usos_total: Mapped[int | None]
    limite_usos_por_cliente: Mapped[int | None]
    escopo: Mapped[str] = mapped_column(String(12), default="TODOS")
    ids_escopo: Mapped[list[int] | None] = mapped_column(JSON)
    eh_ativo: Mapped[bool] = mapped_column(default=True)


class UsoCupom(ComDatasMixin, Base):
    """Cada pedido que usou um cupom (registrado na criação do pedido — Etapa 5)."""

    __tablename__ = "usos_cupom"

    id: Mapped[int] = mapped_column(primary_key=True)
    cupom_id: Mapped[int] = mapped_column(ForeignKey("cupons.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    pedido_id: Mapped[int | None] = mapped_column(ForeignKey("pedidos.id"), index=True)


class FaixaDescontoQuantidade(ComDatasMixin, Base):
    """RN-DES-03: ex.: a partir de 10 unidades, 5% de desconto."""

    __tablename__ = "faixas_desconto_quantidade"
    __table_args__ = (
        UniqueConstraint("produto_id", "quantidade_minima"),
        CheckConstraint("quantidade_minima > 1", name="quantidade_minima_valida"),
        CheckConstraint(
            "percentual_desconto > 0 AND percentual_desconto < 100", name="percentual_valido"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(
        ForeignKey("produtos.id", ondelete="CASCADE"), index=True
    )
    quantidade_minima: Mapped[int]
    percentual_desconto: Mapped[int]
