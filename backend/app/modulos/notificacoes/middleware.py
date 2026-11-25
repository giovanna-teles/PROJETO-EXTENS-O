"""Despacha os e-mails enfileirados pela requisição assim que ela termina.

O cliente não espera pelo SMTP: em servidor real a resposta já foi enviada quando o despacho
começa. Falhas ficam na fila para a tarefa automática tentar de novo.
"""

from starlette.types import ASGIApp, Receive, Scope, Send

from app.modulos.notificacoes.fila import iniciar_marcador, processar_fila
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)


class DespacharEmailsMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            await self.app(scope, receive, send)
            return
        marcador = iniciar_marcador()
        try:
            await self.app(scope, receive, send)
        finally:
            if marcador:
                try:
                    await processar_fila()
                except Exception:  # o envio nunca derruba a requisição
                    logger.exception("despacho_emails_falhou")
