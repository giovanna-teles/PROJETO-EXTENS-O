"""Dependências FastAPI de autenticação e autorização (ADR-05, doc 05).

- Sessão em cookie `HttpOnly` (o JavaScript não consegue ler → protege contra XSS).
- CSRF por "double submit": requisições que alteram dados precisam enviar no cabeçalho
  `X-CSRF-Token` o mesmo valor do cookie `elicibelts_csrf` (um site externo não consegue ler
  esse cookie). Somado ao `SameSite=Strict`, bloqueia ataques CSRF.
"""

import secrets
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request, Response

from app.modulos.autenticacao import servico
from app.modulos.autenticacao.modelos import Sessao
from app.modulos.autenticacao.servico import SessaoCriada
from app.modulos.usuarios.modelos import Usuario
from app.nucleo.banco import BancoDados
from app.nucleo.config import obter_configuracoes
from app.nucleo.erros import NaoAutenticadoErro, PermissaoNegadaErro

COOKIE_SESSAO = "elicibelts_sessao"
COOKIE_CSRF = "elicibelts_csrf"
CABECALHO_CSRF = "X-CSRF-Token"
METODOS_SEGUROS = frozenset({"GET", "HEAD", "OPTIONS"})


@dataclass
class Autenticado:
    usuario: Usuario
    sessao: Sessao


def definir_cookies(resposta: Response, criada: SessaoCriada) -> None:
    """Cookies de sessão (sem data de expiração: somem ao fechar o navegador)."""
    seguro = obter_configuracoes().usar_cookie_seguro
    resposta.set_cookie(
        COOKIE_SESSAO, criada.token, httponly=True, secure=seguro, samesite="strict", path="/"
    )
    resposta.set_cookie(
        COOKIE_CSRF, criada.csrf, httponly=False, secure=seguro, samesite="strict", path="/"
    )


def limpar_cookies(resposta: Response) -> None:
    resposta.delete_cookie(COOKIE_SESSAO, path="/")
    resposta.delete_cookie(COOKIE_CSRF, path="/")


async def obter_autenticacao_opcional(request: Request, db: BancoDados) -> Autenticado | None:
    token = request.cookies.get(COOKIE_SESSAO)
    if not token:
        return None
    resultado = await servico.obter_sessao_ativa(db, token)
    if resultado is None:
        return None
    usuario, sessao = resultado
    return Autenticado(usuario=usuario, sessao=sessao)


def _verificar_csrf(request: Request) -> None:
    if request.method in METODOS_SEGUROS:
        return
    cookie = request.cookies.get(COOKIE_CSRF, "")
    cabecalho = request.headers.get(CABECALHO_CSRF, "")
    if not cookie or not secrets.compare_digest(cookie, cabecalho):
        raise PermissaoNegadaErro(
            "Requisição recusada por segurança. Recarregue a página e tente novamente.",
            codigo="CSRF_INVALIDO",
        )


async def exigir_autenticacao(
    request: Request,
    autenticado: Annotated[Autenticado | None, Depends(obter_autenticacao_opcional)],
) -> Autenticado:
    if autenticado is None:
        raise NaoAutenticadoErro("Faça login para continuar.", codigo="NAO_AUTENTICADO")
    _verificar_csrf(request)
    return autenticado


async def exigir_admin(
    autenticado: Annotated[Autenticado, Depends(exigir_autenticacao)],
) -> Autenticado:
    if not autenticado.usuario.eh_admin:
        raise PermissaoNegadaErro(
            "Acesso restrito ao administrador.", codigo="ACESSO_RESTRITO_ADMIN"
        )
    return autenticado


AutenticacaoOpcional = Annotated[Autenticado | None, Depends(obter_autenticacao_opcional)]
UsuarioLogado = Annotated[Autenticado, Depends(exigir_autenticacao)]
AdminLogado = Annotated[Autenticado, Depends(exigir_admin)]
