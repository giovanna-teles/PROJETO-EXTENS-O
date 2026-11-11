"""Pedidos e pagamentos (RF-CLI-12/13, RF-ADM-08/09, RN-PED, RN-EST-04/05, RN-PAG)."""

import asyncio
import re
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.catalogo.modelos import Produto
from app.modulos.descontos.modelos import Cupom, UsoCupom
from app.modulos.estoque.modelos import MovimentacaoEstoque
from app.modulos.pedidos import servico
from app.modulos.pedidos.modelos import EventoWebhook, Pedido
from app.nucleo import banco
from app.nucleo.banco import agora_utc
from app.nucleo.config import Configuracoes
from testes.conftest import AdminTeste, dados_pf, extrair_token, ler_emails
from testes.fabricas import criar_produto, criar_tabela_frete, imagem_png

URL = "/api/v1/pedidos"
ADMIN = "/api/v1/admin/pedidos"
ENDERECO = {
    "destinatario": "Maria da Silva", "cep": "01310100", "logradouro": "Avenida Paulista",
    "numero": "1000", "bairro": "Bela Vista", "cidade": "São Paulo", "uf": "SP",
}  # fmt: skip
PAGAMENTO = {
    "pix_manual_ativo": True, "pix_chave": "financeiro@elicibelts.com.br",
    "pix_titular": "Elicibelts Ltda", "transferencia_ativa": True,
    "transferencia_instrucoes": "Banco 001, agência 1234, conta 56789-0",
    "pix_automatico_ativo": True, "desconto_pix_percentual": 5,
}  # fmt: skip


async def _preparar_cliente(c: AsyncClient, config: Configuracoes, email: str) -> int:
    """Confirma o e-mail e cadastra o endereço; devolve o ID do endereço."""
    token = extrair_token(ler_emails(config, email)[0])
    await c.post("/api/v1/auth/confirmar-email", json={"token": token})
    resposta = await c.post("/api/v1/minha-conta/enderecos", json=ENDERECO)
    assert resposta.status_code == 201, resposta.text
    return int(resposta.json()["id"])


async def _escolhas(c: AsyncClient, endereco_id: int, forma: str = "PIX_MANUAL") -> dict[str, Any]:
    resumo = (await c.post("/api/v1/checkout/resumo", json={"endereco_id": endereco_id})).json()
    return {
        "endereco_id": endereco_id,
        "opcao_frete": resumo["opcoes_frete"][0]["codigo"],
        "forma_pagamento": forma,
    }


@pytest.fixture
async def loja(db: AsyncSession, admin_logado: AdminTeste) -> AdminTeste:
    """Tabela de frete e formas de pagamento configuradas."""
    await criar_tabela_frete(db)
    resposta = await admin_logado.cliente.put(
        "/api/v1/admin/configuracoes/pagamento", json=PAGAMENTO
    )
    assert resposta.status_code == 200, resposta.text
    return admin_logado


@pytest.fixture
async def compra(
    loja: AdminTeste, cliente_pf: AsyncClient, db: AsyncSession, config_teste: Configuracoes
) -> dict[str, Any]:
    """Cliente com e-mail confirmado, endereço e 2 unidades de um produto no carrinho."""
    produto = await criar_produto(db, estoque=5, preco_venda_centavos=10000, peso_gramas=300)
    endereco_id = await _preparar_cliente(cliente_pf, config_teste, "maria@exemplo.com.br")
    await cliente_pf.put(f"/api/v1/carrinho/itens/{produto.id}", json={"quantidade": 2})
    return {"produto": produto, "escolhas": await _escolhas(cliente_pf, endereco_id)}


async def _estoque(db: AsyncSession, produto_id: int) -> tuple[int, int]:
    produto = await db.get(Produto, produto_id, populate_existing=True)
    assert produto
    return produto.estoque_fisico, produto.estoque_reservado


