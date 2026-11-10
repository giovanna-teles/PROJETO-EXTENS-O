"""Montagem e envio dos e-mails transacionais.

Falha no envio NUNCA desfaz a operação de negócio (ex.: o cadastro continua válido);
o erro é registrado em log e o usuário pode pedir o reenvio.
"""

from html import escape

from app.integracoes.email import MensagemEmail, obter_enviador_email
from app.nucleo.config import obter_configuracoes
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)


def _html(titulo: str, paragrafos: list[str], botao_texto: str, botao_link: str) -> str:
    """Layout simples, legível em leitores de tela e clientes de e-mail."""
    corpo = "".join(
        f'<p style="margin:0 0 16px;line-height:1.5">{escape(p)}</p>' for p in paragrafos
    )
    link = escape(botao_link, quote=True)
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>{escape(titulo)}</title></head>
<body style="margin:0;background:#f8fafc;font-family:Arial,Helvetica,sans-serif;color:#0f172a">
<div style="max-width:560px;margin:0 auto;padding:24px">
<div style="background:#1e4fd8;color:#ffffff;padding:16px 24px;border-radius:12px 12px 0 0;
font-size:22px;font-weight:bold">Elici<span style="color:#f5b700">belts</span></div>
<div style="background:#ffffff;padding:24px;border-radius:0 0 12px 12px">
<h1 style="font-size:20px;margin:0 0 16px">{escape(titulo)}</h1>
{corpo}
<p style="margin:24px 0"><a href="{link}" style="background:#f5b700;color:#0f172a;
padding:12px 20px;border-radius:8px;text-decoration:none;font-weight:bold">
{escape(botao_texto)}</a></p>
<p style="font-size:13px;color:#475569">Se o botão não funcionar, copie e cole no navegador:<br>
{escape(botao_link)}</p>
</div></div></body></html>"""


async def _enviar(mensagem: MensagemEmail) -> None:
    try:
        await obter_enviador_email().enviar(mensagem)
    except Exception:
        logger.exception("falha_envio_email", assunto=mensagem.assunto)


async def enviar_confirmacao_email(nome: str, email: str, token: str) -> None:
    """EM-01: confirmação de cadastro."""
    link = f"{obter_configuracoes().url_publica}/confirmar-email?token={token}"
    primeiro_nome = nome.split(maxsplit=1)[0]
    paragrafos = [
        f"Olá, {primeiro_nome}! Seu cadastro na Elicibelts foi realizado.",
        "Para ativar sua conta e poder comprar, confirme seu e-mail. O link vale por 24 horas.",
        "Se você não fez este cadastro, ignore esta mensagem.",
    ]
    await _enviar(
        MensagemEmail(
            destinatario=email,
            assunto="Confirme seu e-mail — Elicibelts",
            texto="\n\n".join([*paragrafos, f"Confirmar e-mail: {link}"]),
            html=_html("Confirme seu e-mail", paragrafos, "Confirmar e-mail", link),
        )
    )


async def enviar_redefinicao_senha(nome: str, email: str, token: str) -> None:
    """EM-02: recuperação de senha."""
    link = f"{obter_configuracoes().url_publica}/redefinir-senha?token={token}"
    primeiro_nome = nome.split(maxsplit=1)[0]
    paragrafos = [
        f"Olá, {primeiro_nome}! Recebemos um pedido para redefinir sua senha.",
        "O link abaixo vale por 1 hora e só pode ser usado uma vez.",
        "Se não foi você, ignore este e-mail: sua senha continua a mesma.",
    ]
    await _enviar(
        MensagemEmail(
            destinatario=email,
            assunto="Redefinição de senha — Elicibelts",
            texto="\n\n".join([*paragrafos, f"Redefinir senha: {link}"]),
            html=_html("Redefinição de senha", paragrafos, "Criar nova senha", link),
        )
    )
