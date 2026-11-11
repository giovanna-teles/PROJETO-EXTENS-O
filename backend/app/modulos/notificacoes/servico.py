"""E-mails de SEGURANÇA (EM-01 confirmação de cadastro, EM-02 redefinição de senha).

Estes saem direto, SEM passar pela fila: o link contém um token de uso único e não deve
ficar gravado em claro no banco (no banco só existe o hash do token). Se o envio falhar, a
operação continua válida e o usuário pode pedir o reenvio pela tela.

Os demais e-mails (pedidos, devoluções, alertas) estão em `eventos.py` e usam a fila.
"""

from app.integracoes.email import MensagemEmail, obter_enviador_email
from app.modulos.notificacoes.layout import ConteudoEmail, montar_html, montar_texto
from app.nucleo.config import obter_configuracoes
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)


async def _enviar(destinatario: str, assunto: str, conteudo: ConteudoEmail) -> None:
    mensagem = MensagemEmail(
        destinatario=destinatario,
        assunto=assunto,
        texto=montar_texto(conteudo),
        html=montar_html(conteudo),
    )
    try:
        await obter_enviador_email().enviar(mensagem)
    except Exception:
        logger.exception("falha_envio_email", assunto=assunto)


async def enviar_confirmacao_email(nome: str, email: str, token: str) -> None:
    """EM-01: confirmação de cadastro."""
    link = f"{obter_configuracoes().url_publica}/confirmar-email?token={token}"
    primeiro_nome = nome.split(maxsplit=1)[0]
    await _enviar(
        email,
        "Confirme seu e-mail — Elicibelts",
        ConteudoEmail(
            titulo="Confirme seu e-mail",
            preheader="Falta só um passo para ativar sua conta.",
            paragrafos=[
                f"Olá, {primeiro_nome}! Seu cadastro na Elicibelts foi realizado.",
                "Para ativar sua conta e poder comprar, confirme seu e-mail. "
                "O link vale por 24 horas.",
                "Se você não fez este cadastro, ignore esta mensagem.",
            ],
            botao_texto="Confirmar e-mail",
            botao_link=link,
        ),
    )


async def enviar_redefinicao_senha(nome: str, email: str, token: str) -> None:
    """EM-02: recuperação de senha."""
    link = f"{obter_configuracoes().url_publica}/redefinir-senha?token={token}"
    primeiro_nome = nome.split(maxsplit=1)[0]
    await _enviar(
        email,
        "Redefinição de senha — Elicibelts",
        ConteudoEmail(
            titulo="Redefinição de senha",
            preheader="Use o link em até 1 hora.",
            paragrafos=[
                f"Olá, {primeiro_nome}! Recebemos um pedido para redefinir sua senha.",
                "O link abaixo vale por 1 hora e só pode ser usado uma vez.",
                "Se não foi você, ignore este e-mail: sua senha continua a mesma.",
            ],
            botao_texto="Criar nova senha",
            botao_link=link,
        ),
    )
