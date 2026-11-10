"""Dados da requisição usados em auditoria e sessões (IP e navegador)."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

TAMANHO_MAXIMO_USER_AGENT = 255


@dataclass(frozen=True)
class ContextoRequisicao:
    ip: str | None
    user_agent: str | None


def obter_contexto(request: Request) -> ContextoRequisicao:
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent", "")[:TAMANHO_MAXIMO_USER_AGENT] or None
    return ContextoRequisicao(ip=ip, user_agent=user_agent)


Contexto = Annotated[ContextoRequisicao, Depends(obter_contexto)]
