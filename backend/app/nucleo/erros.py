"""Exceções da aplicação e tradução padronizada para respostas HTTP.

Formato único de erro (doc 06 §2):
    {"erro": {"codigo": "...", "mensagem": "...", "id_correlacao": "...", "detalhes": [...]}}

O usuário nunca recebe stack trace (doc 05 §3); o detalhe técnico vai apenas para o log.
"""

from http import HTTPStatus
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)


class ErroAplicacao(Exception):
    """Base das exceções conhecidas do sistema."""

    status_http: int = HTTPStatus.BAD_REQUEST
    codigo: str = "ERRO_APLICACAO"

    def __init__(self, mensagem: str, *, codigo: str | None = None) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem
        if codigo:
            self.codigo = codigo


class RegraNegocioErro(ErroAplicacao):
    """Violação de regra de negócio (ex.: estoque insuficiente)."""

    status_http = HTTPStatus.UNPROCESSABLE_ENTITY
    codigo = "REGRA_NEGOCIO"


class NaoEncontradoErro(ErroAplicacao):
    status_http = HTTPStatus.NOT_FOUND
    codigo = "NAO_ENCONTRADO"


class NaoAutenticadoErro(ErroAplicacao):
    status_http = HTTPStatus.UNAUTHORIZED
    codigo = "NAO_AUTENTICADO"


class PermissaoNegadaErro(ErroAplicacao):
    status_http = HTTPStatus.FORBIDDEN
    codigo = "PERMISSAO_NEGADA"


class ConflitoErro(ErroAplicacao):
    status_http = HTTPStatus.CONFLICT
    codigo = "CONFLITO"


def _id_correlacao() -> str | None:
    valor = structlog.contextvars.get_contextvars().get("id_correlacao")
    return str(valor) if valor else None


def montar_corpo_erro(
    codigo: str, mensagem: str, detalhes: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Monta o corpo JSON padronizado de erro."""
    corpo: dict[str, Any] = {
        "codigo": codigo,
        "mensagem": mensagem,
        "id_correlacao": _id_correlacao(),
    }
    if detalhes:
        corpo["detalhes"] = detalhes
    return {"erro": corpo}


async def _tratar_erro_aplicacao(_req: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ErroAplicacao)  # noqa: S101 — garantido pelo registro do handler
    logger.info("erro_aplicacao", codigo=exc.codigo, status=int(exc.status_http))
    return JSONResponse(
        status_code=exc.status_http, content=montar_corpo_erro(exc.codigo, exc.mensagem)
    )


async def _tratar_validacao(_req: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    detalhes = [
        {
            "campo": ".".join(str(parte) for parte in erro.get("loc", ()) if parte != "body"),
            "mensagem": erro.get("msg", "valor inválido"),
        }
        for erro in exc.errors()
    ]
    return JSONResponse(
        status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
        content=montar_corpo_erro("DADOS_INVALIDOS", "Dados inválidos.", detalhes),
    )


_MENSAGENS_HTTP = {
    HTTPStatus.NOT_FOUND: ("NAO_ENCONTRADO", "Recurso não encontrado."),
    HTTPStatus.METHOD_NOT_ALLOWED: ("METODO_NAO_PERMITIDO", "Método não permitido."),
}


async def _tratar_http(_req: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    codigo, mensagem = _MENSAGENS_HTTP.get(
        HTTPStatus(exc.status_code), ("ERRO_HTTP", str(exc.detail))
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=montar_corpo_erro(codigo, mensagem),
        headers=getattr(exc, "headers", None),
    )


async def _tratar_inesperado(_req: Request, exc: Exception) -> JSONResponse:
    # Detalhe completo só no log; o usuário recebe mensagem genérica + id para suporte.
    logger.exception("erro_inesperado", tipo=type(exc).__name__)
    return JSONResponse(
        status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
        content=montar_corpo_erro(
            "ERRO_INTERNO",
            "Ocorreu um erro inesperado. Tente novamente ou contate o suporte informando o código.",
        ),
    )


def registrar_tratadores_erro(app: FastAPI) -> None:
    """Registra os tratadores de exceção na aplicação."""
    app.add_exception_handler(ErroAplicacao, _tratar_erro_aplicacao)
    app.add_exception_handler(RequestValidationError, _tratar_validacao)
    app.add_exception_handler(StarletteHTTPException, _tratar_http)
    app.add_exception_handler(Exception, _tratar_inesperado)
