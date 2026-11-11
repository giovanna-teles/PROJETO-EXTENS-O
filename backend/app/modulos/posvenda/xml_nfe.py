"""Leitura do XML de NF-e anexado pelo admin (nota emitida fora do sistema — RN-NFE-02).

Usa `defusedxml`: um XML malicioso (entidades externas, "billion laughs") é rejeitado em vez
de consumir memória ou ler arquivos do servidor (OWASP XXE).
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from xml.etree.ElementTree import Element

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import ParseError, fromstring

from app.integracoes.nfe.chave import chave_valida
from app.nucleo.erros import DadosInvalidosErro

TAMANHO_MAXIMO_XML = 1024 * 1024
CSTAT_AUTORIZADA = {"100", "150"}  # autorizado o uso (150 = fora do prazo)


@dataclass(frozen=True)
class NfeLida:
    chave_acesso: str
    numero: int
    serie: int
    documento_destinatario: str | None
    autorizada: bool
    protocolo: str | None
    total_centavos: int | None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _primeiro(raiz: Element, nome: str) -> Element | None:
    for elemento in raiz.iter():
        if _local(elemento.tag) == nome:
            return elemento
    return None


def _texto(raiz: Element | None, nome: str) -> str | None:
    if raiz is None:
        return None
    elemento = _primeiro(raiz, nome)
    return elemento.text.strip() if elemento is not None and elemento.text else None


def ler_xml_nfe(conteudo: bytes) -> NfeLida:
    invalido = DadosInvalidosErro(
        "O arquivo não é um XML de NF-e autorizada válido.",
        detalhes=[{"campo": "xml", "mensagem": "Envie o XML de distribuição (nfeProc)."}],
    )
    if len(conteudo) > TAMANHO_MAXIMO_XML:
        raise DadosInvalidosErro("O XML deve ter no máximo 1 MB.")
    try:
        raiz = fromstring(conteudo)
    except (ParseError, DefusedXmlException, ValueError) as erro:
        raise invalido from erro

    inf = _primeiro(raiz, "infNFe")
    if inf is None:
        raise invalido
    chave = (_texto(raiz, "chNFe") or inf.get("Id", "").removeprefix("NFe")).upper()
    numero, serie = _texto(inf, "nNF"), _texto(inf, "serie")
    if (
        not chave_valida(chave)
        or not (numero and numero.isdigit())
        or not (serie and serie.isdigit())
    ):
        raise invalido

    dest = _primeiro(inf, "dest")
    documento = _texto(dest, "CNPJ") or _texto(dest, "CPF")
    try:
        total = _texto(_primeiro(inf, "ICMSTot"), "vNF")
        total_centavos = int(Decimal(total) * 100) if total else None
    except InvalidOperation:
        total_centavos = None
    prot = _primeiro(raiz, "infProt")
    return NfeLida(
        chave_acesso=chave,
        numero=int(numero),
        serie=int(serie),
        documento_destinatario=documento.upper() if documento else None,
        autorizada=_texto(prot, "cStat") in CSTAT_AUTORIZADA,
        protocolo=_texto(prot, "nProt"),
        total_centavos=total_centavos,
    )
