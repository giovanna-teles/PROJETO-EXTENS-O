"""Movimentações de estoque — tabela SOMENTE de inserção (trilha completa, RN-EST-02)."""

from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.nucleo.banco import Base, ComDatasMixin


class TipoMovimentacao(StrEnum):
    ENTRADA = "ENTRADA"  # compra / recebimento de fornecedor
    RESERVA = "RESERVA"  # pedido criado (RN-EST-04)
    LIBERACAO_RESERVA = "LIBERACAO_RESERVA"  # pedido cancelado/expirado (RN-EST-05)
    SAIDA = "SAIDA"  # pagamento confirmado: baixa definitiva da reserva
    DEVOLUCAO = "DEVOLUCAO"  # produto devolvido em condições de venda
    AJUSTE_POSITIVO = "AJUSTE_POSITIVO"  # inventário (motivo obrigatório)
    AJUSTE_NEGATIVO = "AJUSTE_NEGATIVO"  # inventário (motivo obrigatório)
    PERDA = "PERDA"  # avaria / defeito (RN-EST-08)


# Tipos que o administrador registra manualmente; os demais são gerados pelo sistema (pedidos).
TIPOS_MANUAIS = frozenset(
    {
        TipoMovimentacao.ENTRADA,
        TipoMovimentacao.AJUSTE_POSITIVO,
        TipoMovimentacao.AJUSTE_NEGATIVO,
        TipoMovimentacao.PERDA,
    }
)
TIPOS_COM_MOTIVO_OBRIGATORIO = frozenset(
    {TipoMovimentacao.AJUSTE_POSITIVO, TipoMovimentacao.AJUSTE_NEGATIVO, TipoMovimentacao.PERDA}
)


class MovimentacaoEstoque(ComDatasMixin, Base):
    __tablename__ = "movimentacoes_estoque"
    __table_args__ = (CheckConstraint("quantidade > 0", name="quantidade_positiva"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(20), index=True)
    quantidade: Mapped[int]
    fisico_antes: Mapped[int]
    fisico_depois: Mapped[int]
    reservado_antes: Mapped[int]
    reservado_depois: Mapped[int]
    custo_unitario_centavos: Mapped[int | None]
    # A chave estrangeira para pedidos é criada junto com a tabela de pedidos (Etapa 5).
    pedido_id: Mapped[int | None] = mapped_column(index=True)
    documento_referencia: Mapped[str | None] = mapped_column(String(60))
    motivo: Mapped[str | None] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))
