"""E-mails: layout acessível, proteção contra injeção de HTML e envio SMTP (sem rede)."""

import smtplib
from email.message import EmailMessage
from typing import Any, ClassVar

import pytest

from app.integracoes.email.base import MensagemEmail
from app.integracoes.email.smtp import EnviadorSmtp
from app.modulos.notificacoes.layout import ConteudoEmail, montar_html, montar_texto, reais
from app.nucleo.erros import ServicoIndisponivelErro


def test_reais_no_formato_brasileiro() -> None:
    assert reais(123456) == "R$ 1.234,56"
    assert reais(5) == "R$ 0,05"


def test_html_acessivel_e_texto_equivalente() -> None:
    conteudo = ConteudoEmail(
        titulo="Pedido enviado",
        preheader="Rastreio AB1BR",
        paragrafos=["Olá, Maria!"],
        destaque="Código de rastreio: AB1BR",
        linhas_tabela=[("2 × Correia A32", "R$ 60,00")],
        botao_texto="Ver pedido",
        botao_link="http://loja.teste/minha-conta/pedidos/ELC-1",
        rodape=["Elicibelts Ltda", "CNPJ 11222333000181"],
    )
    html = montar_html(conteudo)
    assert '<html lang="pt-BR">' in html
    assert "<title>Pedido enviado</title>" in html
    assert 'name="viewport"' in html  # responsivo
    assert 'role="presentation"' in html  # tabela só de layout
    texto = montar_texto(conteudo)
    for trecho in ("Olá, Maria!", "Código de rastreio: AB1BR", "2 × Correia A32: R$ 60,00",
                   "Ver pedido: http://loja.teste/minha-conta/pedidos/ELC-1", "CNPJ"):  # fmt: skip
        assert trecho in texto


def test_conteudo_do_usuario_nao_injeta_html() -> None:
    malicioso = '<script>alert(1)</script><a href="x">'
    html = montar_html(
        ConteudoEmail(
            titulo=malicioso, paragrafos=[malicioso], destaque=malicioso,
            linhas_tabela=[(malicioso, "1")], botao_texto="ok",
            botao_link='http://x/"><script>',
        )
    )  # fmt: skip
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


class SmtpFalso:
    instancias: ClassVar[list["SmtpFalso"]] = []

    def __init__(self, host: str, porta: int, **kwargs: Any) -> None:
        self.host, self.porta, self.kwargs = host, porta, kwargs
        self.tls = False
        self.login_feito: tuple[str, str] | None = None
        self.enviadas: list[EmailMessage] = []
        SmtpFalso.instancias.append(self)

    def __enter__(self) -> "SmtpFalso":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def starttls(self, **kwargs: Any) -> None:
        self.tls = True

    def login(self, usuario: str, senha: str) -> None:
        self.login_feito = (usuario, senha)

    def send_message(self, mensagem: EmailMessage) -> None:
        self.enviadas.append(mensagem)


def _enviador(seguranca: str = "starttls") -> EnviadorSmtp:
    return EnviadorSmtp(
        host="smtp.exemplo.com", porta=587, usuario="loja", senha="segredo-teste",
        seguranca=seguranca, remetente="Elicibelts <loja@exemplo.com>",
        responder_para="sac@exemplo.com", tempo_limite=5,
    )  # fmt: skip


MENSAGEM = MensagemEmail("cliente@exemplo.com.br", "Assunto ç", "texto puro", "<p>html</p>")


async def test_smtp_starttls_login_e_mensagem_multipart(monkeypatch: pytest.MonkeyPatch) -> None:
    SmtpFalso.instancias.clear()
    monkeypatch.setattr(smtplib, "SMTP", SmtpFalso)
    await _enviador().enviar(MENSAGEM)
    servidor = SmtpFalso.instancias[0]
    assert (servidor.host, servidor.porta, servidor.tls) == ("smtp.exemplo.com", 587, True)
    assert servidor.login_feito == ("loja", "segredo-teste")
    email = servidor.enviadas[0]
    assert email["To"] == "cliente@exemplo.com.br"
    assert email["Reply-To"] == "sac@exemplo.com"
    assert email.get_content_type() == "multipart/alternative"
    tipos = [parte.get_content_type() for parte in email.iter_parts()]
    assert tipos == ["text/plain", "text/html"]


async def test_smtp_ssl_e_falha_vira_servico_indisponivel(monkeypatch: pytest.MonkeyPatch) -> None:
    SmtpFalso.instancias.clear()
    monkeypatch.setattr(smtplib, "SMTP_SSL", SmtpFalso)
    await _enviador("ssl").enviar(MENSAGEM)
    assert SmtpFalso.instancias[0].tls is False  # SSL direto, sem STARTTLS

    class SmtpQuebrado(SmtpFalso):
        def send_message(self, mensagem: EmailMessage) -> None:
            raise smtplib.SMTPRecipientsRefused({})

    monkeypatch.setattr(smtplib, "SMTP", SmtpQuebrado)
    with pytest.raises(ServicoIndisponivelErro) as erro:
        await _enviador().enviar(MENSAGEM)
    assert "cliente@" not in erro.value.mensagem  # sem dado pessoal na mensagem
