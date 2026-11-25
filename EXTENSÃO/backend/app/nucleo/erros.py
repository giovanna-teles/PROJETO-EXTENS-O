"""Exceções da aplicação e tradução padronizada para respostas HTTP.

Formato único de erro (doc 06 §2):
    {"erro": {"codigo": "...", "mensagem": "...", "id_correlacao": "...", "detalhes": [...]}}

O usuário nunca recebe stack trace (doc 05 §3); o detalhe técnico vai apenas para o log.
As mensagens de validação são traduzidas para português.
"""

from collections.abc import Callable
from http import HTTPStatus
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)

Detalhes = list[dict[str, str]]


class ErroAplicacao(Exception):
    """Base das exceções conhecidas do sistema."""

    status_http: int = HTTPStatus.BAD_REQUEST
    codigo: str = "ERRO_APLICACAO"

    def __init__(
        self,
        mensagem: str,
        *,
        codigo: str | None = None,
        detalhes: Detalhes | None = None,
        cabecalhos: dict[str, str] | None = None,
    ) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem
        if codigo:
            self.codigo = codigo
        self.detalhes = detalhes
        self.cabecalhos = cabecalhos


class RegraNegocioErro(ErroAplicacao):
    """Violação de regra de negócio (ex.: estoque insuficiente)."""

    status_http = HTTPStatus.UNPROCESSABLE_ENTITY
    codigo = "REGRA_NEGOCIO"


class DadosInvalidosErro(ErroAplicacao):
    """Dados que passaram no formato, mas violam uma regra (ex.: política de senha)."""

    status_http = HTTPStatus.UNPROCESSABLE_ENTITY
    codigo = "DADOS_INVALIDOS"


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


class MuitasRequisicoesErro(ErroAplicacao):
    status_http = HTTPStatus.TOO_MANY_REQUESTS
    codigo = "MUITAS_TENTATIVAS"


class ServicoIndisponivelErro(ErroAplicacao):
    """Falha em serviço externo (CEP, frete, pagamento...)."""

    status_http = HTTPStatus.SERVICE_UNAVAILABLE
    codigo = "SERVICO_INDISPONIVEL"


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
        status_code=exc.status_http,
        content=montar_corpo_erro(exc.codigo, exc.mensagem, exc.detalhes),
        headers=exc.cabecalhos,
    )


_TRADUCOES = {
    "missing": "Campo obrigatório.",
    "extra_forbidden": "Campo não permitido.",
    "string_type": "Deve ser um texto.",
    "int_parsing": "Deve ser um número inteiro.",
    "int_type": "Deve ser um número inteiro.",
    "bool_parsing": "Deve ser verdadeiro ou falso.",
    "bool_type": "Deve ser verdadeiro ou falso.",
    "date_parsing": "Data inválida.",
    "date_from_datetime_parsing": "Data inválida.",
    "date_type": "Data inválida.",
    "literal_error": "Valor não permitido.",
    "enum": "Valor não permitido.",
    "union_tag_invalid": "Tipo não permitido.",
    "union_tag_not_found": "Campo obrigatório.",
    "string_pattern_mismatch": "Formato inválido.",
}
_TRADUCOES_COM_CONTEXTO: dict[str, Callable[[dict[str, Any]], str]] = {
    "string_too_short": lambda c: f"Deve ter pelo menos {c.get('min_length')} caractere(s).",
    "string_too_long": lambda c: f"Deve ter no máximo {c.get('max_length')} caracteres.",
    "greater_than": lambda c: f"Deve ser maior que {c.get('gt')}.",
    "greater_than_equal": lambda c: f"Deve ser no mínimo {c.get('ge')}.",
    "less_than": lambda c: f"Deve ser menor que {c.get('lt')}.",
    "less_than_equal": lambda c: f"Deve ser no máximo {c.get('le')}.",
}


def traduzir_erro_validacao(erro: dict[str, Any]) -> str:
    """Converte uma mensagem de validação do Pydantic para português."""
    tipo = erro.get("type", "")
    mensagem = str(erro.get("msg", "Valor inválido."))
    if tipo in _TRADUCOES_COM_CONTEXTO:
        return _TRADUCOES_COM_CONTEXTO[tipo](erro.get("ctx") or {})
    if tipo == "value_error":
        if "email" in mensagem.lower():
            return "E-mail inválido."
        return mensagem.removeprefix("Value error, ")
    return _TRADUCOES.get(tipo, mensagem)


async def _tratar_validacao(_req: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    detalhes = [
        {
            "campo": ".".join(
                str(parte) for parte in erro.get("loc", ()) if parte not in ("body", "query")
            ),
            "mensagem": traduzir_erro_validacao(erro),
        }
        for erro in exc.errors()
    ]
    return JSONResponse(
        status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
        content=montar_corpo_erro("DADOS_INVALIDOS", "Verifique os campos informados.", detalhes),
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
