"""Emissor de NF-e SIMULADO — somente desenvolvimento/testes (bloqueado em produção).

Gera uma chave de acesso com dígito verificador correto, um XML no formato `nfeProc`
(ambiente de HOMOLOGAÇÃO, tpAmb=2) e um DANFE simplificado em PDF. Os documentos trazem
"SEM VALOR FISCAL" em destaque. O provedor real (P-07) entra pela mesma interface.
"""

import secrets
import xml.etree.ElementTree as ET
from datetime import UTC

from app.compartilhado.datas import FUSO_BRASILIA as _BRASILIA
from app.compartilhado.pdf import gerar_pdf_texto
from app.integracoes.nfe.base import DadosEmissaoNfe, NfeEmitida
from app.integracoes.nfe.chave import montar_chave

NAMESPACE = "http://www.portalfiscal.inf.br/nfe"
AVISO = "DOCUMENTO SIMULADO - SEM VALOR FISCAL (ambiente de desenvolvimento)"
UF_PADRAO = "SP"  # usada só na chave simulada quando a empresa ainda não informou a UF


def _reais(centavos: int) -> str:
    return f"{centavos / 100:.2f}"


def _filho(pai: ET.Element, nome: str, texto: str | None = None) -> ET.Element:
    elemento = ET.SubElement(pai, nome)
    if texto is not None:
        elemento.text = texto
    return elemento


def gerar_xml(dados: DadosEmissaoNfe, chave: str, protocolo: str) -> bytes:
    proc = ET.Element("nfeProc", {"xmlns": NAMESPACE, "versao": "4.00"})
    nfe = _filho(proc, "NFe")
    inf = _filho(nfe, "infNFe")
    inf.set("Id", f"NFe{chave}")
    inf.set("versao", "4.00")
    ide = _filho(inf, "ide")
    for nome, valor in (
        ("cUF", chave[:2]), ("cNF", chave[35:43]), ("natOp", "Venda de mercadoria"),
        ("mod", "55"), ("serie", str(dados.serie)), ("nNF", str(dados.numero)),
        ("dhEmi", dados.emitida_em.astimezone(_BRASILIA).isoformat(timespec="seconds")),
        ("tpNF", "1"), ("tpAmb", "2"), ("cDV", chave[43]),
    ):  # fmt: skip
        _filho(ide, nome, valor)
    emit = _filho(inf, "emit")
    _filho(emit, "CNPJ", dados.emitente.cnpj or "0" * 14)
    _filho(emit, "xNome", dados.emitente.razao_social or "EMITENTE NAO CONFIGURADO")
    if dados.emitente.inscricao_estadual:
        _filho(emit, "IE", dados.emitente.inscricao_estadual)

    destino = dados.destinatario
    dest = _filho(inf, "dest")
    if destino.documento:
        _filho(dest, "CNPJ" if destino.tipo_pessoa == "PJ" else "CPF", destino.documento)
    _filho(dest, "xNome", destino.nome)
    ender = _filho(dest, "enderDest")
    for nome, valor in (
        ("xLgr", destino.logradouro), ("nro", destino.numero), ("xBairro", destino.bairro),
        ("cMun", destino.codigo_ibge or ""), ("xMun", destino.cidade), ("UF", destino.uf),
        ("CEP", destino.cep),
    ):  # fmt: skip
        _filho(ender, nome, valor)
    _filho(dest, "email", destino.email)

    for indice, item in enumerate(dados.itens, start=1):
        det = _filho(inf, "det")
        det.set("nItem", str(indice))
        prod = _filho(det, "prod")
        for nome, valor in (
            ("cProd", item.codigo), ("xProd", item.descricao), ("NCM", item.ncm),
            ("uCom", "UN"), ("qCom", f"{item.quantidade:.4f}"),
            ("vUnCom", _reais(item.valor_unitario_centavos)),
            ("vProd", _reais(item.valor_total_centavos)),
        ):  # fmt: skip
            _filho(prod, nome, valor)

    total = _filho(_filho(inf, "total"), "ICMSTot")
    _filho(total, "vProd", _reais(dados.produtos_centavos))
    _filho(total, "vFrete", _reais(dados.frete_centavos))
    _filho(total, "vDesc", _reais(dados.desconto_centavos))
    _filho(total, "vNF", _reais(dados.total_centavos))
    _filho(_filho(inf, "infAdic"), "infCpl", f"{AVISO}. Pedido {dados.referencia}.")

    prot = _filho(_filho(proc, "protNFe", None), "infProt")
    _filho(prot, "tpAmb", "2")
    _filho(prot, "chNFe", chave)
    _filho(prot, "dhRecbto", dados.emitida_em.astimezone(_BRASILIA).isoformat(timespec="seconds"))
    _filho(prot, "nProt", protocolo)
    _filho(prot, "cStat", "100")
    _filho(prot, "xMotivo", "Autorizado o uso da NF-e (SIMULADO)")
    conteudo: bytes = ET.tostring(proc, encoding="utf-8", xml_declaration=True)
    return conteudo


