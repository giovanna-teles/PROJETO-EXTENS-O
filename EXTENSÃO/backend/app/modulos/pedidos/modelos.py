"""Tabelas de pedidos e pagamentos (doc 04 §5).

O pedido guarda CÓPIAS (snapshots) dos dados do cliente, do endereço e dos produtos no momento
da compra (RN-PRO-04): mudanças posteriores no cadastro não alteram pedidos já feitos.
"""

from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

# Importado de verdade (não só para tipagem): o mapeamento das relações abaixo precisa das
# classes registradas. O módulo do pós-venda não importa este, então não há ciclo.
from app.modulos.posvenda.modelos import Devolucao, Envio, Estorno, NotaFiscal
from app.nucleo.banco import Base, ComDatasMixin, DataHoraUTC, agora_utc


class StatusPedido(StrEnum):
    AGUARDANDO_PAGAMENTO = "AGUARDANDO_PAGAMENTO"
    PAGO = "PAGO"
    EM_SEPARACAO = "EM_SEPARACAO"
    ENVIADO = "ENVIADO"
    ENTREGUE = "ENTREGUE"
    CANCELADO = "CANCELADO"
    DEVOLVIDO = "DEVOLVIDO"


class FormaPagamento(StrEnum):
    PIX_MANUAL = "PIX_MANUAL"  # cliente paga pela chave e envia o comprovante
    TRANSFERENCIA = "TRANSFERENCIA"  # idem, por TED/depósito
    PIX = "PIX"  # Pix com confirmação automática pelo gateway


class StatusPagamento(StrEnum):
    PENDENTE = "PENDENTE"
    EM_ANALISE = "EM_ANALISE"  # comprovante enviado, aguardando o admin
    APROVADO = "APROVADO"
    RECUSADO = "RECUSADO"
    CANCELADO = "CANCELADO"
    ESTORNADO = "ESTORNADO"  # valor integral devolvido (pedido pago cancelado)


class Pedido(ComDatasMixin, Base):
    __tablename__ = "pedidos"
    __table_args__ = (
        UniqueConstraint("usuario_id", "chave_idempotencia"),
        CheckConstraint("total_centavos >= 0", name="total_nao_negativo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[str] = mapped_column(String(20), unique=True)  # ELC-AAAA-NNNNNN
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    status: Mapped[str] = mapped_column(String(25), index=True)
    chave_idempotencia: Mapped[str | None] = mapped_column(String(64))

    # Snapshot do cliente
    cliente_nome: Mapped[str] = mapped_column(String(150))
    cliente_tipo_pessoa: Mapped[str | None] = mapped_column(String(2))
    cliente_documento: Mapped[str | None] = mapped_column(String(14))
    cliente_inscricao_estadual: Mapped[str | None] = mapped_column(String(20))
    cliente_email: Mapped[str] = mapped_column(String(254))
    cliente_telefone: Mapped[str] = mapped_column(String(20))

    # Snapshot do endereço de entrega
    entrega_destinatario: Mapped[str] = mapped_column(String(150))
    entrega_cep: Mapped[str] = mapped_column(String(8))
    entrega_logradouro: Mapped[str] = mapped_column(String(200))
    entrega_numero: Mapped[str] = mapped_column(String(20))
    entrega_complemento: Mapped[str | None] = mapped_column(String(100))
    entrega_bairro: Mapped[str] = mapped_column(String(100))
    entrega_cidade: Mapped[str] = mapped_column(String(100))
    entrega_uf: Mapped[str] = mapped_column(String(2))
    entrega_codigo_ibge: Mapped[str | None] = mapped_column(String(7))

    # Valores (centavos — ADR-08), na ordem de cálculo RN-DES-06
    subtotal_bruto_centavos: Mapped[int]
    desconto_quantidade_centavos: Mapped[int]
    subtotal_centavos: Mapped[int]
    cupom_id: Mapped[int | None] = mapped_column(ForeignKey("cupons.id"))
    cupom_codigo: Mapped[str | None] = mapped_column(String(30))
    desconto_cupom_centavos: Mapped[int]
    desconto_pagamento_centavos: Mapped[int]
    frete_centavos: Mapped[int]
    total_centavos: Mapped[int]

    # Entrega e pagamento escolhidos
    frete_codigo: Mapped[str] = mapped_column(String(40))
    frete_servico: Mapped[str] = mapped_column(String(60))
    frete_transportadora: Mapped[str] = mapped_column(String(60))
    prazo_entrega_dias_uteis: Mapped[int]
    forma_pagamento: Mapped[str] = mapped_column(String(20))

    # Datas e controle
    expira_em: Mapped[datetime | None] = mapped_column(DataHoraUTC, index=True)
    pago_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    enviado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    entregue_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)  # início dos prazos do CDC
    cancelado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255))
    observacao_interna: Mapped[str | None] = mapped_column(String(1000))
    eh_teste: Mapped[bool] = mapped_column(default=False)

    itens: Mapped[list["ItemPedido"]] = relationship(
        back_populates="pedido", order_by="ItemPedido.id", lazy="raise"
    )
    historico: Mapped[list["HistoricoStatusPedido"]] = relationship(
        order_by="HistoricoStatusPedido.id", lazy="raise"
    )
    pagamentos: Mapped[list["Pagamento"]] = relationship(order_by="Pagamento.id", lazy="raise")
    # Pós-venda (Etapa 6)
    envio: Mapped["Envio | None"] = relationship(lazy="raise", uselist=False)
    notas_fiscais: Mapped[list["NotaFiscal"]] = relationship(order_by="NotaFiscal.id", lazy="raise")
    estornos: Mapped[list["Estorno"]] = relationship(order_by="Estorno.id", lazy="raise")
    devolucoes: Mapped[list["Devolucao"]] = relationship(order_by="Devolucao.id", lazy="raise")


