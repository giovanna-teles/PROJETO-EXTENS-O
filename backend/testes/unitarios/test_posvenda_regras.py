"""Regras puras do pós-venda: chave da NF-e, chave Pix, prazos do CDC, valor do estorno,
leitura segura do XML, PDF simples e o adaptador de etiquetas do Melhor Envio."""

import json
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from app.compartilhado.pdf import gerar_pdf_texto
from app.compartilhado.validadores import normalizar_chave_pix
from app.integracoes.envio import DadosEtiqueta, ItemEnvio, PessoaEnvio, VolumeEnvio
from app.integracoes.envio.melhor_envio import EmissorEtiquetasMelhorEnvio
from app.integracoes.nfe import DadosEmissaoNfe, DestinatarioNfe, EmitenteNfe, ItemNfe
from app.integracoes.nfe.chave import chave_valida, digito_verificador, montar_chave
from app.integracoes.nfe.simulado import EmissorNfeSimulado
from app.modulos.posvenda import regras
from app.modulos.posvenda.modelos import TipoDevolucao
from app.modulos.posvenda.xml_nfe import ler_xml_nfe
from app.nucleo.erros import DadosInvalidosErro, RegraNegocioErro, ServicoIndisponivelErro

# ------------------------------------------------------------------------------ chave da NF-e


def test_chave_nfe_tem_44_posicoes_e_dv_correto() -> None:
    chave = montar_chave(
        uf="SP", ano_mes="2611", cnpj="11222333000181", serie=1, numero=123, codigo=12345678
    )
    assert len(chave) == 44
    assert chave.startswith("352611112223330001815500100000012311234567")
    assert chave_valida(chave)
    adulterada = chave[:20] + ("1" if chave[20] != "1" else "2") + chave[21:]
    assert not chave_valida(adulterada)


def test_dv_conhecido_e_cnpj_alfanumerico() -> None:
    # Soma ponderada 2..9 da direita para a esquerda: "1" → 2 → resto 2 → DV 9.
    assert digito_verificador("1") == 9
    assert digito_verificador("0") == 0
    chave = montar_chave(
        uf="RJ", ano_mes="2607", cnpj="12ABC34501DE35", serie=2, numero=1, codigo=1
    )
    assert chave_valida(chave)
    assert not chave_valida("123")


# -------------------------------------------------------------------------------- chave Pix


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("Financeiro@Loja.com.br", "financeiro@loja.com.br"),
        ("529.982.247-25", "52998224725"),
        ("11.222.333/0001-81", "11222333000181"),
        ("+55 (11) 98765-4321", "+5511987654321"),
        ("123E4567-E89B-12D3-A456-426614174000", "123e4567-e89b-12d3-a456-426614174000"),
        ("123.456.789-00", None),  # CPF inválido
        ("+55 11 3333-4444", None),  # fixo não é chave Pix
        ("sem-arroba", None),
        ("", None),
    ],
)
def test_normaliza_chave_pix(entrada: str, esperado: str | None) -> None:
    assert normalizar_chave_pix(entrada) == esperado


# ----------------------------------------------------------------------------- prazos do CDC

ENTREGA = datetime(2026, 11, 2, 15, 0, tzinfo=UTC)  # 02/11 12h em Brasília


def test_arrependimento_ate_7_dias_corridos() -> None:
    assert regras.prazo_arrependimento(ENTREGA) == date(2026, 11, 9)
    regras.validar_prazo(TipoDevolucao.ARREPENDIMENTO, ENTREGA, date(2026, 11, 9), None)
    with pytest.raises(regras.PrazoDevolucaoErro, match="09/11/2026"):
        regras.validar_prazo(TipoDevolucao.ARREPENDIMENTO, ENTREGA, date(2026, 11, 10), None)


def test_entrega_tarde_da_noite_conta_no_dia_local() -> None:
    # 03/11 01h UTC = 02/11 22h em Brasília: o prazo conta do dia 02.
    noite = datetime(2026, 11, 3, 1, 0, tzinfo=UTC)
    assert regras.prazo_arrependimento(noite) == date(2026, 11, 9)


