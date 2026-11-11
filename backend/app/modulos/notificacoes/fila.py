"""Fila de e-mails: enfileirar (na transação do negócio) e despachar (com novas tentativas).

Despacho:
- logo após cada requisição que enfileirou algo (middleware `DespacharEmails`), e
- pela tarefa automática, que reenvia os que falharam (1 min, 5 min, 30 min, 2 h, 6 h).
Cada e-mail é "reivindicado" com UPDATE condicional: dois processos nunca enviam o mesmo.
"""

import contextvars
from datetime import timedelta

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.esquemas import ParametrosPaginacao
from app.compartilhado.mascaramento import mascarar_email
from app.integracoes.email import MensagemEmail, obter_enviador_email
from app.modulos.notificacoes.modelos import EmailSaida, StatusEmail
from app.nucleo.banco import agora_utc, obter_fabrica_sessoes
from app.nucleo.erros import NaoEncontradoErro
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)

ESPERAS = (
    timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=30),
    timedelta(hours=2), timedelta(hours=6),
)  # fmt: skip
MAXIMO_TENTATIVAS = len(ESPERAS) + 1
TEMPO_MAXIMO_ENVIANDO = timedelta(minutes=10)  # processo que caiu no meio do envio

# Marcador por requisição: o middleware só despacha se algo foi enfileirado.
_enfileirou: contextvars.ContextVar[list[bool] | None] = contextvars.ContextVar(
    "emails_enfileirados", default=None
)


def iniciar_marcador() -> list[bool]:
    marcador: list[bool] = []
    _enfileirou.set(marcador)
    return marcador


def enfileirar(
    db: AsyncSession, evento: str, mensagem: MensagemEmail, pedido_id: int | None = None
) -> None:
    """Grava o e-mail na transação atual (não faz commit)."""
    db.add(
        EmailSaida(
            evento=evento, destinatario=mensagem.destinatario, assunto=mensagem.assunto[:200],
            texto=mensagem.texto, html=mensagem.html, pedido_id=pedido_id,
            status=StatusEmail.PENDENTE, tentativas=0, proxima_tentativa_em=agora_utc(),
        )
    )  # fmt: skip
    if (marcador := _enfileirou.get()) is not None:
        marcador.append(True)


async def _reivindicar(db: AsyncSession, limite: int) -> list[int]:
    agora = agora_utc()
    # Devidos: pendentes no horário, ou "enviando" há tempo demais (processo que caiu).
    # A MESMA condição vale no UPDATE: um e-mail que outro processo acabou de reivindicar
    # (ENVIANDO recente) nunca é pego de novo — sem envio duplicado.
    devido = or_(
        (EmailSaida.status == StatusEmail.PENDENTE) & (EmailSaida.proxima_tentativa_em <= agora),
        (EmailSaida.status == StatusEmail.ENVIANDO)
        & (EmailSaida.atualizado_em < agora - TEMPO_MAXIMO_ENVIANDO),
    )
    candidatos = list(
        await db.scalars(select(EmailSaida.id).where(devido).order_by(EmailSaida.id).limit(limite))
    )
    meus = []
    for email_id in candidatos:
        resultado = await db.execute(
            update(EmailSaida)
            .where(EmailSaida.id == email_id, devido)
            .values(status=StatusEmail.ENVIANDO, atualizado_em=agora)
            .returning(EmailSaida.id)
        )
        if resultado.first() is not None:
            meus.append(email_id)
    await db.commit()
    return meus


async def processar_fila(limite: int = 50) -> int:
    """Envia os e-mails devidos. Retorna quantos foram enviados com sucesso."""
    enviados = 0
    async with obter_fabrica_sessoes()() as db:
        ids = await _reivindicar(db, limite)
        enviador = obter_enviador_email()
        for email_id in ids:
            email = await db.get(EmailSaida, email_id)
            if email is None:  # pragma: no cover — removido no meio do caminho
                continue
            email.tentativas += 1
            try:
                await enviador.enviar(
                    MensagemEmail(email.destinatario, email.assunto, email.texto, email.html)
                )
            except Exception as erro:  # qualquer falha vira nova tentativa, nunca erro 500
                email.ultimo_erro = type(erro).__name__[:200]
                if email.tentativas >= MAXIMO_TENTATIVAS:
                    email.status = StatusEmail.FALHOU
                    email.proxima_tentativa_em = None
                else:
                    email.status = StatusEmail.PENDENTE
                    email.proxima_tentativa_em = agora_utc() + ESPERAS[email.tentativas - 1]
                logger.warning(
                    "email_falhou", evento=email.evento, tentativa=email.tentativas,
                    destinatario=mascarar_email(email.destinatario), erro=email.ultimo_erro,
                )  # fmt: skip
            else:
                email.status = StatusEmail.ENVIADO
                email.enviado_em = agora_utc()
                email.proxima_tentativa_em = None
                email.ultimo_erro = None
                enviados += 1
            await db.commit()
    return enviados


async def reenviar(db: AsyncSession, email_id: int) -> EmailSaida:
    """Admin: coloca de volta na fila um e-mail que falhou (ou reenvia um já enviado)."""
    email = await db.get(EmailSaida, email_id)
    if email is None:
        raise NaoEncontradoErro("E-mail não encontrado.")
    email.status = StatusEmail.PENDENTE
    email.tentativas = 0
    email.proxima_tentativa_em = agora_utc()
    email.ultimo_erro = None
    await db.commit()
    marcador = _enfileirou.get()
    if marcador is not None:
        marcador.append(True)
    return email


async def listar(
    db: AsyncSession, paginacao: ParametrosPaginacao, status: str | None
) -> tuple[list[EmailSaida], int]:
    filtros = [EmailSaida.status == status] if status else []
    total = await db.scalar(select(func.count(EmailSaida.id)).where(*filtros)) or 0
    emails = await db.scalars(
        select(EmailSaida)
        .where(*filtros)
        .order_by(EmailSaida.id.desc())
        .offset(paginacao.deslocamento)
        .limit(paginacao.tamanho)
    )
    return list(emails), total


async def contar_falhas(db: AsyncSession) -> int:
    return (
        await db.scalar(
            select(func.count(EmailSaida.id)).where(EmailSaida.status == StatusEmail.FALHOU)
        )
        or 0
    )
