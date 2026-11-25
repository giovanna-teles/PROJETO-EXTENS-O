"""Envio real por SMTP (Gmail Workspace, Outlook/Microsoft 365, Brevo… — pendência P-08).

Usa a biblioteca padrão (smtplib) numa thread, para não travar o servidor. Conexão sempre
cifrada por padrão (STARTTLS na porta 587 ou SSL na 465) com verificação do certificado.
"""

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import make_msgid

import anyio

from app.integracoes.email.base import MensagemEmail
from app.nucleo.erros import ServicoIndisponivelErro


class EnviadorSmtp:
    def __init__(
        self, *, host: str, porta: int, usuario: str | None, senha: str | None,
        seguranca: str, remetente: str, responder_para: str | None, tempo_limite: float,
    ) -> None:  # fmt: skip
        self._host = host
        self._porta = porta
        self._usuario = usuario
        self._senha = senha
        self._seguranca = seguranca
        self._remetente = remetente
        self._responder_para = responder_para
        self._tempo_limite = tempo_limite

    def _montar(self, mensagem: MensagemEmail) -> EmailMessage:
        email = EmailMessage()
        email["From"] = self._remetente
        email["To"] = mensagem.destinatario
        email["Subject"] = mensagem.assunto
        email["Message-ID"] = make_msgid(domain="elicibelts")
        if self._responder_para:
            email["Reply-To"] = self._responder_para
        email.set_content(mensagem.texto)  # versão em texto: leitores de tela e clientes simples
        email.add_alternative(mensagem.html, subtype="html")
        return email

    def _enviar_sincrono(self, mensagem: MensagemEmail) -> None:
        contexto = ssl.create_default_context()
        email = self._montar(mensagem)
        if self._seguranca == "ssl":
            servidor: smtplib.SMTP = smtplib.SMTP_SSL(
                self._host, self._porta, timeout=self._tempo_limite, context=contexto
            )
        else:
            servidor = smtplib.SMTP(self._host, self._porta, timeout=self._tempo_limite)
        with servidor:
            if self._seguranca == "starttls":
                servidor.starttls(context=contexto)
            if self._usuario and self._senha:
                servidor.login(self._usuario, self._senha)
            servidor.send_message(email)

    async def enviar(self, mensagem: MensagemEmail) -> None:
        try:
            await anyio.to_thread.run_sync(self._enviar_sincrono, mensagem)
        except (smtplib.SMTPException, OSError) as erro:
            # A mensagem do erro pode conter o endereço: quem chama registra só o tipo.
            raise ServicoIndisponivelErro(
                f"Falha ao enviar e-mail ({type(erro).__name__})."
            ) from erro
