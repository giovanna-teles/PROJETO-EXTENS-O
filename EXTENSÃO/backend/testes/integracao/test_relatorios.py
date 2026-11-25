"""Relatórios REL-01..15, dashboard (RF-ADM-02) e planilha de produtos (RF-ADM-05)."""

import csv
import io
from typing import Any

import pytest
from httpx import AsyncClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.datas import hoje_local
from app.modulos.catalogo.modelos import Produto
from app.modulos.relatorios.consultas import CATALOGO
from app.nucleo.config import Configuracoes, obter_configuracoes
from app.nucleo.limitador import limitador
from testes.conftest import AdminTeste
from testes.fabricas import criar_produto
from testes.integracao.test_posvenda import RASTREIO, _pago, _status

REL = "/api/v1/admin/relatorios"
HOJE = hoje_local().isoformat()


@pytest.fixture(autouse=True)
def _emissores_simulados(config_teste: Configuracoes, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVEDOR_NFE", "simulado")
    monkeypatch.setenv("ETIQUETAS_SIMULADAS", "true")
    obter_configuracoes.cache_clear()


@pytest.fixture
async def venda(
    cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste
) -> dict[str, Any]:
    """1 pedido pago (2 × R$ 100, custo R$ 20, Pix −5%, frete R$ 15 → R$ 205), com NF-e e
    etiqueta de custo R$ 18,90."""
    pedido_id, numero = await _pago(cliente_pf, compra, loja)
    await _status(loja, pedido_id, "EM_SEPARACAO")
    await loja.cliente.post(f"/api/v1/admin/pedidos/{pedido_id}/nfe/emitir")
    await loja.cliente.put(f"/api/v1/admin/pedidos/{pedido_id}/envio",
                           json={**RASTREIO, "custo_real_centavos": 1890})  # fmt: skip
    return {"pedido_id": pedido_id, "numero": numero, "produto": compra["produto"]}


async def _rel(c: AsyncClient, codigo: str, **params: str) -> dict[str, Any]:
    resposta = await c.get(f"{REL}/{codigo}", params={"inicio": HOJE, "fim": HOJE, **params})
    assert resposta.status_code == 200, resposta.text
    return dict(resposta.json())


class TestRelatorios:
    async def test_todos_os_relatorios_geram_em_todos_os_formatos(
        self, venda: dict[str, Any], loja: AdminTeste
    ) -> None:
        catalogo = (await loja.cliente.get(REL)).json()
        assert [r["codigo"] for r in catalogo] == [f"REL-{n:02d}" for n in range(1, 16)]
        for definicao in CATALOGO:
            limitador.limpar()  # 45 downloads seguidos passariam do limite de 30/min (correto)
            dados = await _rel(loja.cliente, definicao.codigo)
            assert dados["colunas"], definicao.codigo
            for formato, inicio in (("csv", b"\xef\xbb\xbf"), ("xlsx", b"PK"), ("pdf", b"%PDF")):
                arquivo = await loja.cliente.get(
                    f"{REL}/{definicao.codigo}",
                    params={"inicio": HOJE, "fim": HOJE, "formato": formato},
                )
                assert arquivo.status_code == 200, (definicao.codigo, formato)
                assert arquivo.content.startswith(inicio), (definicao.codigo, formato)
                assert arquivo.headers["cache-control"] == "no-store"
                assert f"{definicao.codigo}" in arquivo.headers["content-disposition"]

    async def test_vendas_abc_margem_fretes_e_notas(
        self, venda: dict[str, Any], loja: AdminTeste
    ) -> None:
        c = loja.cliente
        vendas = await _rel(c, "REL-01", opcao="mes")
        assert vendas["totais"]["pedidos"] == 1
        assert vendas["totais"]["total"] == 20500
        assert vendas["totais"]["descontos"] == 1000  # Pix 5%
        assert vendas["totais"]["ticket_medio"] == 20500

        abc = await _rel(c, "REL-02")
        assert abc["linhas"][0]["classe"] == "A"
        assert abc["linhas"][0]["quantidade"] == 2
        por_categoria = await _rel(c, "REL-02", opcao="categoria")
        assert por_categoria["colunas"][1]["titulo"] == "Categoria"

        margem = await _rel(c, "REL-08", opcao="pedido")
        linha = margem["linhas"][0]
        assert (linha["receita"], linha["custo"], linha["margem"]) == (19000, 4000, 15000)
        assert linha["margem_perc"] == pytest.approx(78.9)

        fretes = await _rel(c, "REL-12")
        assert (fretes["totais"]["cobrado"], fretes["totais"]["custo"]) == (1500, 1890)
        assert fretes["totais"]["diferenca"] == -390

        notas = await _rel(c, "REL-15")
        assert notas["linhas"][0]["status"] == "Autorizada"
        assert notas["linhas"][0]["origem"] == "Simulada (sem valor fiscal)"

        status = await _rel(c, "REL-04")
        separacao = next(x for x in status["linhas"] if x["status"] == "Em separação")
        assert separacao["pedidos"] == 1
        aguardando = next(x for x in status["linhas"] if x["status"] == "Aguardando pagamento")
        assert aguardando["amostra"] == 1  # passou pela etapa e saiu dela

        estoque = await _rel(c, "REL-05")
        produto = next(x for x in estoque["linhas"] if x["sku"] == venda["produto"].sku)
        assert (produto["fisico"], produto["valor_custo"]) == (3, 3 * 2000)
        assert estoque["inicio"] is None  # posição atual, sem período

        dre = await _rel(c, "REL-11")
        resultado = next(x for x in dre["linhas"] if x["linha"].endswith("Resultado do período"))
        assert resultado["valor"] == 20500 - 4000 - 1890

    async def test_planilha_formatos_e_seguranca(
        self, venda: dict[str, Any], loja: AdminTeste, db: AsyncSession
    ) -> None:
        # Nome de cliente começando com "=" não vira fórmula no Excel/CSV (OWASP).
        from app.modulos.pedidos.modelos import Pedido  # noqa: PLC0415

        pedido = await db.get(Pedido, venda["pedido_id"])
        assert pedido
        pedido.cliente_nome = '=HYPERLINK("http://mal")'
        await db.commit()
        arquivo = await loja.cliente.get(
            f"{REL}/REL-03", params={"inicio": HOJE, "fim": HOJE, "formato": "csv"}
        )
        linhas = list(csv.reader(io.StringIO(arquivo.content.decode("utf-8-sig")), delimiter=";"))
        assert linhas[0][1] == "Cliente"
        assert linhas[1][1].startswith("'=")
        assert linhas[1][4] == "205,00"  # reais com vírgula

        planilha = load_workbook(io.BytesIO((await loja.cliente.get(
            f"{REL}/REL-01", params={"inicio": HOJE, "fim": HOJE, "formato": "xlsx"})).content))  # fmt: skip
        aba = planilha.active
        assert aba is not None
        cabecalho = next(i for i, r in enumerate(aba.iter_rows(values_only=True), 1)
                         if r[0] == "Período")  # fmt: skip
        assert aba.cell(row=cabecalho + 1, column=6).value == 205.0  # número, não texto

    async def test_validacoes_e_permissao(
        self, admin_logado: AdminTeste, cliente_pf: AsyncClient
    ) -> None:
        c = admin_logado.cliente
        assert (await c.get(f"{REL}/REL-99")).status_code == 404
        invertido = await c.get(f"{REL}/REL-01", params={"inicio": HOJE, "fim": "2020-01-01"})
        assert invertido.status_code == 422
        opcao = await c.get(f"{REL}/REL-01", params={"opcao": "ano"})
        assert opcao.status_code == 422
        longo = await c.get(f"{REL}/REL-01", params={"inicio": "2020-01-01", "fim": HOJE})
        assert longo.status_code == 422
        vazio = (await c.get(f"{REL}/REL-01")).json()  # padrão: mês atual
        assert vazio["linhas"] == []
        assert (await cliente_pf.get(f"{REL}/REL-01")).status_code == 403
        assert (await cliente_pf.get("/api/v1/admin/dashboard")).status_code == 403


class TestDashboard:
    async def test_numeros_do_painel(self, venda: dict[str, Any], loja: AdminTeste) -> None:
        dados = (await loja.cliente.get("/api/v1/admin/dashboard")).json()
        assert dados["hoje"] == {"pedidos": 1, "faturamento_centavos": 20500,
                                 "ticket_medio_centavos": 20500}  # fmt: skip
        assert dados["mes"]["faturamento_centavos"] == 20500
        status = {x["status"]: x["quantidade"] for x in dados["pedidos_por_status"]}
        assert status["EM_SEPARACAO"] == 1
        assert len(dados["faturamento_mensal"]) == 12
        assert dados["faturamento_mensal"][-1]["valor_centavos"] == 20500
        assert len(dados["faturamento_diario"]) == 30
        assert dados["faturamento_diario"][-1] == {"periodo": HOJE, "valor_centavos": 20500}


def _xlsx(linhas: list[list[Any]]) -> bytes:
    planilha = Workbook()
    aba = planilha.active
    assert aba is not None
    for linha in linhas:
        aba.append(linha)
    saida = io.BytesIO()
    planilha.save(saida)
    return saida.getvalue()


class TestPlanilhaProdutos:
    URL = "/api/v1/admin/planilhas/produtos"

    async def test_exporta_e_reimporta_atualizando_e_criando(
        self, admin_logado: AdminTeste, db: AsyncSession
    ) -> None:
        c = admin_logado.cliente
        produto = await criar_produto(db, estoque=7, preco_venda_centavos=5000)
        exportado = await c.get(self.URL)
        assert exportado.headers["content-disposition"].endswith('.xlsx"')
        aba = load_workbook(io.BytesIO(exportado.content)).active
        assert aba is not None
        linhas = [list(x) for x in aba.iter_rows(values_only=True)]
        titulos = linhas[0]
        assert titulos[0] == "SKU"
        assert linhas[1][titulos.index("Preço de venda (R$)")] == 50.0
        assert linhas[1][titulos.index("Estoque físico (só leitura)")] == 7

        # Atualiza o preço do existente (só as colunas enviadas) e cria um novo.
        nova = linhas[1].copy()
        nova[titulos.index("SKU")] = "NOVO-001"
        nova[titulos.index("Nome")] = "Correia nova importada"
        planilha = _xlsx([
            titulos,
            [linhas[1][0], *([None] * (titulos.index("Preço de venda (R$)") - 1)), 62.9],
            nova,
        ])  # fmt: skip
        previa = (await c.post(self.URL, files={"arquivo": ("p.xlsx", planilha)},
                               data={"simular": "true"})).json()  # fmt: skip
        assert (previa["novos"], previa["atualizados"], previa["erros"]) == (1, 1, [])
        assert previa["aplicado"] is False
        assert await db.scalar(select(Produto.id).where(Produto.sku == "NOVO-001")) is None

        aplicado = (await c.post(self.URL, files={"arquivo": ("p.xlsx", planilha)},
                                 data={"simular": "false"})).json()  # fmt: skip
        assert aplicado["aplicado"] is True
        await db.refresh(produto)
        assert produto.preco_venda_centavos == 6290
        assert produto.estoque_fisico == 7  # estoque não é importado (RN-EST-02)
        assert produto.nome.startswith("Correia teste")  # célula vazia mantém o valor
        novo = await db.scalar(select(Produto).where(Produto.sku == "NOVO-001"))
        assert novo
        assert novo.estoque_fisico == 0

    async def test_erros_por_linha_e_nada_e_gravado(
        self, admin_logado: AdminTeste, db: AsyncSession
    ) -> None:
        c = admin_logado.cliente
        produto = await criar_produto(db)
        texto = (
            "SKU;Nome;Categoria;Marca;NCM;Peso (g);Embalagem: altura (mm);"
            "Embalagem: largura (mm);Embalagem: comprimento (mm);Preço de custo (R$);"
            "Preço de venda (R$);Ativo (Sim/Não)\r\n"
            f"{produto.sku};;;;;;;;;;1.234,56;Sim\r\n"
            "NOVO-1;Correia;Inexistente;Marca X;40103200;100;10;10;10;1,00;abc;talvez\r\n"
            f"{produto.sku};;;;;;;;;;10;\r\n"
        )
        resultado = (await c.post(self.URL, files={"arquivo": ("p.csv", texto.encode())},
                                  data={"simular": "false"})).json()  # fmt: skip
        assert resultado["aplicado"] is False
        por_linha = {e["linha"]: " ".join(e["mensagens"]) for e in resultado["erros"]}
        assert set(por_linha) == {3, 4}
        assert "Categoria “Inexistente” não cadastrada" in por_linha[3]
        assert "Preço de venda (R$): número inválido" in por_linha[3]
        assert "Ativo (Sim/Não): use Sim ou Não" in por_linha[3]
        assert "SKU repetido" in por_linha[4]
        await db.refresh(produto)
        assert produto.preco_venda_centavos == 5000  # tudo ou nada

    async def test_arquivo_invalido(self, admin_logado: AdminTeste) -> None:
        c = admin_logado.cliente
        txt = await c.post(self.URL, files={"arquivo": ("p.txt", b"a;b")})
        assert "xlsx" in txt.json()["erro"]["mensagem"]
        sem_sku = await c.post(self.URL, files={"arquivo": ("p.csv", b"Nome;Marca\r\nX;Y\r\n")})
        assert "SKU" in sem_sku.json()["erro"]["mensagem"]
        quebrado = await c.post(self.URL, files={"arquivo": ("p.xlsx", b"nao e zip")})
        assert quebrado.status_code == 422
