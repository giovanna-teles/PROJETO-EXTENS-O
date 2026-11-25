"""Exportação dos relatórios em CSV, Excel (.xlsx) e PDF (RF-ADM-19).

- CSV: UTF-8 com BOM e ";" como separador, para o Excel brasileiro abrir certo; valores em
  reais com vírgula decimal.
- Excel: números de verdade (somáveis), formato de moeda/percentual, cabeçalho congelado.
- PDF: paisagem A4, com título, período, data de geração e números de página.
- Proteção contra "injeção de fórmula" (CSV/Excel): textos que começam com = + - @ ganham um
  apóstrofo, para não virarem fórmula ao abrir a planilha (OWASP).
"""

import csv
import io
from datetime import date, datetime
from typing import Any

from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.compartilhado.datas import FUSO_BRASILIA
from app.modulos.relatorios.base import Coluna, Relatorio
from app.nucleo.banco import agora_utc

PERIGOSOS = ("=", "+", "-", "@", "\t", "\r")
FORMATO_MOEDA = '"R$" #,##0.00;[Red]-"R$" #,##0.00'


def _texto_seguro(valor: str) -> str:
    return f"'{valor}" if valor.startswith(PERIGOSOS) else valor


def _reais(centavos: int) -> str:
    return f"{centavos / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def formatar(coluna: Coluna, valor: Any) -> str:
    """Texto do valor para CSV e PDF."""
    if valor is None:
        return ""
    if coluna.tipo == "moeda":
        return _reais(int(valor))
    if coluna.tipo == "percentual":
        return f"{float(valor):.1f}%".replace(".", ",")
    if coluna.tipo == "data" and isinstance(valor, (date, datetime)):
        return f"{valor:%d/%m/%Y}"
    if coluna.tipo == "inteiro":
        return f"{int(valor):,}".replace(",", ".")
    return _texto_seguro(str(valor))


def _linhas_com_total(relatorio: Relatorio) -> list[dict[str, Any]]:
    return [*relatorio.linhas, relatorio.totais] if relatorio.totais else relatorio.linhas


def para_csv(relatorio: Relatorio) -> bytes:
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    escritor.writerow([c.titulo for c in relatorio.colunas])
    for linha in _linhas_com_total(relatorio):
        escritor.writerow([formatar(c, linha.get(c.chave)) for c in relatorio.colunas])
    return ("﻿" + saida.getvalue()).encode("utf-8")


def _valor_excel(coluna: Coluna, valor: Any) -> Any:
    """Número de verdade no Excel (somável); moeda em reais e percentual em fração."""
    if valor is None:
        return None
    if coluna.tipo == "moeda":
        return int(valor) / 100
    if coluna.tipo == "percentual":
        return float(valor) / 100
    if coluna.tipo in ("inteiro", "data"):
        return valor
    return _texto_seguro(str(valor))


def para_xlsx(relatorio: Relatorio) -> bytes:
    planilha = Workbook()
    aba = planilha.active
    assert aba is not None  # noqa: S101 — toda pasta nova tem uma aba ativa
    aba.title = relatorio.codigo
    aba.append([f"{relatorio.codigo} — {relatorio.titulo}"])
    aba.append([f"Período: {relatorio.periodo}"])
    aba.append([])
    aba["A1"].font = Font(bold=True, size=14)
    aba.append([c.titulo for c in relatorio.colunas])
    cabecalho = aba.max_row
    for celula in aba[cabecalho]:
        celula.font = Font(bold=True, color="FFFFFF")
        celula.fill = PatternFill("solid", fgColor="1E4FD8")
        celula.alignment = Alignment(wrap_text=True, vertical="center")
    for linha in _linhas_com_total(relatorio):
        aba.append([_valor_excel(c, linha.get(c.chave)) for c in relatorio.colunas])
    for indice, c in enumerate(relatorio.colunas, start=1):
        letra = get_column_letter(indice)
        formato = {"moeda": FORMATO_MOEDA, "percentual": "0.0%", "data": "dd/mm/yyyy",
                   "inteiro": "#,##0"}.get(c.tipo)  # fmt: skip
        for (celula,) in aba.iter_rows(min_row=cabecalho + 1, min_col=indice, max_col=indice):
            if formato:
                celula.number_format = formato
        amostra = [len(formatar(c, x.get(c.chave))) for x in relatorio.linhas[:200]]
        largura = max([len(c.titulo), 8, *amostra])
        aba.column_dimensions[letra].width = min(largura + 2, 60)
    if relatorio.totais:
        for celula in aba[aba.max_row]:
            celula.font = Font(bold=True)
    aba.freeze_panes = f"A{cabecalho + 1}"
    for observacao in relatorio.observacoes:
        aba.append([])
        aba.append([observacao])
    saida = io.BytesIO()
    planilha.save(saida)
    return saida.getvalue()


class _Pdf(FPDF):
    def __init__(self, relatorio: Relatorio) -> None:
        super().__init__(orientation="L", unit="mm", format="A4")
        self.relatorio = relatorio
        self.gerado = agora_utc().astimezone(FUSO_BRASILIA)
        self.set_auto_page_break(auto=True, margin=15)
        self.set_title(_latin1(f"{relatorio.codigo} — {relatorio.titulo}"))
        self.set_creator("Elicibelts")

    def header(self) -> None:
        self.set_font("Helvetica", "B", 13)
        self.cell(0, 7, _latin1(f"{self.relatorio.codigo} - {self.relatorio.titulo}"),
                  new_x="LMARGIN", new_y="NEXT")  # fmt: skip
        self.set_font("Helvetica", "", 9)
        self.cell(0, 5, _latin1(f"Período: {self.relatorio.periodo}   ·   Gerado em "
                                f"{self.gerado:%d/%m/%Y %H:%M}"),
                  new_x="LMARGIN", new_y="NEXT")  # fmt: skip
        self.ln(2)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.cell(0, 6, _latin1(f"Elicibelts — página {self.page_no()}/{{nb}}"), align="C")


def _latin1(texto: str) -> str:
    """As fontes padrão do PDF usam Latin-1: acentos funcionam; outros símbolos viram '?'."""
    texto = texto.replace("—", "-").replace("–", "-").replace("−", "-").replace("·", "-")
    return texto.encode("latin-1", errors="replace").decode("latin-1")


def para_pdf(relatorio: Relatorio) -> bytes:
    pdf = _Pdf(relatorio)
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_font("Helvetica", "", 8)
    numericas = {"moeda", "percentual", "inteiro"}
    alinhamentos = tuple("RIGHT" if c.tipo in numericas else "LEFT" for c in relatorio.colunas)
    larguras = [3 if c.tipo == "texto" else 1.6 for c in relatorio.colunas]
    with pdf.table(
        col_widths=tuple(larguras), text_align=alinhamentos, line_height=4.5,
        first_row_as_headings=True, repeat_headings=1,
    ) as tabela:  # fmt: skip
        tabela.row([_latin1(c.titulo) for c in relatorio.colunas])
        for linha in _linhas_com_total(relatorio):
            tabela.row([_latin1(formatar(c, linha.get(c.chave))) for c in relatorio.colunas])
    if not relatorio.linhas:
        pdf.ln(3)
        pdf.cell(0, 6, _latin1("Nenhum registro no período."))
    for observacao in relatorio.observacoes:
        pdf.ln(3)
        pdf.multi_cell(0, 5, _latin1(observacao))
    return bytes(pdf.output())
