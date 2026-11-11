"""Tabelas do pós-venda (doc 04 §5): envios, notas fiscais, estornos e devoluções.

Regras: RN-PED-04/05, RN-NFE-01..04, RN-DEV-01..08, RN-EST-03/08, RN-FRE-03.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, CheckConstraint, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.nucleo.banco import Base, ComDatasMixin, DataHoraUTC


class StatusEnvio(StrEnum):
    AGUARDANDO_POSTAGEM = "AGUARDANDO_POSTAGEM"  # etiqueta pronta / rastreio informado
    POSTADO = "POSTADO"
    ENTREGUE = "ENTREGUE"


class ProvedorEnvio(StrEnum):
    MANUAL = "MANUAL"  # admin informa o rastreio (etiqueta comprada fora do sistema)
    SIMULADO = "SIMULADO"  # somente desenvolvimento/testes
    MELHOR_ENVIO = "MELHOR_ENVIO"


class Envio(ComDatasMixin, Base):
    __tablename__ = "envios"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"), unique=True)
    provedor: Mapped[str] = mapped_column(String(20))
    transportadora: Mapped[str] = mapped_column(String(60))
    servico: Mapped[str] = mapped_column(String(60))
    id_externo: Mapped[str | None] = mapped_column(String(100))
    codigo_rastreio: Mapped[str | None] = mapped_column(String(50), index=True)
    url_rastreio: Mapped[str | None] = mapped_column(String(300))
    etiqueta_url: Mapped[str | None] = mapped_column(String(500))
    etiqueta_arquivo: Mapped[str | None] = mapped_column(String(100))
    custo_real_centavos: Mapped[int | None]  # RN-FRE-03: custo da etiqueta ≠ frete cobrado
    status: Mapped[str] = mapped_column(String(25))
    eventos_rastreio: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON)
    rastreio_atualizado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    postado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    entregue_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)


class TipoNotaFiscal(StrEnum):
    SAIDA = "SAIDA"  # venda
    DEVOLUCAO = "DEVOLUCAO"  # retorno de mercadoria (emitida fora do sistema por enquanto)


class StatusNotaFiscal(StrEnum):
    PROCESSANDO = "PROCESSANDO"
    AUTORIZADA = "AUTORIZADA"
    REJEITADA = "REJEITADA"
    CANCELADA = "CANCELADA"


class ProvedorNotaFiscal(StrEnum):
    SIMULADO = "SIMULADO"  # sem valor fiscal — desenvolvimento/testes
    MANUAL = "MANUAL"  # XML emitido fora (emissor da SEFAZ/contador) e anexado pelo admin


class NotaFiscal(ComDatasMixin, Base):
    __tablename__ = "notas_fiscais"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(10))
    provedor: Mapped[str] = mapped_column(String(20))
    numero: Mapped[int | None]
    serie: Mapped[int | None]
    chave_acesso: Mapped[str | None] = mapped_column(String(44), unique=True)
    status: Mapped[str] = mapped_column(String(15), index=True)
    mensagem: Mapped[str | None] = mapped_column(String(500))  # retorno da SEFAZ/provedor
    xml_arquivo: Mapped[str | None] = mapped_column(String(100))
    danfe_arquivo: Mapped[str | None] = mapped_column(String(100))
    autorizada_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    cancelada_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    justificativa_cancelamento: Mapped[str | None] = mapped_column(String(255))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))


class StatusEstorno(StrEnum):
    PENDENTE = "PENDENTE"
    CONCLUIDO = "CONCLUIDO"


class MetodoEstorno(StrEnum):
    PIX_MANUAL = "PIX_MANUAL"  # admin faz o Pix para a chave informada pelo cliente
    GATEWAY = "GATEWAY"  # devolvido pelo próprio gateway (RN-DEV-04)


class Estorno(ComDatasMixin, Base):
    """Devolução de dinheiro ao cliente (pedido pago cancelado ou devolução aprovada)."""

    __tablename__ = "estornos"
    __table_args__ = (CheckConstraint("valor_centavos > 0", name="estorno_valor_positivo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"), index=True)
    devolucao_id: Mapped[int | None] = mapped_column(ForeignKey("devolucoes.id"), index=True)
    valor_centavos: Mapped[int]
    metodo: Mapped[str] = mapped_column(String(15))
    status: Mapped[str] = mapped_column(String(12), index=True)
    motivo: Mapped[str] = mapped_column(String(255))
    # Chave Pix do cliente para receber: dado pessoal → cifrada em repouso (doc 05).
    chave_pix_cifrada: Mapped[str | None] = mapped_column(String(500))
    id_externo: Mapped[str | None] = mapped_column(String(100))
    comprovante_arquivo: Mapped[str | None] = mapped_column(String(100))
    concluido_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    concluido_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL")
    )


class TipoDevolucao(StrEnum):
    ARREPENDIMENTO = "ARREPENDIMENTO"  # CDC art. 49 — 7 dias do recebimento
    DEFEITO = "DEFEITO"  # CDC art. 26, II — 90 dias (bem durável)


class StatusDevolucao(StrEnum):
    """RN-DEV-08: SOLICITADA → APROVADA → PRODUTO_RECEBIDO → ESTORNADA (ou RECUSADA)."""

    SOLICITADA = "SOLICITADA"
    APROVADA = "APROVADA"
    PRODUTO_RECEBIDO = "PRODUTO_RECEBIDO"
    ESTORNADA = "ESTORNADA"
    RECUSADA = "RECUSADA"


class DestinoItemDevolvido(StrEnum):
    VENDAVEL = "VENDAVEL"  # volta ao estoque (DEVOLUCAO)
    AVARIADO = "AVARIADO"  # RN-EST-08: entra e sai como PERDA — não volta à venda


class Devolucao(ComDatasMixin, Base):
    __tablename__ = "devolucoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(15))
    status: Mapped[str] = mapped_column(String(20), index=True)
    motivo: Mapped[str] = mapped_column(String(1000))
    data_constatacao: Mapped[date | None] = mapped_column(Date)  # defeito: quando percebeu
    chave_pix_cifrada: Mapped[str | None] = mapped_column(String(500))
    instrucoes_envio: Mapped[str | None] = mapped_column(String(2000))
    justificativa_recusa: Mapped[str | None] = mapped_column(String(500))
    valor_estorno_centavos: Mapped[int | None]
    aprovada_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    recusada_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    recebido_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    estornado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)

    itens: Mapped[list["ItemDevolucao"]] = relationship(
        order_by="ItemDevolucao.id", lazy="raise", cascade="all, delete-orphan"
    )


class ItemDevolucao(Base):
    __tablename__ = "itens_devolucao"
    __table_args__ = (CheckConstraint("quantidade > 0", name="devolucao_quantidade_positiva"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    devolucao_id: Mapped[int] = mapped_column(ForeignKey("devolucoes.id"), index=True)
    item_pedido_id: Mapped[int] = mapped_column(ForeignKey("itens_pedido.id"), index=True)
    quantidade: Mapped[int]
    destino: Mapped[str | None] = mapped_column(String(10))
