"""Financeiro (doc 04 §6): plano de contas, fornecedores e lançamentos (pagar/receber).

RN-FIN-01..08. Lançamento nunca é excluído: é cancelado com motivo (RN-FIN-08).
"""

from datetime import date
from enum import StrEnum

from sqlalchemy import CheckConstraint, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.nucleo.banco import Base, ComDatasMixin


class TipoCategoria(StrEnum):
    RECEITA = "RECEITA"
    DESPESA = "DESPESA"


class GrupoDre(StrEnum):
    RECEITA_BRUTA = "RECEITA_BRUTA"
    DEDUCOES = "DEDUCOES"
    CMV = "CMV"
    DESPESAS_OPERACIONAIS = "DESPESAS_OPERACIONAIS"
    DESPESAS_FINANCEIRAS = "DESPESAS_FINANCEIRAS"
    OUTRAS_RECEITAS = "OUTRAS_RECEITAS"
    # Compra de mercadorias entra no CAIXA, mas não na DRE: o custo vai para a DRE como CMV
    # quando o produto é vendido (senão seria contado duas vezes).
    FORA_DA_DRE = "FORA_DA_DRE"


class CodigoCategoria(StrEnum):
    """Categorias usadas pelos lançamentos AUTOMÁTICOS (não podem ser excluídas/desativadas)."""

    VENDA_PRODUTOS = "VENDA_PRODUTOS"
    FRETE_COBRADO = "FRETE_COBRADO"
    DEVOLUCOES = "DEVOLUCOES"
    IMPOSTOS = "IMPOSTOS"
    FRETE_PAGO = "FRETE_PAGO"
    TAXAS_PAGAMENTO = "TAXAS_PAGAMENTO"
    COMPRA_MERCADORIAS = "COMPRA_MERCADORIAS"


class CategoriaFinanceira(ComDatasMixin, Base):
    __tablename__ = "categorias_financeiras"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), unique=True)
    tipo: Mapped[str] = mapped_column(String(10))
    grupo_dre: Mapped[str] = mapped_column(String(25))
    categoria_pai_id: Mapped[int | None] = mapped_column(ForeignKey("categorias_financeiras.id"))
    codigo_sistema: Mapped[str | None] = mapped_column(String(30), unique=True)
    eh_ativo: Mapped[bool] = mapped_column(default=True)


class Fornecedor(ComDatasMixin, Base):
    __tablename__ = "fornecedores"

    id: Mapped[int] = mapped_column(primary_key=True)
    razao_social: Mapped[str] = mapped_column(String(150))
    cnpj_cpf: Mapped[str | None] = mapped_column(String(14), unique=True)
    contato: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(254))
    telefone: Mapped[str | None] = mapped_column(String(20))
    eh_ativo: Mapped[bool] = mapped_column(default=True)


class TipoLancamento(StrEnum):
    RECEBER = "RECEBER"
    PAGAR = "PAGAR"


class StatusLancamento(StrEnum):
    ABERTA = "ABERTA"
    PAGA = "PAGA"
    CANCELADA = "CANCELADA"
    # VENCIDA não é gravada: é ABERTA com vencimento no passado (calculada na consulta).


class Recorrencia(StrEnum):
    NENHUMA = "NENHUMA"
    MENSAL = "MENSAL"


class Lancamento(ComDatasMixin, Base):
    __tablename__ = "lancamentos_financeiros"
    __table_args__ = (
        CheckConstraint("valor_centavos > 0", name="lancamento_valor_positivo"),
        CheckConstraint(
            "valor_pago_centavos IS NULL OR valor_pago_centavos >= 0", name="valor_pago_valido"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(10), index=True)
    descricao: Mapped[str] = mapped_column(String(200))
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categorias_financeiras.id"), index=True)
    pedido_id: Mapped[int | None] = mapped_column(ForeignKey("pedidos.id"), index=True)
    fornecedor_id: Mapped[int | None] = mapped_column(ForeignKey("fornecedores.id"), index=True)
    valor_centavos: Mapped[int]
    competencia_em: Mapped[date] = mapped_column(Date, index=True)  # DRE (RN-FIN-06)
    vencimento_em: Mapped[date] = mapped_column(Date, index=True)
    pago_em: Mapped[date | None] = mapped_column(Date, index=True)  # fluxo de caixa
    valor_pago_centavos: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(10), index=True)
    recorrencia: Mapped[str] = mapped_column(String(10), default=Recorrencia.NENHUMA)
    recorrencia_ativa: Mapped[bool] = mapped_column(default=False)
    lancamento_origem_id: Mapped[int | None] = mapped_column(
        ForeignKey("lancamentos_financeiros.id"), index=True
    )
    eh_automatico: Mapped[bool] = mapped_column(default=False)
    # Idempotência dos lançamentos automáticos (ex.: "pedido:12:produtos").
    chave_automatica: Mapped[str | None] = mapped_column(String(60), unique=True)
    observacao: Mapped[str | None] = mapped_column(String(500))
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))
