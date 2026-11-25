"""Esquemas de perfil, endereços e gestão de clientes."""

from datetime import date, datetime
from typing import Annotated

from pydantic import Field

from app.compartilhado.esquemas import EsquemaEntrada, EsquemaSaida
from app.compartilhado.validadores import (
    Cep,
    DataNascimento,
    InscricaoEstadual,
    NomeCompleto,
    Telefone,
    TextoCurto,
    TextoMedio,
    Uf,
)


class AtualizarPerfil(EsquemaEntrada):
    """Campos editáveis. E-mail, CPF e CNPJ não podem ser alterados pelo cliente."""

    nome: NomeCompleto | None = None
    telefone: Telefone | None = None
    data_nascimento: DataNascimento | None = None  # somente PF
    razao_social: NomeCompleto | None = None  # somente PJ
    nome_fantasia: Annotated[str, Field(max_length=150)] | None = None  # somente PJ
    inscricao_estadual: InscricaoEstadual | None = None  # somente PJ


class PerfilSaida(EsquemaSaida):
    id: int
    tipo_pessoa: str | None
    nome: str
    email: str
    email_confirmado_em: datetime | None
    telefone: str
    cpf: str | None
    data_nascimento: date | None
    cnpj: str | None
    razao_social: str | None
    nome_fantasia: str | None
    inscricao_estadual: str | None
    criado_em: datetime


class EnderecoEntrada(EsquemaEntrada):
    apelido: Annotated[str, Field(max_length=40)] | None = None
    destinatario: NomeCompleto
    cep: Cep
    logradouro: TextoMedio
    numero: Annotated[str, Field(min_length=1, max_length=20)]
    complemento: Annotated[str, Field(max_length=100)] | None = None
    bairro: TextoCurto
    cidade: TextoCurto
    uf: Uf
    codigo_ibge: Annotated[str, Field(pattern=r"^\d{7}$")] | None = None


class EnderecoSaida(EsquemaSaida):
    id: int
    apelido: str | None
    destinatario: str
    cep: str
    logradouro: str
    numero: str
    complemento: str | None
    bairro: str
    cidade: str
    uf: str
    codigo_ibge: str | None
    eh_principal: bool


class ExcluirConta(EsquemaEntrada):
    senha: Annotated[str, Field(min_length=1, max_length=128)]


# ------------------------------------------------------------------------------ admin (clientes)


class ClienteResumo(EsquemaSaida):
    id: int
    tipo_pessoa: str | None
    nome: str
    razao_social: str | None
    email: str
    cpf: str | None
    cnpj: str | None
    telefone: str
    email_confirmado_em: datetime | None
    eh_bloqueado: bool
    ultimo_login_em: datetime | None
    criado_em: datetime


class ClienteDetalhe(ClienteResumo):
    data_nascimento: date | None
    nome_fantasia: str | None
    inscricao_estadual: str | None
    motivo_bloqueio: str | None
    tentativas_login_falhas: int
    bloqueado_ate: datetime | None
    enderecos: list[EnderecoSaida]


class BloquearCliente(EsquemaEntrada):
    motivo: Annotated[str, Field(min_length=5, max_length=255)]
