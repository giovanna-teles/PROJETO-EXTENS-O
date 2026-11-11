"""Acompanhamento dos e-mails pelo administrador (fila, falhas, reenvio e teste do SMTP)."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.compartilhado.esquemas import EsquemaSaida, Pagina, ParametrosPaginacao, obter_paginacao
from app.integracoes.email import MensagemEmail, descricao_provedor
from app.modulos.auditoria import servico as auditoria
from app.modulos.autenticacao.dependencias import AdminLogado
from app.modulos.notificacoes import fila
from app.modulos.notificacoes.layout import ConteudoEmail, montar_html, montar_texto
from app.modulos.notificacoes.modelos import StatusEmail
from app.nucleo.banco import BancoDados
from app.nucleo.config import obter_configuracoes
from app.nucleo.limitador import limitador
from app.nucleo.requisicao import Contexto

roteador = APIRouter(tags=["E-mails"])
Paginacao = Annotated[ParametrosPaginacao, Depends(obter_paginacao)]


class EmailSaidaResumo(EsquemaSaida):
    id: int
    evento: str
    destinatario: str
    assunto: str
    pedido_id: int | None
    status: str
    tentativas: int
    proxima_tentativa_em: datetime | None
    ultimo_erro: str | None
    enviado_em: datetime | None
    criado_em: datetime


class SituacaoEmails(EsquemaSaida):
    provedor: str
    envio_real: bool  # False = só grava em arquivo (nenhum e-mail sai do computador)
    remetente: str
    falhas: int


@roteador.get("/admin/emails/situacao", summary="Provedor de e-mail e falhas")
async def situacao(_admin: AdminLogado, db: BancoDados) -> SituacaoEmails:
    config = obter_configuracoes()
    return SituacaoEmails(
        provedor=descricao_provedor(),
        envio_real=config.provedor_email == "smtp" and bool(config.smtp_host),
        remetente=config.email_remetente,
        falhas=await fila.contar_falhas(db),
    )


@roteador.get("/admin/emails", summary="E-mails enviados e na fila")
async def listar(
    _admin: AdminLogado,
    db: BancoDados,
    paginacao: Paginacao,
    status: Annotated[StatusEmail | None, Query()] = None,
) -> Pagina[EmailSaidaResumo]:
    emails, total = await fila.listar(db, paginacao, status)
    return Pagina[EmailSaidaResumo].montar(
        [EmailSaidaResumo.model_validate(e) for e in emails],
        total, paginacao.pagina, paginacao.tamanho,
    )  # fmt: skip


@roteador.post("/admin/emails/{email_id}/reenviar", summary="Coloca o e-mail de volta na fila")
async def reenviar(
    email_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> EmailSaidaResumo:
    email = await fila.reenviar(db, email_id)
    await auditoria.registrar(
        db, acao="EMAIL_REENVIADO", usuario_id=admin.usuario.id, entidade="emails_saida",
        entidade_id=email_id, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return EmailSaidaResumo.model_validate(email)


@roteador.post("/admin/emails/teste", summary="Envia um e-mail de teste para o administrador")
async def enviar_teste(admin: AdminLogado, db: BancoDados) -> dict[str, str]:
    """Confere a configuração do SMTP antes de vender (vai pela fila, como os demais)."""
    limitador.registrar(f"email-teste:{admin.usuario.id}", 3)
    conteudo = ConteudoEmail(
        titulo="E-mail de teste",
        paragrafos=["Se você recebeu esta mensagem, o envio de e-mails da loja está funcionando."],
    )
    fila.enfileirar(
        db, "TESTE",
        MensagemEmail(
            admin.usuario.email, "Teste de envio — Elicibelts", montar_texto(conteudo),
            montar_html(conteudo),
        ),
    )  # fmt: skip
    await db.commit()
    return {"mensagem": f"E-mail de teste colocado na fila para {admin.usuario.email}."}