def test_defeito_90_dias_da_constatacao() -> None:
    hoje = date(2027, 3, 1)
    with pytest.raises(RegraNegocioErro, match="data em que percebeu"):
        regras.validar_prazo(TipoDevolucao.DEFEITO, ENTREGA, hoje, None)
    with pytest.raises(RegraNegocioErro, match="entre o recebimento e hoje"):
        regras.validar_prazo(TipoDevolucao.DEFEITO, ENTREGA, hoje, date(2026, 10, 1))
    with pytest.raises(RegraNegocioErro, match="entre o recebimento e hoje"):
        regras.validar_prazo(TipoDevolucao.DEFEITO, ENTREGA, hoje, date(2027, 3, 2))
    # Defeito oculto percebido em janeiro: ainda dentro dos 90 dias.
    regras.validar_prazo(TipoDevolucao.DEFEITO, ENTREGA, hoje, date(2027, 1, 10))
    with pytest.raises(regras.PrazoDevolucaoErro):
        regras.validar_prazo(TipoDevolucao.DEFEITO, ENTREGA, hoje, date(2026, 11, 20))


def test_prazo_cancelamento_nfe_24h() -> None:
    assert regras.nfe_cancelavel_ate(ENTREGA) == ENTREGA + timedelta(hours=24)


# -------------------------------------------------------------------------- valor do estorno


def _item(id_: int, quantidade: int, total: int) -> SimpleNamespace:
    return SimpleNamespace(id=id_, quantidade=quantidade, total_centavos=total)


def _pedido(**extra: Any) -> Any:
    """2 × A (R$ 100) + 1 × B (R$ 50) = R$ 250; cupom/Pix −R$ 20; frete R$ 15 → total R$ 245."""
    base: dict[str, Any] = {
        "itens": [_item(1, 2, 20000), _item(2, 1, 5000)],
        "total_centavos": 24500, "frete_centavos": 1500, "estornos": [], "devolucoes": [],
    }  # fmt: skip
    base.update(extra)
    return SimpleNamespace(**base)


def _devolucao(status: str, itens: dict[int, int], valor: int | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        status=status,
        valor_estorno_centavos=valor,
        itens=[SimpleNamespace(item_pedido_id=i, quantidade=q) for i, q in itens.items()],
    )


def test_estorno_parcial_proporcional_ao_valor_pago() -> None:
    pedido = _pedido()
    # Produtos pagos = 245 − 15 = R$ 230. 1 unidade de A = 100/250 → R$ 92,00.
    assert regras.valor_sugerido(pedido, {1: 1}) == 9200
    assert regras.valor_sugerido(pedido, {2: 1}) == 4600


def test_devolucao_completa_inclui_frete_e_saldo() -> None:
    pedido = _pedido()
    assert regras.valor_sugerido(pedido, {1: 2, 2: 1}) == 24500  # RN-DEV-02: frete de ida
    # Já houve estorno parcial de R$ 92: a última devolução recebe o saldo.
    pedido = _pedido(
        estornos=[SimpleNamespace(valor_centavos=9200)],
        devolucoes=[_devolucao("ESTORNADA", {1: 1})],
    )
    assert regras.quantidades_devolviveis(pedido) == {1: 1, 2: 1}
    assert regras.valor_sugerido(pedido, {1: 1, 2: 1}) == 15300


def test_devolucao_ja_registrada_e_recusada_nao_conta() -> None:
    registrada = _devolucao("SOLICITADA", {1: 2, 2: 1})
    pedido = _pedido(devolucoes=[registrada, _devolucao("RECUSADA", {1: 2})])
    assert regras.quantidades_devolviveis(pedido) == {1: 0, 2: 0}
    assert regras.valor_sugerido(pedido, {1: 2, 2: 1}, ja_registrada=True) == 24500


def test_valor_maximo_desconta_estornos_e_devolucoes_aprovadas() -> None:
    pedido = _pedido(
        estornos=[SimpleNamespace(valor_centavos=4000)],
        devolucoes=[_devolucao("APROVADA", {2: 1}, valor=4600)],
    )
    assert regras.valor_maximo_estorno(pedido) == 24500 - 4000 - 4600


# ---------------------------------------------------------------------------- XML da NF-e


