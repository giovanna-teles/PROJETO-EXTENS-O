"""Configurações em formato chave → valor (JSON), validadas por esquemas Pydantic."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.nucleo.banco import Base, DataHoraUTC, agora_utc


class Configuracao(Base):
    __tablename__ = "configuracoes"

    chave: Mapped[str] = mapped_column(String(50), primary_key=True)
    valor: Mapped[dict[str, Any]] = mapped_column(JSON)
    atualizado_em: Mapped[datetime] = mapped_column(
        DataHoraUTC, default=agora_utc, onupdate=agora_utc
    )