async def _finalizar(c: AsyncClient, escolhas: dict[str, Any]) -> dict[str, Any]:
    resposta = await c.post(URL, json=escolhas)
    assert resposta.status_code == 201, resposta.text
    return dict(resposta.json())


class TestCriarPedido:
    async def test_cria_reserva_estoque_e_esvazia_carrinho(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession
    ) -> None:
        pedido = await _finalizar(cliente_pf, compra["escolhas"])

        assert re.fullmatch(r"ELC-\d{4}-000001", pedido["numero"])  # RN-PED-07
        assert pedido["status"] == "AGUARDANDO_PAGAMENTO"
        # 2 × R$ 100 = R$ 200; Pix 5% = R$ 10; frete SP R$ 15
        assert pedido["subtotal_centavos"] == 20000
        assert pedido["desconto_pagamento_centavos"] == 1000
        assert pedido["frete_centavos"] == 1500
        assert pedido["total_centavos"] == 20500
        assert pedido["pagamento"]["instrucoes"]["pix_chave"] == "financeiro@elicibelts.com.br"
        assert pedido["pode_cancelar"]
        assert pedido["pode_enviar_comprovante"]
        assert [h["status_novo"] for h in pedido["historico"]] == ["AGUARDANDO_PAGAMENTO"]
        assert pedido["entrega"]["cidade"] == "São Paulo"

        # RN-EST-04: reservado (não baixado)
        assert await _estoque(db, compra["produto"].id) == (5, 2)
        carrinho = (await cliente_pf.get("/api/v1/carrinho")).json()
        assert carrinho["quantidade_total"] == 0

        # Prazo do Pix: 30 minutos (padrão — P-03)
        detalhe = await db.scalar(select(Pedido).where(Pedido.numero == pedido["numero"]))
        assert detalhe
        assert detalhe.expira_em
        restante = detalhe.expira_em - agora_utc()
        assert timedelta(minutes=29) < restante <= timedelta(minutes=30)
        assert detalhe.cliente_documento == "52998224725"  # snapshot do cliente

    async def test_snapshot_nao_muda_com_o_cadastro(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession
    ) -> None:
        """RN-PRO-04: mudar preço/nome do produto depois não altera o pedido."""
        nome_original = compra["produto"].nome
        pedido = await _finalizar(cliente_pf, compra["escolhas"])
        await db.execute(
            update(Produto)
            .where(Produto.id == compra["produto"].id)
            .values(nome="Outro nome", preco_venda_centavos=1)
        )
        await db.commit()
        detalhe = (await cliente_pf.get(f"{URL}/{pedido['numero']}")).json()
        assert detalhe["itens"][0]["nome"] == nome_original
        assert detalhe["itens"][0]["preco_unitario_centavos"] == 10000

    async def test_idempotencia_evita_pedido_duplicado(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession
    ) -> None:
        escolhas = {**compra["escolhas"], "chave_idempotencia": "clique-unico-123"}
        primeiro = await _finalizar(cliente_pf, escolhas)
        segundo = await _finalizar(cliente_pf, escolhas)
        assert primeiro["numero"] == segundo["numero"]
        assert await db.scalar(select(func.count(Pedido.id))) == 1

    async def test_nao_aceita_totais_enviados_pelo_front(
        self, cliente_pf: AsyncClient, compra: dict[str, Any]
    ) -> None:
        """Doc 06: o servidor nunca confia em preço/total vindo do navegador."""
        resposta = await cliente_pf.post(URL, json={**compra["escolhas"], "total_centavos": 1})
        assert resposta.status_code == 422

    async def test_pendencias_impedem_finalizar(
        self, cliente_pf: AsyncClient, compra: dict[str, Any]
    ) -> None:
        resposta = await cliente_pf.post(
            URL, json={**compra["escolhas"], "forma_pagamento": "BOLETO"}
        )
        assert resposta.status_code == 422
        assert resposta.json()["erro"]["codigo"] == "PEDIDO_NAO_FINALIZAVEL"

        resposta = await cliente_pf.post(
            URL, json={**compra["escolhas"], "opcao_frete": "inexistente"}
        )
        assert "forma de entrega" in resposta.json()["erro"]["mensagem"]

    async def test_carrinho_vazio_nao_finaliza(
        self, cliente_pf: AsyncClient, compra: dict[str, Any]
    ) -> None:
        await _finalizar(cliente_pf, compra["escolhas"])
        resposta = await cliente_pf.post(URL, json=compra["escolhas"])
        assert resposta.status_code == 422
        assert "vazio" in resposta.json()["erro"]["mensagem"]

    async def test_disputa_pela_ultima_unidade(
        self, loja: AdminTeste, db: AsyncSession, novo_cliente: Any, config_teste: Configuracoes
    ) -> None:
        """RN-EST-04/06: dois clientes finalizam ao mesmo tempo a última unidade — só um leva."""
        produto = await criar_produto(db, estoque=1, peso_gramas=300)
        clientes, escolhas = [], []
        for indice, cpf in enumerate(["11144477735", "39053344705"]):
            c = novo_cliente()
            email = f"cliente{indice}@exemplo.com.br"
            await c.post("/api/v1/auth/cadastro", json=dados_pf(email=email, cpf=cpf))
            c.headers["X-CSRF-Token"] = c.cookies.get("elicibelts_csrf") or ""
            endereco_id = await _preparar_cliente(c, config_teste, email)
            await c.put(f"/api/v1/carrinho/itens/{produto.id}", json={"quantidade": 1})
            clientes.append(c)
            escolhas.append(await _escolhas(c, endereco_id))

        respostas = await asyncio.gather(
            *(c.post(URL, json=e) for c, e in zip(clientes, escolhas, strict=True))
        )
        assert sorted(r.status_code for r in respostas) == [201, 422]
        assert await _estoque(db, produto.id) == (1, 1)
        assert await db.scalar(select(func.count(Pedido.id))) == 1
        for c in clientes:
            await c.aclose()

    async def test_numeracao_sequencial(self, db: AsyncSession) -> None:
        numeros = [await servico.proximo_numero(db) for _ in range(3)]
        assert [n[-6:] for n in numeros] == ["000001", "000002", "000003"]

    async def test_uso_do_cupom_fica_ligado_ao_pedido(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession
    ) -> None:
        db.add(Cupom(codigo="DEZ", descricao="10%", tipo="PERCENTUAL", valor=10, eh_ativo=True))
        await db.commit()
        assert (await cliente_pf.post("/api/v1/carrinho/cupom", json={"codigo": "DEZ"})).is_success
        pedido = await _finalizar(cliente_pf, compra["escolhas"])
        assert pedido["cupom_codigo"] == "DEZ"
        assert pedido["desconto_cupom_centavos"] == 2000
        uso = await db.scalar(select(UsoCupom))
        assert uso
        assert uso.pedido_id is not None