def _dados_emissao(documento: str = "52998224725") -> DadosEmissaoNfe:
    return DadosEmissaoNfe(
        referencia="ELC-2026-000001", numero=7, serie=1,
        emitida_em=datetime(2026, 11, 11, 13, 0, tzinfo=UTC),
        emitente=EmitenteNfe("11222333000181", "Elicibelts Ltda", "123456789", "SP", "São Paulo"),
        destinatario=DestinatarioNfe(
            nome="Maria da Silva", tipo_pessoa="PF", documento=documento,
            inscricao_estadual=None, logradouro="Av. Paulista", numero="1000",
            complemento=None, bairro="Bela Vista", cidade="São Paulo", uf="SP",
            cep="01310100", codigo_ibge="3550308", email="maria@exemplo.com.br",
        ),
        itens=[ItemNfe("ELC-A32", "Correia (A-32)", "40103100", 2, 10000, 20000)],
        produtos_centavos=20000, desconto_centavos=1000, frete_centavos=1500,
        total_centavos=20500,
    )  # fmt: skip


async def test_xml_simulado_e_lido_de_volta() -> None:
    nota = await EmissorNfeSimulado().emitir(_dados_emissao())
    assert nota.status == "AUTORIZADA"
    assert nota.chave_acesso
    assert chave_valida(nota.chave_acesso)
    assert nota.danfe_pdf
    assert nota.danfe_pdf.startswith(b"%PDF-")
    assert nota.xml
    lida = ler_xml_nfe(nota.xml)
    assert lida.chave_acesso == nota.chave_acesso
    assert (lida.numero, lida.serie) == (7, 1)
    assert lida.documento_destinatario == "52998224725"
    assert lida.autorizada
    assert lida.total_centavos == 20500
    assert b"SEM VALOR FISCAL" in nota.xml


@pytest.mark.parametrize(
    "conteudo",
    [
        b"isto nao e xml",
        b"<?xml version='1.0'?><pedido><numero>1</numero></pedido>",
        # XXE: tentativa de ler arquivo do servidor
        b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///c:/windows/win.ini">]>'
        b"<nfeProc><infNFe>&e;</infNFe></nfeProc>",
        # "Billion laughs"
        b'<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]>'
        b"<nfeProc>&b;</nfeProc>",
    ],
)
def test_xml_invalido_ou_malicioso_e_recusado(conteudo: bytes) -> None:
    with pytest.raises(DadosInvalidosErro):
        ler_xml_nfe(conteudo)


def test_xml_sem_protocolo_nao_esta_autorizado() -> None:
    chave = montar_chave(uf="SP", ano_mes="2611", cnpj="11222333000181", serie=1, numero=5,
                         codigo=1)  # fmt: skip
    xml = (
        f'<NFe xmlns="http://www.portalfiscal.inf.br/nfe"><infNFe Id="NFe{chave}">'
        f"<ide><serie>1</serie><nNF>5</nNF></ide><dest><CNPJ>11222333000181</CNPJ></dest>"
        f"</infNFe></NFe>"
    ).encode()
    lida = ler_xml_nfe(xml)
    assert lida.chave_acesso == chave
    assert not lida.autorizada
    with pytest.raises(DadosInvalidosErro, match="1 MB"):
        ler_xml_nfe(b" " * (1024 * 1024 + 1))


# -------------------------------------------------------------------------------------- PDF


def test_pdf_texto_valido_e_com_varias_paginas() -> None:
    pdf = gerar_pdf_texto("Título (teste)", [f"Linha {i} — ação" for i in range(130)])
    assert pdf.startswith(b"%PDF-1.4")
    assert pdf.rstrip().endswith(b"%%EOF")
    assert b"/Count 3" in pdf  # 130 linhas / 60 por página
    assert b"\\(teste\\)" in pdf  # parênteses escapados


# ---------------------------------------------------------------- etiquetas no Melhor Envio


def _pessoa(empresa: bool) -> PessoaEnvio:
    return PessoaEnvio(
        nome="Loja" if empresa else "Maria", documento="11222333000181" if empresa else "52998224725",
        eh_empresa=empresa, inscricao_estadual="123" if empresa else None,
        telefone="+5511987654321", email="a@b.com.br", cep="01310100", logradouro="Rua A",
        numero="1", complemento=None, bairro="Centro", cidade="São Paulo", uf="SP",
    )  # fmt: skip


