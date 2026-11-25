"""Esquemas de entrada/saída da autenticação."""

from typing import Annotated, Literal

from pydantic import EmailStr, Field, field_validator
from pydantic_core import PydanticCustomError

from app.compartilhado.esquemas import EsquemaEntrada, EsquemaSaida
from app.compartilhado.validadores import (
    Cnpj,
    Cpf,
    DataNascimento,
    InscricaoEstadual,
    NomeCompleto,
    Telefone,
)
from app.modulos.autenticacao.senhas import TAMANHO_MAXIMO
from app.modulos.usuarios.modelos import Usuario

Senha = Annotated[str, Field(min_length=1, max_length=TAMANHO_MAXIMO)]


class _CadastroBase(EsquemaEntrada):
    nome: NomeCompleto
    email: EmailStr
    senha: Senha
    telefone: Telefone
    aceite_termos: bool

    @field_validator("aceite_termos")
    @classmethod
    def _exigir_aceite(cls, valor: bool) -> bool:
        # RF-CLI-02 / LGPD: aceite obrigatório dos Termos de Uso e da Política de Privacidade.
        if not valor:
            raise PydanticCustomError(
                "aceite_obrigatorio",
                "É necessário aceitar os Termos de Uso e a Política de Privacidade.",
            )
        return valor


class CadastroPF(_CadastroBase):
    tipo_pessoa: Literal["PF"]
    cpf: Cpf
    data_nascimento: DataNascimento


class CadastroPJ(_CadastroBase):
    tipo_pessoa: Literal["PJ"]
    cnpj: Cnpj
    razao_social: NomeCompleto
    nome_fantasia: Annotated[str, Field(max_length=150)] | None = None
    inscricao_estadual: InscricaoEstadual


Cadastro = Annotated[CadastroPF | CadastroPJ, Field(discriminator="tipo_pessoa")]


class Login(EsquemaEntrada):
    email: EmailStr
    senha: Senha
    codigo_2fa: Annotated[str, Field(max_length=20)] | None = None


class PedidoCodigoTeste(EsquemaEntrada):
    email: EmailStr
    senha: Senha


class CodigoTeste(EsquemaSaida):
    codigo: str
    valido_por_segundos: int


class GeradorTesteDisponivel(EsquemaSaida):
    disponivel: bool


class SolicitarRedefinicao(EsquemaEntrada):
    email: EmailStr


class RedefinirSenha(EsquemaEntrada):
    token: Annotated[str, Field(min_length=10, max_length=200)]
    nova_senha: Senha


class TrocarSenha(EsquemaEntrada):
    senha_atual: Senha
    nova_senha: Senha


class ConfirmarEmail(EsquemaEntrada):
    token: Annotated[str, Field(min_length=10, max_length=200)]


class UsuarioSessao(EsquemaSaida):
    id: int
    nome: str
    email: str
    perfil: str
    tipo_pessoa: str | None
    email_confirmado: bool

    @classmethod
    def de_usuario(cls, usuario: Usuario) -> "UsuarioSessao":
        return cls(
            id=usuario.id,
            nome=usuario.nome,
            email=usuario.email,
            perfil=usuario.perfil,
            tipo_pessoa=usuario.tipo_pessoa,
            email_confirmado=usuario.email_confirmado_em is not None,
        )


class RespostaSessao(EsquemaSaida):
    usuario: UsuarioSessao | None


class RespostaLogin(EsquemaSaida):
    requer_2fa: bool = False
    usuario: UsuarioSessao | None = None


class Mensagem(EsquemaSaida):
    mensagem: str
