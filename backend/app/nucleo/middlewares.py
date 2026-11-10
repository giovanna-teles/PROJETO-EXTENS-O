"""Middlewares ASGI puros (mais leves que BaseHTTPMiddleware — importante para RNF-01).

- CorrelacaoMiddleware: atribui um ID único a cada requisição (cabeçalho X-Request-ID),
  disponível em todos os logs e devolvido nas respostas de erro.
- CabecalhosSegurancaMiddleware: cabeçalhos de segurança do doc 05 §3.
"""

import re
import time
import uuid

import structlog
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.nucleo.logs import obter_logger

logger = obter_logger("http")

# Aceita apenas IDs simples vindos do cliente, para evitar injeção em logs.
_FORMATO_ID_VALIDO = re.compile(r"^[A-Za-z0-9\-]{8,64}$")

CSP_PADRAO = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data: blob:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)

# A documentação interativa (/api/docs) usa scripts do CDN do Swagger — só existe fora da produção.
CSP_DOCUMENTACAO = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://fastapi.tiangolo.com; "
    "frame-ancestors 'none'"
)


class CorrelacaoMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        recebido = dict(scope["headers"]).get(b"x-request-id", b"").decode("latin-1")
        id_correlacao = recebido if _FORMATO_ID_VALIDO.match(recebido) else uuid.uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(id_correlacao=id_correlacao)

        inicio = time.perf_counter()
        status = 500

        async def enviar(mensagem: Message) -> None:
            nonlocal status
            if mensagem["type"] == "http.response.start":
                status = mensagem["status"]
                MutableHeaders(scope=mensagem)["X-Request-ID"] = id_correlacao
            await send(mensagem)

        try:
            await self.app(scope, receive, enviar)
        finally:
            logger.info(
                "requisicao",
                metodo=scope["method"],
                caminho=scope["path"],  # sem query string: pode conter dados pessoais
                status=status,
                duracao_ms=round((time.perf_counter() - inicio) * 1000, 2),
            )


class CabecalhosSegurancaMiddleware:
    def __init__(self, app: ASGIApp, *, hsts: bool) -> None:
        self.app = app
        self.hsts = hsts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        eh_documentacao = scope["path"].startswith(("/api/docs", "/api/redoc"))

        async def enviar(mensagem: Message) -> None:
            if mensagem["type"] == "http.response.start":
                cabecalhos = MutableHeaders(scope=mensagem)
                cabecalhos["Content-Security-Policy"] = (
                    CSP_DOCUMENTACAO if eh_documentacao else CSP_PADRAO
                )
                cabecalhos["X-Content-Type-Options"] = "nosniff"
                cabecalhos["X-Frame-Options"] = "DENY"
                cabecalhos["Referrer-Policy"] = "strict-origin-when-cross-origin"
                cabecalhos["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
                cabecalhos["Cross-Origin-Opener-Policy"] = "same-origin"
                if self.hsts:
                    cabecalhos["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            await send(mensagem)

        await self.app(scope, receive, enviar)
