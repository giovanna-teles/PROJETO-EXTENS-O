"""Tabelas de sessões e tokens de uso único (doc 04 §2).

Tokens e sessões são guardados apenas como hash SHA-256: um vazamento do banco
não permite sequestrar sessões nem usar links de e-mail.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.nucleo.banco import Base, ComDatasMixin, DataHoraUTC


class FinalidadeToken(StrEnum):
    CONFIRMAR_EMAIL = "CONFIRMAR_EMAIL"
    REDEFINIR_SENHA = "REDEFINIR_SENHA"


class Sessao(ComDatasMixin, Base):
    __tablename__ = "sessoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expira_em: Mapped[datetime] = mapped_column(DataHoraUTC)
    ultimo_acesso_em: Mapped[datetime] = mapped_column(DataHoraUTC)
    ip: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    revogada_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)


class TokenUsoUnico(ComDatasMixin, Base):
    __tablename__ = "tokens_uso_unico"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    finalidade: Mapped[str] = mapped_column(String(30))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expira_em: Mapped[datetime] = mapped_column(DataHoraUTC)
    usado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
