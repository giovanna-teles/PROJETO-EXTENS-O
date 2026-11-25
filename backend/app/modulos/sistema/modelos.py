"""Tabelas de infraestrutura."""

from sqlalchemy import CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.nucleo.banco import Base, ComDatasMixin


class Sequencia(ComDatasMixin, Base):
    """Contadores nomeados, usados para numeração legível sem colisão.

    Ex.: número do pedido ELC-2026-000123 (RN-PED-07).
    """

    __tablename__ = "sequencias"
    __table_args__ = (CheckConstraint("ultimo_valor >= 0", name="ultimo_valor_nao_negativo"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(60), unique=True)
    ultimo_valor: Mapped[int] = mapped_column(Integer, default=0)
