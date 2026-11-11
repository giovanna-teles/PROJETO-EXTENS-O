"""Envio de e-mails (ADR-06): arquivo local em desenvolvimento ou SMTP real."""

from app.integracoes.email.base import EnviadorEmail, MensagemEmail
from app.integracoes.email.console import EnviadorConsole
from app.integracoes.email.smtp import EnviadorSmtp
from app.nucleo.config import obter_configuracoes
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)


def obter_enviador_email() -> EnviadorEmail:
    config = obter_configuracoes()
    if config.provedor_email == "smtp":
        if not config.smtp_host:
            logger.warning("smtp_sem_host_usando_arquivo")
            return EnviadorConsole(config.pasta_emails)
        return EnviadorSmtp(
            host=config.smtp_host,
            porta=config.smtp_porta,
            usuario=config.smtp_usuario,
            senha=config.smtp_senha,
            seguranca=config.smtp_seguranca,
            remetente=config.email_remetente,
            responder_para=config.email_responder_para,
            tempo_limite=config.smtp_tempo_limite_segundos,
        )
    return EnviadorConsole(config.pasta_emails)


def descricao_provedor() -> str:
    """Para a tela do admin — nunca expõe usuário nem senha."""
    config = obter_configuracoes()
    if config.provedor_email == "smtp" and config.smtp_host:
        return f"SMTP ({config.smtp_host}:{config.smtp_porta})"
    return "Arquivo local (dados/emails) — nenhum e-mail sai do computador"


__all__ = ["EnviadorEmail", "MensagemEmail", "descricao_provedor", "obter_enviador_email"]
