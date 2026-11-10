"""Endpoint de saúde: confirma que a API está no ar e que o banco responde."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.nucleo.banco import obter_sessao
from app.nucleo.logs import obter_logger

roteador = APIRouter(prefix="/saude", tags=["Saúde"])
logger = obter_logger(__name__)


class RespostaSaude(BaseModel):
    status: Literal["ok", "degradado"]
    versao: str
    banco: Literal["ok", "indisponivel"]


@roteador.get("", summary="Verifica se a API e o banco de dados estão funcionando")
async def verificar_saude(
    sessao: Annotated[AsyncSession, Depends(obter_sessao)],
) -> RespostaSaude:
    try:
        await sessao.execute(text("SELECT 1"))
        banco: Literal["ok", "indisponivel"] = "ok"
    except SQLAlchemyError:
        logger.exception("banco_indisponivel")
        banco = "indisponivel"
    return RespostaSaude(
        status="ok" if banco == "ok" else "degradado", versao=__version__, banco=banco
    )
