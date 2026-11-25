"""Tabelas de usuários, endereços e consentimentos (doc 04 §2)."""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import JSON, CheckConstraint, Date, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.nucleo.banco import Base, ComDatasMixin, DataHoraUTC


class PerfilUsuario(StrEnum):
    ADMIN = "ADMIN"
    CLIENTE = "CLIENTE"


class TipoPessoa(StrEnum):
    PF = "PF"
    PJ = "PJ"


class DocumentoLegal(StrEnum):
    TERMOS = "TERMOS"
    PRIVACIDADE = "PRIVACIDADE"


class Usuario(ComDatasMixin, Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint("perfil IN ('ADMIN', 'CLIENTE')", name="perfil_valido"),
        CheckConstraint(
            "tipo_pessoa IS NULL OR tipo_pessoa IN ('PF', 'PJ')", name="tipo_pessoa_valido"
        ),
        CheckConstraint("tentativas_login_falhas >= 0", name="tentativas_nao_negativas"),
        # RN-ADM-01: existe um ÚNICO administrador — garantido pelo próprio banco.
        Index(
            "uq_usuarios_administrador_unico",
            "perfil",
            unique=True,
            sqlite_where=text("perfil = 'ADMIN'"),
            postgresql_where=text("perfil = 'ADMIN'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    perfil: Mapped[str] = mapped_column(String(10))
    tipo_pessoa: Mapped[str | None] = mapped_column(String(2))
    nome: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    email_confirmado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    senha_hash: Mapped[str] = mapped_column(String(255))
    telefone: Mapped[str] = mapped_column(String(20))

    # Pessoa física
    cpf: Mapped[str | None] = mapped_column(String(11), unique=True)
    data_nascimento: Mapped[date | None] = mapped_column(Date)

    # Pessoa jurídica (CNPJ pode ser alfanumérico — 14 caracteres)
    cnpj: Mapped[str | None] = mapped_column(String(14), unique=True)
    razao_social: Mapped[str | None] = mapped_column(String(150))
    nome_fantasia: Mapped[str | None] = mapped_column(String(150))
    inscricao_estadual: Mapped[str | None] = mapped_column(String(20))

    # 2FA do administrador (segredo cifrado; códigos de recuperação guardados como hash)
    totp_segredo_cifrado: Mapped[str | None] = mapped_column(String(255))
    totp_ultimo_contador: Mapped[int | None]
    codigos_recuperacao: Mapped[list[str] | None] = mapped_column(JSON)

    # Bloqueios
    eh_bloqueado: Mapped[bool] = mapped_column(default=False)
    motivo_bloqueio: Mapped[str | None] = mapped_column(String(255))
    tentativas_login_falhas: Mapped[int] = mapped_column(default=0)
    bloqueado_ate: Mapped[datetime | None] = mapped_column(DataHoraUTC)

    ultimo_login_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    anonimizado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)

    enderecos: Mapped[list["Endereco"]] = relationship(
        back_populates="usuario", order_by="Endereco.id", lazy="raise"
    )

    @property
    def eh_admin(self) -> bool:
        return self.perfil == PerfilUsuario.ADMIN

    @property
    def documento(self) -> str | None:
        return self.cpf or self.cnpj


class Endereco(ComDatasMixin, Base):
    __tablename__ = "enderecos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    apelido: Mapped[str | None] = mapped_column(String(40))
    destinatario: Mapped[str] = mapped_column(String(150))
    cep: Mapped[str] = mapped_column(String(8))
    logradouro: Mapped[str] = mapped_column(String(200))
    numero: Mapped[str] = mapped_column(String(20))
    complemento: Mapped[str | None] = mapped_column(String(100))
    bairro: Mapped[str] = mapped_column(String(100))
    cidade: Mapped[str] = mapped_column(String(100))
    uf: Mapped[str] = mapped_column(String(2))
    codigo_ibge: Mapped[str | None] = mapped_column(String(7))
    eh_principal: Mapped[bool] = mapped_column(default=False)

    usuario: Mapped[Usuario] = relationship(back_populates="enderecos", lazy="raise")


class Consentimento(Base):
    """Registro de aceite de documentos legais — prova do consentimento (LGPD art. 8º)."""

    __tablename__ = "consentimentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    documento: Mapped[str] = mapped_column(String(20))
    versao: Mapped[str] = mapped_column(String(10))
    aceito_em: Mapped[datetime] = mapped_column(DataHoraUTC)
    ip: Mapped[str | None] = mapped_column(String(45))