class ItemPedido(ComDatasMixin, Base):
    __tablename__ = "itens_pedido"
    __table_args__ = (CheckConstraint("quantidade > 0", name="quantidade_positiva"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"), index=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), index=True)
    # Snapshot do produto (RN-PRO-04)
    sku: Mapped[str] = mapped_column(String(40))
    nome: Mapped[str] = mapped_column(String(150))
    ncm: Mapped[str] = mapped_column(String(8))
    quantidade: Mapped[int]
    preco_unitario_centavos: Mapped[int]  # vigente na compra (promoção incluída)
    percentual_desconto_quantidade: Mapped[int]
    preco_unitario_final_centavos: Mapped[int]  # após desconto por quantidade
    desconto_cupom_centavos: Mapped[int]  # parte do cupom rateada para este item
    custo_unitario_centavos: Mapped[int]  # para o CMV/margem (RN-FIN-02)
    total_centavos: Mapped[int]

    pedido: Mapped[Pedido] = relationship(back_populates="itens", lazy="raise")


class HistoricoStatusPedido(Base):
    """Linha do tempo do pedido (RN-PED-06) — somente inserção."""

    __tablename__ = "historico_status_pedido"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"), index=True)
    status_anterior: Mapped[str | None] = mapped_column(String(25))
    status_novo: Mapped[str] = mapped_column(String(25))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))
    observacao: Mapped[str | None] = mapped_column(String(500))
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)


class Pagamento(ComDatasMixin, Base):
    __tablename__ = "pagamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"), index=True)
    provedor: Mapped[str] = mapped_column(String(20))  # MANUAL | SIMULADO | (gateway real)
    metodo: Mapped[str] = mapped_column(String(20))
    id_externo: Mapped[str | None] = mapped_column(String(100), unique=True)
    status: Mapped[str] = mapped_column(String(15), index=True)
    valor_centavos: Mapped[int]
    taxa_centavos: Mapped[int] = mapped_column(default=0)  # tarifa do gateway (RN-FIN-03)
    instrucoes: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    comprovante_arquivo: Mapped[str | None] = mapped_column(String(100))
    comprovante_enviado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    aprovado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    aprovado_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL")
    )
    observacao: Mapped[str | None] = mapped_column(String(500))


class EventoWebhook(Base):
    """Avisos recebidos do gateway — garante processamento único (RN-PAG-05)."""

    __tablename__ = "eventos_webhook"
    __table_args__ = (UniqueConstraint("provedor", "id_evento"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    provedor: Mapped[str] = mapped_column(String(20))
    id_evento: Mapped[str] = mapped_column(String(100))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    processado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    erro: Mapped[str | None] = mapped_column(String(500))
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)