class TestConsultaECancelamento:
    async def test_lista_e_detalhe_somente_do_dono(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], novo_cliente: Any
    ) -> None:
        pedido = await _finalizar(cliente_pf, compra["escolhas"])
        lista = (await cliente_pf.get(URL)).json()
        assert lista["total"] == 1
        assert lista["itens"][0]["quantidade_itens"] == 2

        async with novo_cliente() as outro:  # IDOR
            await outro.post(
                "/api/v1/auth/cadastro",
                json=dados_pf(email="outro@exemplo.com.br", cpf="11144477735"),
            )
            outro.headers["X-CSRF-Token"] = outro.cookies.get("elicibelts_csrf") or ""
            numero = pedido["numero"]
            assert (await outro.get(f"{URL}/{numero}")).status_code == 404
            assert (await outro.post(f"{URL}/{numero}/cancelar")).status_code == 404
            arquivo = {"arquivo": ("c.png", imagem_png(), "image/png")}
            assert (
                await outro.post(f"{URL}/{numero}/comprovante", files=arquivo)
            ).status_code == 404
            assert (await outro.get(URL)).json()["total"] == 0

    async def test_cliente_cancela_e_estoque_volta(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession
    ) -> None:
        pedido = await _finalizar(cliente_pf, compra["escolhas"])
        cancelado = (await cliente_pf.post(f"{URL}/{pedido['numero']}/cancelar")).json()
        assert cancelado["status"] == "CANCELADO"
        assert cancelado["pagamento"]["status"] == "CANCELADO"
        assert cancelado["pode_cancelar"] is False
        assert await _estoque(db, compra["produto"].id) == (5, 0)  # RN-EST-05

        de_novo = await cliente_pf.post(f"{URL}/{pedido['numero']}/cancelar")
        assert de_novo.status_code == 422

    async def test_sem_login_nao_acessa(self, cliente: AsyncClient) -> None:
        assert (await cliente.get(URL)).status_code == 401


