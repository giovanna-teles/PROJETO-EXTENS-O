"""Tabela de frete manual (RN-FRE-02): usada enquanto não há conta no agregador de fretes."""

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.nucleo.banco import Base, ComDatasMixin

TODAS_AS_UFS = "*"


class FaixaFrete(ComDatasMixin, Base):
    """Preço de um serviço de entrega para uma UF (ou todas) até um peso máximo."""

    __tablename__ = "faixas_frete"
    __table_args__ = (
        CheckConstraint("peso_maximo_gramas > 0", name="peso_positivo"),
        CheckConstraint("preco_centavos >= 0", name="preco_nao_negativo"),
        CheckConstraint("prazo_dias_uteis > 0", name="prazo_positivo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    servico: Mapped[str] = mapped_column(String(40))  # ex.: "Econômico", "Expresso"
    uf: Mapped[str] = mapped_column(String(2), default=TODAS_AS_UFS)
    peso_maximo_gramas: Mapped[int]
    preco_centavos: Mapped[int]
    prazo_dias_uteis: Mapped[int]