DADOS_ETIQUETA = DadosEtiqueta(
    referencia="ELC-2026-000001", servico_codigo="me:2", servico_nome="SEDEX",
    transportadora="Correios", remetente=_pessoa(True), destinatario=_pessoa(False),
    volume=VolumeEnvio(600, 40, 150, 300), itens=[ItemEnvio("Correia", 2, 10000)],
    valor_declarado_centavos=19000, chave_nfe="3" * 44, frete_cobrado_centavos=1500,
)  # fmt: skip


async def test_melhor_envio_gera_etiqueta_em_5_chamadas() -> None:
    chamadas: list[tuple[str, dict[str, Any]]] = []

    def responder(requisicao: httpx.Request) -> httpx.Response:
        caminho = requisicao.url.path.removeprefix("/api/v2/me")
        corpo = json.loads(requisicao.content)
        chamadas.append((caminho, corpo))
        assert requisicao.headers["Authorization"] == "Bearer token-teste"
        respostas: dict[str, Any] = {
            "/cart": {"id": "ord-1", "price": "21.45"},
            "/shipment/checkout": {"purchase": {"id": "p1"}},
            "/shipment/generate": {"ord-1": {"status": True}},
            "/shipment/print": {"url": "https://melhorenvio.com.br/imprimir/ord-1"},
            "/shipment/tracking": {"ord-1": {"status": "released", "tracking": "AA123BR"}},
        }
        return httpx.Response(200, json=respostas[caminho])

    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as cliente:
        emissor = EmissorEtiquetasMelhorEnvio("token-teste", "sandbox", "Elicibelts", cliente)
        assert emissor.atende("me:2")
        assert not emissor.atende("tabela:3")
        etiqueta = await emissor.gerar(DADOS_ETIQUETA)

    assert [c[0] for c in chamadas] == [
        "/cart", "/shipment/checkout", "/shipment/generate", "/shipment/print",
        "/shipment/tracking",
    ]  # fmt: skip
    carrinho = chamadas[0][1]
    assert carrinho["service"] == 2
    assert carrinho["from"]["company_document"] == "11222333000181"
    assert carrinho["to"]["document"] == "52998224725"
    assert carrinho["volumes"] == [{"height": 4, "width": 15, "length": 30, "weight": 0.6}]
    assert carrinho["options"]["invoice"]["key"] == "3" * 44
    assert etiqueta.custo_centavos == 2145
    assert etiqueta.codigo_rastreio == "AA123BR"
    assert etiqueta.etiqueta_url == "https://melhorenvio.com.br/imprimir/ord-1"


async def test_melhor_envio_rastreio_e_falhas() -> None:
    def responder(requisicao: httpx.Request) -> httpx.Response:
        if requisicao.url.path.endswith("/cart"):
            return httpx.Response(200, json={"sem": "id"})
        return httpx.Response(
            200,
            json={"ord-1": {"status": "delivered", "tracking": "AA1BR",
                            "posted_at": "2026-11-05 10:00:00",
                            "delivered_at": "2026-11-07 15:30:00"}},
        )  # fmt: skip

    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as cliente:
        emissor = EmissorEtiquetasMelhorEnvio("t", "producao", "Elicibelts", cliente)
        rastreio = await emissor.rastrear("ord-1")
        assert rastreio.status == "ENTREGUE"
        assert rastreio.entregue_em == datetime(2026, 11, 7, 15, 30)
        assert [e["descricao"] for e in rastreio.eventos] == ["Objeto postado", "Objeto entregue"]
        assert (await emissor.rastrear("outro")).status == "AGUARDANDO_POSTAGEM"
        with pytest.raises(ServicoIndisponivelErro):
            await emissor.gerar(DADOS_ETIQUETA)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _r: httpx.Response(500))
    ) as cliente:
        emissor = EmissorEtiquetasMelhorEnvio("t", "sandbox", "Elicibelts", cliente)
        with pytest.raises(ServicoIndisponivelErro):
            await emissor.rastrear("ord-1")