class TestComprovante:
    async def test_envio_coloca_em_analise_e_suspende_expiracao(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession,
        config_teste: Configuracoes,
    ) -> None:  # fmt: skip
        pedido = await _finalizar(cliente_pf, compra["escolhas"])
        numero = pedido["numero"]
        arquivo = {"arquivo": ("comprovante.png", imagem_png(), "image/png")}
        resposta = await cliente_pf.post(f"{URL}/{numero}/comprovante", files=arquivo)
        assert resposta.status_code == 200, resposta.text
        dados = resposta.json()
        assert dados["pagamento"]["status"] == "EM_ANALISE"
        assert dados["pagamento"]["comprovante_enviado"] is True
        assert "Comprovante" in dados["historico"][-1]["observacao"]
        assert len(list(config_teste.pasta_comprovantes.iterdir())) == 1

        # Mesmo vencido, não expira: aguarda a conferência do admin.
        await db.execute(update(Pedido).values(expira_em=agora_utc() - timedelta(minutes=1)))
        await db.commit()
        assert await servico.expirar_pedidos(db) == 0

    async def test_rejeita_arquivo_que_nao_e_imagem_nem_pdf(
        self, cliente_pf: AsyncClient, compra: dict[str, Any]
    ) -> None:
        pedido = await _finalizar(cliente_pf, compra["escolhas"])
        falso = {"arquivo": ("comprovante.png", b"<script>alert(1)</script>", "image/png")}
        resposta = await cliente_pf.post(f"{URL}/{pedido['numero']}/comprovante", files=falso)
        assert resposta.status_code == 422

        pdf = {"arquivo": ("c.pdf", b"%PDF-1.4\n%fake\n", "application/pdf")}
        resposta = await cliente_pf.post(f"{URL}/{pedido['numero']}/comprovante", files=pdf)
        assert resposta.status_code == 200

    async def test_limite_de_tamanho(self, cliente_pf: AsyncClient, compra: dict[str, Any]) -> None:
        pedido = await _finalizar(cliente_pf, compra["escolhas"])
        grande = {"arquivo": ("c.pdf", b"%PDF-" + b"0" * (5 * 1024 * 1024), "application/pdf")}
        resposta = await cliente_pf.post(f"{URL}/{pedido['numero']}/comprovante", files=grande)
        assert resposta.status_code == 422
        assert "5 MB" in resposta.json()["erro"]["mensagem"]


