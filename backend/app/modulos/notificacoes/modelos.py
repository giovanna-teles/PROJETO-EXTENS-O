"""Fila de saída de e-mails (padrão "outbox").

O e-mail é gravado NA MESMA transação da operação que o gerou (pedido, pagamento, devolução…):
se a operação for desfeita, o e-mail some junto; se o envio falhar, ele é tentado de novo.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.nucleo.banco import Base, ComDatasMixin, DataHoraUTC


class StatusEmail(StrEnum):
    PENDENTE = "PENDENTE"
    ENVIANDO = "ENVIANDO"  # reivindicado por um processo (evita envio duplicado)
    ENVIADO = "ENVIADO"
    FALHOU = "FALHOU"  # esgotou as tentativas — o admin pode reenviar


class EmailSaida(ComDatasMixin, Base):
    __tablename__ = "emails_saida"

    id: Mapped[int] = mapped_column(primary_key=True)
    evento: Mapped[str] = mapped_column(String(10), index=True)  # EM-03, EM-09…
    destinatario: Mapped[str] = mapped_column(String(254))
    assunto: Mapped[str] = mapped_column(String(200))
    texto: Mapped[str] = mapped_column(Text)
    html: Mapped[str] = mapped_column(Text)
    pedido_id: Mapped[int | None] = mapped_column(index=True)  # referência (sem FK: histórico)
    status: Mapped[str] = mapped_column(String(10), index=True, default=StatusEmail.PENDENTE)
    tentativas: Mapped[int] = mapped_column(default=0)
    proxima_tentativa_em: Mapped[datetime | None] = mapped_column(DataHoraUTC, index=True)
    ultimo_erro: Mapped[str | None] = mapped_column(String(200))
    enviado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