def gerar_danfe(dados: DadosEmissaoNfe, chave: str, protocolo: str) -> bytes:
    destino = dados.destinatario
    documento = f"{'CNPJ' if destino.tipo_pessoa == 'PJ' else 'CPF'} {destino.documento or '-'}"
    chave_formatada = " ".join(chave[i : i + 4] for i in range(0, 44, 4))
    linhas = [
        AVISO,
        "",
        f"NF-e nº {dados.numero:09d}  Série {dados.serie:03d}   Pedido {dados.referencia}",
        f"Chave de acesso: {chave_formatada}",
        f"Protocolo: {protocolo}",
        f"Emissão: {dados.emitida_em.astimezone(_BRASILIA):%d/%m/%Y %H:%M}",
        "",
        "EMITENTE",
        f"  {dados.emitente.razao_social or '(dados da empresa não configurados)'}",
        f"  CNPJ {dados.emitente.cnpj or '-'}   IE {dados.emitente.inscricao_estadual or '-'}",
        "",
        "DESTINATÁRIO",
        f"  {destino.nome}   {documento}",
        f"  {destino.logradouro}, {destino.numero} {destino.complemento or ''}".rstrip(),
        f"  {destino.bairro} - {destino.cidade}/{destino.uf} - CEP {destino.cep}",
        "",
        "PRODUTOS",
    ]
    for item in dados.itens:
        linhas.append(
            f"  {item.codigo}  {item.descricao[:55]}  NCM {item.ncm}  "
            f"{item.quantidade} x R$ {_reais(item.valor_unitario_centavos)} = "
            f"R$ {_reais(item.valor_total_centavos)}"
        )
    linhas += [
        "",
        f"Produtos: R$ {_reais(dados.produtos_centavos)}   Desconto: R$ "
        f"{_reais(dados.desconto_centavos)}   Frete: R$ {_reais(dados.frete_centavos)}",
        f"VALOR TOTAL DA NOTA: R$ {_reais(dados.total_centavos)}",
    ]
    return gerar_pdf_texto("DANFE - Documento Auxiliar da NF-e", linhas)


class EmissorNfeSimulado:
    nome = "SIMULADO"

    async def emitir(self, dados: DadosEmissaoNfe) -> NfeEmitida:
        emitida = dados.emitida_em.astimezone(UTC)
        chave = montar_chave(
            uf=dados.emitente.uf or UF_PADRAO,
            ano_mes=emitida.strftime("%y%m"),
            cnpj=dados.emitente.cnpj or "",
            serie=dados.serie,
            numero=dados.numero,
            codigo=secrets.randbelow(10**8),
        )
        protocolo = f"9{secrets.randbelow(10**14):014d}"
        return NfeEmitida(
            status="AUTORIZADA",
            chave_acesso=chave,
            protocolo=protocolo,
            mensagem="Autorizado o uso da NF-e (SIMULADO — sem valor fiscal).",
            xml=gerar_xml(dados, chave, protocolo),
            danfe_pdf=gerar_danfe(dados, chave, protocolo),
        )

    async def cancelar(self, chave_acesso: str, justificativa: str) -> None:
        return None  # no simulado o cancelamento é sempre aceito