class TestAdministracao:
    async def test_confirma_pagamento_baixa_estoque(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste, db: AsyncSession
    ) -> None:
        pedido = await _finalizar(cliente_pf, compra["escolhas"])
        arquivo = {"arquivo": ("comprovante.png", imagem_png(), "image/png")}
        await cliente_pf.post(f"{URL}/{pedido['numero']}/comprovante", files=arquivo)

        em_analise = (await loja.cliente.get(ADMIN, params={"pagamento_em_analise": True})).json()
        assert em_analise["total"] == 1
        pedido_id = em_analise["itens"][0]["id"]

        baixado = await loja.cliente.get(f"{ADMIN}/{pedido_id}/comprovante")
        assert baixado.status_code == 200
        assert baixado.headers["cache-control"] == "no-store"
        assert baixado.content == imagem_png()

        resposta = await loja.cliente.post(
            f"{ADMIN}/{pedido_id}/confirmar-pagamento", json={"observacao": "Conferido no extrato"}
        )
        assert resposta.status_code == 200, resposta.text
        dados = resposta.json()
        assert dados["status"] == "PAGO"
        assert dados["pagamento"]["status"] == "APROVADO"
        assert dados["proximos_status"] == ["CANCELADO", "EM_SEPARACAO"]
        assert dados["cliente"]["documento"] == "52998224725"
        assert await _estoque(db, compra["produto"].id) == (3, 0)  # SAIDA definitiva

        tipos = list(
            await db.scalars(select(MovimentacaoEstoque.tipo).order_by(MovimentacaoEstoque.id))
        )
        assert tipos[-1] == "SAIDA"

        de_novo = await loja.cliente.post(f"{ADMIN}/{pedido_id}/confirmar-pagamento", json={})
        assert de_novo.status_code == 422
        assert de_novo.json()["erro"]["codigo"] == "TRANSICAO_INVALIDA"

        separacao = await loja.cliente.post(
            f"{ADMIN}/{pedido_id}/status", json={"status": "EM_SEPARACAO"}
        )
        assert separacao.json()["status"] == "EM_SEPARACAO"
        historico = [h["status_novo"] for h in separacao.json()["historico"]]
        assert historico == ["AGUARDANDO_PAGAMENTO", "AGUARDANDO_PAGAMENTO", "PAGO", "EM_SEPARACAO"]

        # Pago: cancelamento com estorno fica para a Etapa 6.
        cancelar = await loja.cliente.post(
            f"{ADMIN}/{pedido_id}/status", json={"status": "CANCELADO"}
        )
        assert cancelar.status_code == 422

    async def test_admin_cancela_pedido_nao_pago(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste, db: AsyncSession
    ) -> None:
        pedido = await _finalizar(cliente_pf, compra["escolhas"])
        lista = (await loja.cliente.get(ADMIN, params={"busca": pedido["numero"]})).json()
        pedido_id = lista["itens"][0]["id"]
        resposta = await loja.cliente.post(
            f"{ADMIN}/{pedido_id}/status",
            json={"status": "CANCELADO", "observacao": "Cliente pediu por telefone"},
        )
        assert resposta.json()["status"] == "CANCELADO"
        assert resposta.json()["motivo_cancelamento"] == "Cliente pediu por telefone"
        assert await _estoque(db, compra["produto"].id) == (5, 0)

        enviado = await loja.cliente.post(f"{ADMIN}/{pedido_id}/status", json={"status": "ENVIADO"})
        assert enviado.status_code == 422

    async def test_observacao_interna_e_filtros(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste
    ) -> None:
        pedido = await _finalizar(cliente_pf, compra["escolhas"])
        lista = (await loja.cliente.get(ADMIN, params={"status": "AGUARDANDO_PAGAMENTO"})).json()
        assert lista["total"] == 1
        assert lista["itens"][0]["cliente_nome"] == "Maria da Silva"
        assert (await loja.cliente.get(ADMIN, params={"status": "PAGO"})).json()["total"] == 0
        assert (await loja.cliente.get(ADMIN, params={"busca": "ninguem"})).json()["total"] == 0

        pedido_id = lista["itens"][0]["id"]
        resposta = await loja.cliente.put(
            f"{ADMIN}/{pedido_id}/observacao", json={"texto": "Ligar antes de enviar"}
        )
        assert resposta.json()["observacao_interna"] == "Ligar antes de enviar"
        # O cliente nunca vê a observação interna.
        assert (
            "observacao_interna" not in (await cliente_pf.get(f"{URL}/{pedido['numero']}")).json()
        )

    async def test_cliente_nao_acessa_admin(self, cliente_pf: AsyncClient) -> None:
        assert (await cliente_pf.get(ADMIN)).status_code == 403

    async def test_comprovante_inexistente(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste
    ) -> None:
        await _finalizar(cliente_pf, compra["escolhas"])
        pedido_id = (await loja.cliente.get(ADMIN)).json()["itens"][0]["id"]
        assert (await loja.cliente.get(f"{ADMIN}/{pedido_id}/comprovante")).status_code == 404
        assert (await loja.cliente.get(f"{ADMIN}/999")).status_code == 404


