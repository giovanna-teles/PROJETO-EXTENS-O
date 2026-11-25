"""Modelo HTML dos e-mails — responsivo e acessível.

- Largura máxima de 560 px, que se ajusta ao celular; estilos inline (clientes de e-mail
  ignoram <style>); tabelas com role="presentation" só para o layout.
- `lang="pt-BR"`, título, texto alternativo ao lado de cada informação (nada depende só da cor)
  e contraste ≥ 4,5:1 (WCAG 2.1 AA).
- Toda mensagem tem versão em TEXTO puro com o mesmo conteúdo.
- Todo valor vindo do usuário passa por `escape` (sem injeção de HTML).
"""

from dataclasses import dataclass, field
from html import escape

AZUL = "#1e4fd8"
TEXTO = "#0f172a"
SECUNDARIO = "#475569"


def reais(centavos: int) -> str:
    return f"R$ {centavos / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@dataclass
class ConteudoEmail:
    titulo: str
    paragrafos: list[str]
    preheader: str = ""  # resumo que aparece na lista da caixa de entrada
    linhas_tabela: list[tuple[str, str]] = field(default_factory=list)  # (descrição, valor)
    destaque: str | None = None  # bloco em destaque (ex.: código de rastreio, instruções)
    botao_texto: str | None = None
    botao_link: str | None = None
    rodape: list[str] = field(default_factory=list)  # identificação da loja


def _tabela(linhas: list[tuple[str, str]]) -> str:
    corpo = "".join(
        f'<tr><td style="padding:6px 0;border-bottom:1px solid #e2e8f0">{escape(a)}</td>'
        f'<td style="padding:6px 0;border-bottom:1px solid #e2e8f0;text-align:right;'
        f'white-space:nowrap">{escape(b)}</td></tr>'
        for a, b in linhas
    )
    return (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'style="border-collapse:collapse;margin:0 0 16px;font-size:15px">{corpo}</table>'
    )


def montar_html(c: ConteudoEmail) -> str:
    paragrafos = "".join(
        f'<p style="margin:0 0 16px;line-height:1.5">{escape(p)}</p>' for p in c.paragrafos
    )
    destaque = (
        f'<div style="background:#eff6ff;border-left:4px solid {AZUL};padding:12px 16px;'
        f'margin:0 0 16px;white-space:pre-line;line-height:1.5">{escape(c.destaque)}</div>'
        if c.destaque
        else ""
    )
    botao = ""
    if c.botao_texto and c.botao_link:
        link = escape(c.botao_link, quote=True)
        botao = (
            f'<p style="margin:24px 0"><a href="{link}" style="background:#f5b700;color:{TEXTO};'
            "padding:12px 20px;border-radius:8px;text-decoration:none;font-weight:bold;"
            f'display:inline-block">{escape(c.botao_texto)}</a></p>'
            f'<p style="font-size:13px;color:{SECUNDARIO}">Se o botão não funcionar, copie e '
            f"cole no navegador:<br>{escape(c.botao_link)}</p>"
        )
    rodape = "".join(f"{escape(linha)}<br>" for linha in c.rodape)
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(c.titulo)}</title></head>
<body style="margin:0;background:#f8fafc;font-family:Arial,Helvetica,sans-serif;color:{TEXTO}">
<div style="display:none;max-height:0;overflow:hidden">{escape(c.preheader)}</div>
<div style="max-width:560px;margin:0 auto;padding:16px">
<div style="background:{AZUL};color:#ffffff;padding:16px 24px;border-radius:12px 12px 0 0;
font-size:22px;font-weight:bold">Elici<span style="color:#f5b700">belts</span></div>
<div style="background:#ffffff;padding:24px;border-radius:0 0 12px 12px">
<h1 style="font-size:20px;margin:0 0 16px">{escape(c.titulo)}</h1>
{paragrafos}{destaque}{_tabela(c.linhas_tabela) if c.linhas_tabela else ""}{botao}
</div>
<p style="font-size:12px;color:{SECUNDARIO};line-height:1.5;margin:16px 8px">
{rodape}Este é um e-mail automático. Para falar com a loja, use o atendimento informado no site.
</p></div></body></html>"""


def montar_texto(c: ConteudoEmail) -> str:
    partes = [c.titulo, "", *c.paragrafos]
    if c.destaque:
        partes += ["", c.destaque]
    if c.linhas_tabela:
        partes += ["", *(f"{a}: {b}" for a, b in c.linhas_tabela)]
    if c.botao_texto and c.botao_link:
        partes += ["", f"{c.botao_texto}: {c.botao_link}"]
    if c.rodape:
        partes += ["", "--", *c.rodape]
    partes += ["Este é um e-mail automático."]
    return "\n".join(partes)
