"""Provedor de e-mail de DESENVOLVIMENTO: não envia nada; grava cada mensagem em arquivo.

Os arquivos ficam em `dados/emails/` (fora do Git) — abra o .html no navegador para
clicar nos links (ex.: confirmação de cadastro). Os testes E2E leem o .json.
"""

import json
import secrets
from pathlib import Path

import anyio

from app.compartilhado.mascaramento import mascarar_email
from app.integracoes.email.base import MensagemEmail
from app.nucleo.banco import agora_utc
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)


class EnviadorConsole:
    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta

    async def enviar(self, mensagem: MensagemEmail) -> None:
        pasta = anyio.Path(self.pasta)
        await pasta.mkdir(parents=True, exist_ok=True)
        base = f"{agora_utc():%Y%m%d%H%M%S%f}_{secrets.token_hex(3)}"
        dados = {
            "destinatario": mensagem.destinatario,
            "assunto": mensagem.assunto,
            "texto": mensagem.texto,
        }
        await (pasta / f"{base}.json").write_text(
            json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        await (pasta / f"{base}.html").write_text(mensagem.html, encoding="utf-8")
        logger.info(
            "email_gravado_em_arquivo",
            destinatario=mascarar_email(mensagem.destinatario),
            assunto=mensagem.assunto,
            arquivo=f"{base}.html",
        )