class TestExpiracao:
    async def test_expira_e_libera_reserva_uma_unica_vez(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession
    ) -> None:
        pedido = await _finalizar(cliente_pf, compra["escolhas"])
        assert await servico.expirar_pedidos(db) == 0  # ainda no prazo

        await db.execute(update(Pedido).values(expira_em=agora_utc() - timedelta(seconds=1)))
        await db.commit()
        assert await servico.expirar_pedidos(db) == 1
        assert await servico.expirar_pedidos(db) == 0

        detalhe = (await cliente_pf.get(f"{URL}/{pedido['numero']}")).json()
        assert detalhe["status"] == "CANCELADO"
        assert detalhe["motivo_cancelamento"] == "Prazo de pagamento expirado."
        assert await _estoque(db, compra["produto"].id) == (5, 0)

    async def test_tarefa_em_segundo_plano(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession
    ) -> None:
        from app.modulos.pedidos import tarefas  # noqa: PLC0415

        await _finalizar(cliente_pf, compra["escolhas"])
        await db.execute(update(Pedido).values(expira_em=agora_utc() - timedelta(seconds=1)))
        await db.commit()
        async with tarefas.tarefas_em_segundo_plano(3600):
            for _ in range(50):
                await asyncio.sleep(0.05)
                async with banco.obter_fabrica_sessoes()() as outra:
                    if await outra.scalar(select(Pedido.status)) == "CANCELADO":
                        break
        async with banco.obter_fabrica_sessoes()() as outra:
            assert await outra.scalar(select(Pedido.status)) == "CANCELADO"


