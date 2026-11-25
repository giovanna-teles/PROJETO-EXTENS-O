"""Financeiro (Etapa 8): RF-ADM-13..17, RN-FIN-01..08 e as decisões da PO de 11/11/2026."""

from datetime import datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.datas import FUSO_BRASILIA, hoje_local
from app.modulos.financeiro import servico, tarefas
from app.modulos.financeiro.modelos import Lancamento
from app.nucleo.config import Configuracoes, obter_configuracoes
from testes.conftest import AdminTeste, ler_emails
from testes.integracao.test_posvenda import CHAVE_PIX, COMPROVANTE, RASTREIO, _pago, _status

FIN = "/api/v1/admin/financeiro"


@pytest.fixture(autouse=True)
def _emissores_simulados(config_teste: Configuracoes, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVEDOR_NFE", "simulado")
    monkeypatch.setenv("ETIQUETAS_SIMULADAS", "true")
    obter_configuracoes.cache_clear()


async def _categoria(c: AsyncClient, nome: str) -> int:
    categorias = (await c.get(f"{FIN}/categorias")).json()
    return int(next(x["id"] for x in categorias if x["nome"] == nome))


def _iso(dias: int = 0) -> str:
    return (hoje_local() + timedelta(days=dias)).isoformat()


class TestLancamentosAutomaticos:
    async def test_venda_frete_estorno_e_dre(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste
    ) -> None:
        """Pedido de 2 × R$ 100 (custo R$ 20): Pix −5% = R$ 190 + frete R$ 15 = R$ 205."""
        pedido_id, numero = await _pago(cliente_pf, compra, loja)
        receber = (await loja.cliente.get(f"{FIN}/lancamentos", params={"tipo": "RECEBER"})).json()
        valores = sorted((x["categoria_nome"], x["valor_centavos"], x["situacao"])
                         for x in receber["itens"])  # fmt: skip
        assert valores == [("Frete cobrado", 1500, "PAGA"), ("Venda de produtos", 19000, "PAGA")]
        assert all(x["eh_automatico"] and x["pedido_numero"] == numero for x in receber["itens"])

        # Etiqueta com custo real → despesa "Frete pago" (RN-FIN-03)
        await _status(loja, pedido_id, "EM_SEPARACAO")
        await loja.cliente.put(
            f"/api/v1/admin/pedidos/{pedido_id}/envio",
            json={**RASTREIO, "custo_real_centavos": 1890},
        )
        hoje = _iso()
        dre = (await loja.cliente.get(f"{FIN}/dre", params={"inicio": hoje, "fim": hoje})).json()
        assert dre["receita_bruta"] == 20500
        assert dre["cmv"] == 4000  # custo do snapshot × quantidade (RN-FIN-02)
        assert dre["lucro_bruto"] == 16500
        assert dre["despesas_operacionais"] == 1890
        assert dre["resultado"] == 16500 - 1890
        assert dre["margem_bruta_bp"] == round(16500 * 10_000 / 20500)  # RN-FIN-07

        # Pedido cancelado com estorno: devolução de receita (RN-FIN-04) e CMV estornado.
        await loja.cliente.post(f"/api/v1/admin/pedidos/{pedido_id}/status",
                                json={"status": "CANCELADO"})  # fmt: skip
        estorno = (await loja.cliente.get(f"/api/v1/admin/pedidos/{pedido_id}")).json()[
            "posvenda_admin"
        ]["estornos"][0]
        await cliente_pf.post(
            f"/api/v1/pedidos/{numero}/estornos/{estorno['id']}/chave-pix",
            json={"chave_pix": CHAVE_PIX},
        )
        await loja.cliente.post(
            f"/api/v1/admin/pedidos/{pedido_id}/estornos/{estorno['id']}/concluir",
            files=COMPROVANTE,
        )
        dre = (await loja.cliente.get(f"{FIN}/dre", params={"inicio": hoje, "fim": hoje})).json()
        assert dre["deducoes"] == 20500
        assert dre["receita_liquida"] == 0
        assert dre["cmv"] == 0

        # Automáticos não são editados/cancelados à mão (acompanham o pedido).
        automatico = receber["itens"][0]["id"]
        cancelar = await loja.cliente.post(
            f"{FIN}/lancamentos/{automatico}/cancelar", json={"motivo": "teste manual"}
        )
        assert cancelar.json()["erro"]["codigo"] == "LANCAMENTO_NAO_PERMITIDO"

    async def test_sincroniza_pedidos_pagos_sem_lancamento(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste, db: AsyncSession
    ) -> None:
        await _pago(cliente_pf, compra, loja)
        await db.execute(delete(Lancamento))
        await db.commit()
        assert await servico.sincronizar_vendas(db) == 1
        assert await servico.sincronizar_vendas(db) == 0  # idempotente
        total = await db.scalar(select(Lancamento.valor_centavos).where(
            Lancamento.chave_automatica.like("pedido:%:produtos")))  # fmt: skip
        assert total == 19000


class TestLancamentosManuais:
    async def test_criar_baixar_cancelar(self, admin_logado: AdminTeste) -> None:
        c = admin_logado.cliente
        aluguel = await _categoria(c, "Aluguel")
        receita = await _categoria(c, "Outras receitas")
        corpo = {"tipo": "PAGAR", "descricao": "Aluguel do galpão", "categoria_id": receita,
                 "valor_centavos": 250000, "vencimento_em": _iso(-2)}  # fmt: skip
        errada = await c.post(f"{FIN}/lancamentos", json=corpo)
        assert errada.json()["erro"]["detalhes"][0]["campo"] == "categoria_id"

        criado = await c.post(f"{FIN}/lancamentos", json={**corpo, "categoria_id": aluguel})
        assert criado.status_code == 201, criado.text
        lancamento = criado.json()
        assert lancamento["situacao"] == "VENCIDA"  # aberta com vencimento no passado
        resumo = (await c.get(f"{FIN}/resumo")).json()
        assert resumo["pagar_vencido_centavos"] == 250000

        url = f"{FIN}/lancamentos/{lancamento['id']}"
        futuro = await c.post(f"{url}/baixar", json={"pago_em": _iso(1)})
        assert futuro.status_code == 422
        pago = (await c.post(f"{url}/baixar",
                             json={"pago_em": _iso(), "valor_pago_centavos": 255000})).json()  # fmt: skip
        assert (pago["situacao"], pago["valor_pago_centavos"]) == ("PAGA", 255000)  # com multa
        assert (await c.put(url, json={**corpo, "categoria_id": aluguel})).status_code == 422

        cancelado = (
            await c.post(f"{url}/cancelar", json={"motivo": "Lançado em duplicidade"})
        ).json()
        assert cancelado["status"] == "CANCELADA"  # RN-FIN-08: não exclui
        filtrado = (await c.get(f"{FIN}/lancamentos", params={"situacao": "CANCELADA"})).json()
        assert filtrado["total"] == 1

    async def test_recorrencia_mensal_mantem_tres_a_frente(
        self, admin_logado: AdminTeste, db: AsyncSession
    ) -> None:
        c = admin_logado.cliente
        internet = await _categoria(c, "Internet/Telefone")
        criado = (await c.post(f"{FIN}/lancamentos", json={
            "tipo": "PAGAR", "descricao": "Internet", "categoria_id": internet,
            "valor_centavos": 12990, "vencimento_em": _iso(), "recorrencia": "MENSAL",
        })).json()  # fmt: skip
        serie = (await c.get(f"{FIN}/lancamentos", params={"busca": "Internet"})).json()
        assert serie["total"] == 4  # a atual + 3 meses à frente (decisão da PO)
        vencimentos = sorted(x["vencimento_em"] for x in serie["itens"])
        assert vencimentos[0] == _iso()

        # Um mês "passa": a tarefa completa a série de novo.
        for item in await db.scalars(select(Lancamento)):
            item.vencimento_em -= timedelta(days=40)
        await db.commit()
        assert await servico.manter_recorrencias(db) >= 1
        futuras = [x for x in (await c.get(f"{FIN}/lancamentos", params={"busca": "Internet"}))
                   .json()["itens"] if x["vencimento_em"] > _iso()]  # fmt: skip
        assert len(futuras) == 3

        encerrada = await c.post(f"{FIN}/lancamentos/{criado['id']}/encerrar-recorrencia")
        assert encerrada.json()["recorrencia_ativa"] is False
        abertas = (await c.get(f"{FIN}/lancamentos",
                               params={"busca": "Internet", "situacao": "ABERTA"})).json()  # fmt: skip
        assert abertas["total"] == 0  # futuras canceladas
        assert await servico.manter_recorrencias(db) == 0


class TestFluxoDeCaixa:
    async def test_realizado_previsto_e_saldo(self, admin_logado: AdminTeste) -> None:
        c = admin_logado.cliente
        receita = await _categoria(c, "Outras receitas")
        energia = await _categoria(c, "Energia")
        antes = (await c.post(f"{FIN}/lancamentos", json={
            "tipo": "RECEBER", "descricao": "Aporte", "categoria_id": receita,
            "valor_centavos": 100000, "vencimento_em": _iso(-10)})).json()  # fmt: skip
        await c.post(f"{FIN}/lancamentos/{antes['id']}/baixar", json={"pago_em": _iso(-10)})
        await c.post(f"{FIN}/lancamentos", json={
            "tipo": "PAGAR", "descricao": "Conta de luz", "categoria_id": energia,
            "valor_centavos": 30000, "vencimento_em": _iso(5)})  # fmt: skip

        fluxo = (await c.get(f"{FIN}/fluxo-caixa",
                             params={"inicio": _iso(-1), "fim": _iso(30)})).json()  # fmt: skip
        assert fluxo["saldo_inicial"] == 100000  # realizado antes do período
        assert fluxo["periodos"] == [{
            "periodo": _iso(5), "entradas_realizadas": 0, "saidas_realizadas": 0,
            "entradas_previstas": 0, "saidas_previstas": 30000, "saldo_acumulado": 70000,
        }]  # fmt: skip
        invertido = await c.get(f"{FIN}/fluxo-caixa", params={"inicio": _iso(), "fim": _iso(-1)})
        assert invertido.status_code == 422


class TestComprasEImpostos:
    async def test_entrada_com_custo_medio_e_conta_a_pagar(
        self, admin_logado: AdminTeste, db: AsyncSession
    ) -> None:
        from testes.fabricas import criar_produto  # noqa: PLC0415

        c = admin_logado.cliente
        produto = await criar_produto(db, estoque=10, preco_custo_centavos=2000)
        fornecedor = (await c.post(f"{FIN}/fornecedores", json={
            "razao_social": "Correias do Brasil Ltda", "cnpj_cpf": "11.222.333/0001-81"})).json()  # fmt: skip
        corpo = {"produto_id": produto.id, "tipo": "ENTRADA", "quantidade": 30,
                 "custo_unitario_centavos": 3000, "documento_referencia": "NF 123",
                 "gerar_conta_pagar": True, "fornecedor_id": fornecedor["id"]}  # fmt: skip
        sem_vencimento = await c.post("/api/v1/admin/estoque/movimentacoes", json=corpo)
        assert sem_vencimento.json()["erro"]["detalhes"][0]["campo"] == "vencimento_em"
        ok = await c.post("/api/v1/admin/estoque/movimentacoes",
                          json={**corpo, "vencimento_em": _iso(30)})  # fmt: skip
        assert ok.status_code == 201, ok.text
        await db.refresh(produto)
        assert produto.preco_custo_centavos == 2750  # P-12: custo médio ponderado

        conta = (await c.get(f"{FIN}/lancamentos", params={"tipo": "PAGAR"})).json()["itens"][0]
        assert (conta["categoria_nome"], conta["valor_centavos"], conta["situacao"]) == (
            "Compra de mercadorias", 90000, "ABERTA",
        )  # fmt: skip
        assert conta["fornecedor_nome"] == "Correias do Brasil Ltda"
        assert "NF 123" in conta["descricao"]
        # Compra não entra na DRE (vira CMV quando vender).
        dre = (await c.get(f"{FIN}/dre", params={"inicio": _iso(-1), "fim": _iso(60)})).json()
        assert dre["resultado"] == 0
        # Só entrada com custo gera conta a pagar.
        perda = await c.post("/api/v1/admin/estoque/movimentacoes", json={
            "produto_id": produto.id, "tipo": "PERDA", "quantidade": 1, "motivo": "Avaria",
            "gerar_conta_pagar": True, "vencimento_em": _iso(30)})  # fmt: skip
        assert perda.status_code == 422

    async def test_impostos_estimados_na_dre(self, admin_logado: AdminTeste) -> None:
        c = admin_logado.cliente
        receita = await _categoria(c, "Outras receitas")
        venda = await _categoria(c, "Venda de produtos")
        impostos = await _categoria(c, "Impostos sobre vendas")
        await c.post(f"{FIN}/lancamentos", json={
            "tipo": "RECEBER", "descricao": "Venda balcão", "categoria_id": venda,
            "valor_centavos": 100000, "vencimento_em": _iso()})  # fmt: skip
        await c.post(f"{FIN}/lancamentos", json={
            "tipo": "PAGAR", "descricao": "DAS do mês", "categoria_id": impostos,
            "valor_centavos": 4000, "vencimento_em": _iso()})  # fmt: skip
        assert receita
        periodo = {"inicio": _iso(), "fim": _iso()}

        sem = (await c.get(f"{FIN}/dre", params=periodo)).json()
        assert sem["deducoes"] == 4000  # sem alíquota: usa a guia lançada

        config = await c.put(f"{FIN}/configuracoes", json={"aliquota_imposto_estimada_bp": 600})
        assert config.status_code == 200
        com = (await c.get(f"{FIN}/dre", params=periodo)).json()
        assert com["deducoes"] == 6000  # 6% de R$ 1.000,00
        assert com["impostos_lancados_fora_da_dre"] == 4000
        assert com["detalhes"]["DEDUCOES"] == [
            {"categoria": "Impostos estimados (6,00%)", "valor_centavos": 6000}
        ]
        mensal = (await c.get(f"{FIN}/dre/mensal", params={"ano": hoje_local().year})).json()
        assert len(mensal) == 12
        assert mensal[hoje_local().month - 1]["receita_bruta"] == 100000


class TestCadastrosEAvisos:
    async def test_categorias_e_fornecedores(self, admin_logado: AdminTeste) -> None:
        c = admin_logado.cliente
        venda = await _categoria(c, "Venda de produtos")
        bloqueada = await c.put(f"{FIN}/categorias/{venda}", json={
            "nome": "Vendas", "tipo": "RECEITA", "grupo_dre": "RECEITA_BRUTA", "eh_ativo": False})  # fmt: skip
        assert bloqueada.json()["erro"]["codigo"] == "LANCAMENTO_NAO_PERMITIDO"
        incoerente = await c.post(f"{FIN}/categorias", json={
            "nome": "Software", "tipo": "DESPESA", "grupo_dre": "RECEITA_BRUTA"})  # fmt: skip
        assert incoerente.status_code == 422
        nova = await c.post(f"{FIN}/categorias", json={
            "nome": "Software", "tipo": "DESPESA", "grupo_dre": "DESPESAS_OPERACIONAIS"})  # fmt: skip
        assert nova.status_code == 201
        repetida = await c.post(f"{FIN}/categorias", json={
            "nome": "software", "tipo": "DESPESA", "grupo_dre": "DESPESAS_OPERACIONAIS"})  # fmt: skip
        assert repetida.status_code == 422

        invalido = await c.post(f"{FIN}/fornecedores",
                                json={"razao_social": "X Ltda", "cnpj_cpf": "123"})  # fmt: skip
        assert invalido.status_code == 422
        await c.post(
            f"{FIN}/fornecedores", json={"razao_social": "Pessoa", "cnpj_cpf": "529.982.247-25"}
        )
        duplicado = await c.post(f"{FIN}/fornecedores",
                                 json={"razao_social": "Outra", "cnpj_cpf": "52998224725"})  # fmt: skip
        assert duplicado.json()["erro"]["detalhes"][0]["campo"] == "cnpj_cpf"

    async def test_resumo_diario_em13_uma_vez_por_dia(
        self, admin_logado: AdminTeste, db: AsyncSession, config_teste: Configuracoes
    ) -> None:
        from app.modulos.notificacoes.fila import processar_fila  # noqa: PLC0415

        c = admin_logado.cliente
        aluguel = await _categoria(c, "Aluguel")
        await c.post(f"{FIN}/lancamentos", json={
            "tipo": "PAGAR", "descricao": "Aluguel", "categoria_id": aluguel,
            "valor_centavos": 250000, "vencimento_em": _iso(3)})  # fmt: skip
        cedo = datetime.combine(hoje_local(), datetime.min.time(), FUSO_BRASILIA).replace(hour=6)
        assert await tarefas.enviar_resumo_diario(db, cedo) is False  # antes das 7 h
        manha = cedo.replace(hour=8)
        assert await tarefas.enviar_resumo_diario(db, manha) is True
        assert await tarefas.enviar_resumo_diario(db, manha) is False  # já enviado hoje
        await processar_fila()
        assuntos = [e["assunto"] for e in ler_emails(config_teste, "admin@elicibelts.com.br")]
        assert assuntos == ["Contas a pagar: 1 conta(s), R$ 2.500,00"]

    async def test_somente_admin(self, cliente_pf: AsyncClient) -> None:
        assert (await cliente_pf.get(f"{FIN}/lancamentos")).status_code == 403
