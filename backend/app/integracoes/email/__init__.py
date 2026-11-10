"""Envio de e-mails."""

from app.integracoes.email.base import EnviadorEmail, MensagemEmail
from app.integracoes.email.console import EnviadorConsole
from app.nucleo.config import obter_configuracoes


def obter_enviador_email() -> EnviadorEmail:
    """Escolhe o provedor pela configuração. SMTP real entra na Etapa 7."""
    config = obter_configuracoes()
    return EnviadorConsole(config.pasta_emails)


__all__ = ["EnviadorEmail", "MensagemEmail", "obter_enviador_email"]