class TestGateway:
    async def _pedido_pix(self, cliente_pf: AsyncClient, compra: dict[str, Any]) -> dict[str, Any]:
        escolhas = {**compra["escolhas"], "forma_pagamento": "PIX"}
        pedido = await _finalizar(cliente_pf, escolhas)
        assert "SIMULADO" in pedido["pagamento"]["instrucoes"]["pix_copia_e_cola"]
        assert pedido["pode_enviar_comprovante"] is False
        return pedido

    async def test_webhook_assinado_confirma_uma_unica_vez(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession,
        cliente: AsyncClient,
    ) -> None:  # fmt: skip
        pedido = await self._pedido_pix(cliente_pf, compra)
        modelo = await db.scalar(select(Pedido).where(Pedido.numero == pedido["numero"]))
        assert modelo
        detalhe = await servico.obter_pedido_admin(db, modelo.id)
        id_externo = detalhe.pagamentos[0].id_externo
        assert id_externo
        corpo = servico.montar_aviso_simulado(id_externo, "APROVADO")
        url = "/api/v1/webhooks/pagamentos/simulado"

        falsa = await cliente.post(url, content=corpo, headers={"X-Assinatura": "0" * 64})
        assert falsa.status_code == 401
        sem = await cliente.post(url, content=corpo)
        assert sem.status_code == 401

        assinatura = servico.assinar(corpo, "segredo-de-teste-webhook")
        ok = await cliente.post(url, content=corpo, headers={"X-Assinatura": assinatura})
        assert ok.json() == {"resultado": "processado"}
        repetido = await cliente.post(url, content=corpo, headers={"X-Assinatura": assinatura})
        assert repetido.json() == {"resultado": "duplicado"}  # RN-PAG-05

        detalhe_cliente = (await cliente_pf.get(f"{URL}/{pedido['numero']}")).json()
        assert detalhe_cliente["status"] == "PAGO"
        assert await _estoque(db, compra["produto"].id) == (3, 0)
        assert await db.scalar(select(func.count(EventoWebhook.id))) == 1

    async def test_webhook_malformado_e_desconhecido(self, cliente: AsyncClient) -> None:
        url = "/api/v1/webhooks/pagamentos/simulado"
        corpo = b"nao-e-json"
        assinatura = servico.assinar(corpo, "segredo-de-teste-webhook")
        resposta = await cliente.post(url, content=corpo, headers={"X-Assinatura": assinatura})
        assert resposta.status_code == 422

        corpo = servico.montar_aviso_simulado("sim_inexistente", "APROVADO")
        assinatura = servico.assinar(corpo, "segredo-de-teste-webhook")
        resposta = await cliente.post(url, content=corpo, headers={"X-Assinatura": assinatura})
        assert resposta.json() == {"resultado": "ignorado"}

    async def test_admin_simula_aprovacao_e_recusa(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste
    ) -> None:
        await self._pedido_pix(cliente_pf, compra)
        pedido_id = (await loja.cliente.get(ADMIN)).json()["itens"][0]["id"]
        recusado = await loja.cliente.post(
            f"{ADMIN}/{pedido_id}/simular-pagamento", json={"status": "RECUSADO"}
        )
        assert recusado.json()["pagamento"]["status"] == "RECUSADO"
        assert recusado.json()["status"] == "AGUARDANDO_PAGAMENTO"
        aprovado = await loja.cliente.post(f"{ADMIN}/{pedido_id}/simular-pagamento", json={})
        assert aprovado.json()["status"] == "PAGO"

    async def test_simulacao_recusada_para_pagamento_manual(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], loja: AdminTeste
    ) -> None:
        await _finalizar(cliente_pf, compra["escolhas"])
        pedido_id = (await loja.cliente.get(ADMIN)).json()["itens"][0]["id"]
        resposta = await loja.cliente.post(f"{ADMIN}/{pedido_id}/simular-pagamento", json={})
        assert resposta.status_code == 422


class TestConfiguracoesPagamento:
    async def test_exige_dados_da_forma_habilitada(self, admin_logado: AdminTeste) -> None:
        url = "/api/v1/admin/configuracoes/pagamento"
        inicial = (await admin_logado.cliente.get(url)).json()
        assert inicial["pix_manual_ativo"] is False
        assert inicial["gateway_disponivel"] is True  # gateway simulado nos testes

        resposta = await admin_logado.cliente.put(
            url, json={"pix_manual_ativo": True, "transferencia_ativa": True}
        )
        assert resposta.status_code == 422
        campos = {d["campo"] for d in resposta.json()["erro"]["detalhes"]}
        assert campos == {"pix_chave", "transferencia_instrucoes"}

    async def test_transferencia_usa_prazo_em_horas(
        self, cliente_pf: AsyncClient, compra: dict[str, Any], db: AsyncSession
    ) -> None:
        escolhas = {**compra["escolhas"], "forma_pagamento": "TRANSFERENCIA"}
        pedido = await _finalizar(cliente_pf, escolhas)
        assert pedido["desconto_pagamento_centavos"] == 0
        assert "Banco 001" in pedido["pagamento"]["instrucoes"]["transferencia"]
        modelo = await db.scalar(select(Pedido).where(Pedido.numero == pedido["numero"]))
        assert modelo
        assert modelo.expira_em
        assert modelo.expira_em - agora_utc() > timedelta(hours=71)
