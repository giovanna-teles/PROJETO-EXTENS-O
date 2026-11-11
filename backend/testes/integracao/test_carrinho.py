"""Carrinho, cupom, frete e checkout (RF-CLI-08..11, RN-DES, RN-EST-01/06, RN-CLI-04)."""

import asyncio
from datetime import timedelta
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.carrinho import servico
from app.modulos.carrinho.modelos import Carrinho
from app.modulos.descontos.modelos import Cupom, FaixaDescontoQuantidade, UsoCupom
from app.modulos.estoque.modelos import TipoMovimentacao
from app.modulos.estoque.servico import movimentar
from app.modulos.usuarios.modelos import Usuario
from app.nucleo import banco
from app.nucleo.banco import agora_utc
from app.nucleo.config import Configuracoes
from testes.conftest import AdminTeste, extrair_token, ler_emails
from testes.fabricas import criar_produto, criar_tabela_frete

URL = "/api/v1/carrinho"
ENDERECO = {
    "destinatario": "Maria da Silva", "cep": "01310100", "logradouro": "Avenida Paulista",
    "numero": "1000", "bairro": "Bela Vista", "cidade": "São Paulo", "uf": "SP",
}  # fmt: skip


async def _confirmar_email(cliente: AsyncClient, config: Configuracoes) -> None:
    token = extrair_token(ler_emails(config, "maria@exemplo.com.br")[0])
    await cliente.post("/api/v1/auth/confirmar-email", json={"token": token})


class TestCarrinho:
    async def test_adicionar_alterar_remover_limitado_ao_estoque(
        self, cliente_pf: AsyncClient, db: AsyncSession
    ) -> None:
        produto = await criar_produto(db, estoque=5, preco_venda_centavos=2500)

        resumo = (await cliente_pf.put(f"{URL}/itens/{produto.id}", json={"quantidade": 2})).json()
        assert resumo["quantidade_total"] == 2
        assert resumo["subtotal_centavos"] == 5000
        assert resumo["itens"][0]["nome"] == produto.nome

        demais = await cliente_pf.put(f"{URL}/itens/{produto.id}", json={"quantidade": 6})
        assert demais.status_code == 422
        assert "Só há 5" in demais.json()["erro"]["mensagem"]  # RF-CLI-09 / RN-EST-01

        removido = (await cliente_pf.delete(f"{URL}/itens/{produto.id}")).json()
        assert removido["itens"] == []

    async def test_preco_vem_sempre_do_servidor(
        self, cliente_pf: AsyncClient, db: AsyncSession
    ) -> None:
        """T-SEG-03: campos extras como preço são recusados; o total é recalculado."""
        produto = await criar_produto(db, estoque=5, preco_venda_centavos=2500)
        adulterado = await cliente_pf.put(
            f"{URL}/itens/{produto.id}", json={"quantidade": 1, "preco_centavos": 1}
        )
        assert adulterado.status_code == 422

    async def test_produto_esgotado_ou_inativo(
        self, cliente_pf: AsyncClient, db: AsyncSession
    ) -> None:
        esgotado = await criar_produto(db, estoque=0)
        inativo = await criar_produto(db, estoque=3, eh_ativo=False)
        resposta = await cliente_pf.put(f"{URL}/itens/{esgotado.id}", json={"quantidade": 1})
        assert resposta.json()["erro"]["mensagem"] == "Produto esgotado no momento."
        assert (
            await cliente_pf.put(f"{URL}/itens/{inativo.id}", json={"quantidade": 1})
        ).status_code == 404

    async def test_ajuste_quando_estoque_cai_depois(
        self, cliente_pf: AsyncClient, db: AsyncSession
    ) -> None:
        produto = await criar_produto(db, estoque=5)
        await cliente_pf.put(f"{URL}/itens/{produto.id}", json={"quantidade": 4})
        await movimentar(db, produto.id, TipoMovimentacao.PERDA, 3, motivo="Avaria")
        await db.commit()
        resumo = (await cliente_pf.get(URL)).json()
        item = resumo["itens"][0]
        assert (item["quantidade_solicitada"], item["quantidade"]) == (4, 2)
        assert "ajustada" in item["aviso"]
        assert resumo["possui_ajustes"] is True

    async def test_desconto_por_quantidade_e_promocao(
        self, cliente_pf: AsyncClient, db: AsyncSession
    ) -> None:
        produto = await criar_produto(
            db, estoque=50, preco_venda_centavos=1000, preco_promocional_centavos=800
        )
        db.add(
            FaixaDescontoQuantidade(
                produto_id=produto.id, quantidade_minima=10, percentual_desconto=10
            )
        )
        await db.commit()
        resumo = (await cliente_pf.put(f"{URL}/itens/{produto.id}", json={"quantidade": 10})).json()
        item = resumo["itens"][0]
        assert item["preco_unitario_centavos"] == 800  # promoção vigente
        assert item["percentual_desconto_quantidade"] == 10
        assert item["preco_final_unitario_centavos"] == 720
        assert resumo["subtotal_centavos"] == 7200
        assert resumo["desconto_quantidade_centavos"] == 800

    async def test_mesclar_carrinho_do_visitante(
        self, cliente_pf: AsyncClient, db: AsyncSession
    ) -> None:
        a = await criar_produto(db, estoque=3)
        b = await criar_produto(db, estoque=10)
        inexistente = 9999
        await cliente_pf.put(f"{URL}/itens/{a.id}", json={"quantidade": 2})
        resumo = (
            await cliente_pf.post(
                f"{URL}/mesclar",
                json={"itens": [
                    {"produto_id": a.id, "quantidade": 5},
                    {"produto_id": b.id, "quantidade": 1},
                    {"produto_id": inexistente, "quantidade": 1},
                ]},
            )
        ).json()  # fmt: skip
        quantidades = {i["produto_id"]: i["quantidade"] for i in resumo["itens"]}
        assert quantidades == {a.id: 3, b.id: 1}  # soma limitada ao estoque

    async def test_simular_para_visitante(self, cliente: AsyncClient, db: AsyncSession) -> None:
        produto = await criar_produto(db, estoque=2, preco_venda_centavos=1000)
        resumo = (
            await cliente.post(
                f"{URL}/simular", json={"itens": [{"produto_id": produto.id, "quantidade": 3}]}
            )
        ).json()
        assert resumo["itens"][0]["quantidade"] == 2
        assert resumo["subtotal_centavos"] == 2000

    async def test_requisicoes_simultaneas_nao_duplicam_o_carrinho(
        self, cliente_pf: AsyncClient, db: AsyncSession
    ) -> None:
        """Logo após o login, a junção do carrinho e o checkout chegam juntos (bug encontrado no E2E)."""
        usuario = await db.scalar(select(Usuario).where(Usuario.perfil == "CLIENTE"))
        assert usuario is not None

        async def abrir() -> int:
            async with banco.obter_fabrica_sessoes()() as sessao:
                resumo = await servico.obter_resumo(
                    sessao, await sessao.get_one(Usuario, usuario.id)
                )
                return resumo.quantidade_total

        assert await asyncio.gather(*(abrir() for _ in range(5))) == [0] * 5
        assert len(list(await db.scalars(select(Carrinho)))) == 1

    async def test_exige_login_e_csrf(self, cliente: AsyncClient, cliente_pf: AsyncClient) -> None:
        assert (await cliente.get(URL)).status_code == 401
        del cliente_pf.headers["X-CSRF-Token"]
        assert (await cliente_pf.put(f"{URL}/itens/1", json={"quantidade": 1})).status_code == 403


class TestCupom:
    async def _cupom(self, db: AsyncSession, **campos: Any) -> Cupom:
        dados: dict[str, Any] = {"codigo": "DESCONTO10", "tipo": "PERCENTUAL", "valor": 10}
        dados.update(campos)
        cupom = Cupom(**dados)
        db.add(cupom)
        await db.commit()
        return cupom

    async def test_aplicar_e_remover(self, cliente_pf: AsyncClient, db: AsyncSession) -> None:
        produto = await criar_produto(db, estoque=5, preco_venda_centavos=10000)
        await self._cupom(db)
        await cliente_pf.put(f"{URL}/itens/{produto.id}", json={"quantidade": 1})
        resumo = (await cliente_pf.post(f"{URL}/cupom", json={"codigo": "desconto10"})).json()
        assert resumo["cupom"] == {
            "codigo": "DESCONTO10", "descricao": "10% de desconto", "desconto_centavos": 1000,
        }  # fmt: skip
        assert resumo["valor_produtos_centavos"] == 9000
        assert (await cliente_pf.delete(f"{URL}/cupom")).json()["cupom"] is None

    @pytest.mark.parametrize(
        ("campos", "mensagem"),
        [
            ({"eh_ativo": False}, "Cupom inválido."),
            ({"valido_ate": agora_utc() - timedelta(days=1)}, "expirou"),
            ({"valido_de": agora_utc() + timedelta(days=1)}, "ainda não está valendo"),
            ({"valor_minimo_pedido_centavos": 999999}, "mínimo"),
            ({"escopo": "PRODUTOS", "ids_escopo": [987654]}, "não vale"),
            ({"limite_usos_total": 1}, "esgotou"),
            ({"limite_usos_por_cliente": 1}, "número máximo"),
        ],
    )
    async def test_cupons_recusados(
        self, cliente_pf: AsyncClient, db: AsyncSession, campos: dict[str, Any], mensagem: str
    ) -> None:
        """T-DES-02."""
        produto = await criar_produto(db, estoque=5, preco_venda_centavos=10000)
        cupom = await self._cupom(db, **campos)
        usuario = await db.scalar(select(Usuario).where(Usuario.perfil == "CLIENTE"))
        assert usuario is not None
        if "limite_usos_total" in campos or "limite_usos_por_cliente" in campos:
            db.add(UsoCupom(cupom_id=cupom.id, usuario_id=usuario.id))
            await db.commit()
        await cliente_pf.put(f"{URL}/itens/{produto.id}", json={"quantidade": 1})
        resposta = await cliente_pf.post(f"{URL}/cupom", json={"codigo": "DESCONTO10"})
        assert resposta.status_code == 422
        assert mensagem in resposta.json()["erro"]["mensagem"]

    async def test_inexistente(self, cliente_pf: AsyncClient) -> None:
        resposta = await cliente_pf.post(f"{URL}/cupom", json={"codigo": "NAOEXISTE"})
        assert resposta.json()["erro"]["codigo"] == "CUPOM_INVALIDO"


class TestFrete:
    async def test_cotacao_pela_tabela_com_frete_gratis(
        self, cliente: AsyncClient, db: AsyncSession, admin_logado: AdminTeste
    ) -> None:
        await criar_tabela_frete(db)
        produto = await criar_produto(db, estoque=5, preco_venda_centavos=20000, peso_gramas=400)
        corpo = {"cep": "20040-002", "itens": [{"produto_id": produto.id, "quantidade": 2}]}

        opcoes = (await cliente.post("/api/v1/frete/cotar", json=corpo)).json()
        assert [(o["servico"], o["preco_centavos"]) for o in opcoes] == [
            ("Econômico", 2000), ("Expresso", 4000),
        ]  # fmt: skip

        await admin_logado.cliente.put(
            "/api/v1/admin/configuracoes/loja",
            json={"frete_gratis_ativo": True, "frete_gratis_valor_minimo_centavos": 30000},
        )
        opcoes = (await cliente.post("/api/v1/frete/cotar", json=corpo)).json()
        assert opcoes[0]["gratis"] is True
        assert opcoes[0]["preco_centavos"] == 0
        assert opcoes[0]["preco_original_centavos"] == 2000

    async def test_cep_inexistente_ou_sem_faixa(
        self, cliente: AsyncClient, db: AsyncSession
    ) -> None:
        produto = await criar_produto(db, estoque=5)
        corpo = {"cep": "99999999", "itens": [{"produto_id": produto.id, "quantidade": 1}]}
        assert (await cliente.post("/api/v1/frete/cotar", json=corpo)).status_code == 404
        corpo["cep"] = "01310100"
        sem_tabela = await cliente.post("/api/v1/frete/cotar", json=corpo)
        assert sem_tabela.json()["erro"]["codigo"] == "SEM_OPCAO_FRETE"
        vazio = await cliente.post("/api/v1/frete/cotar", json={"cep": "01310100", "itens": []})
        assert vazio.status_code == 422

    async def test_melhor_envio_com_queda_usa_a_tabela(
        self, cliente: AsyncClient, db: AsyncSession, admin_logado: AdminTeste,
        config_teste: Configuracoes, monkeypatch: pytest.MonkeyPatch,
    ) -> None:  # fmt: skip
        await criar_tabela_frete(db)
        produto = await criar_produto(db, estoque=5, peso_gramas=400)
        config_teste.melhor_envio_token = "token-teste"
        await admin_logado.cliente.put(
            "/api/v1/admin/configuracoes/loja",
            json={"provedor_frete": "melhor_envio", "cep_origem": "01310-100"},
        )

        def responder(requisicao: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=[{"id": 7, "name": "PAC", "price": "18.00",
                                              "delivery_time": 6, "company": {"name": "Correios"}}])  # fmt: skip

        original = httpx.AsyncClient
        monkeypatch.setattr(
            "app.integracoes.frete.melhor_envio.httpx.AsyncClient",
            lambda **_: original(transport=httpx.MockTransport(responder)),
        )
        corpo = {"cep": "20040002", "itens": [{"produto_id": produto.id, "quantidade": 1}]}
        opcoes = (await cliente.post("/api/v1/frete/cotar", json=corpo)).json()
        assert [(o["codigo"], o["transportadora"]) for o in opcoes] == [("me:7", "Correios")]

        monkeypatch.setattr(
            "app.integracoes.frete.melhor_envio.httpx.AsyncClient",
            lambda **_: original(transport=httpx.MockTransport(lambda _: httpx.Response(503))),
        )
        reserva = (await cliente.post("/api/v1/frete/cotar", json=corpo)).json()
        assert reserva[0]["codigo"].startswith("tabela:")


class TestCheckout:
    async def test_pendencias_e_resumo_final(
        self, cliente_pf: AsyncClient, db: AsyncSession, config_teste: Configuracoes,
        admin_logado: AdminTeste,
    ) -> None:  # fmt: skip
        await criar_tabela_frete(db)
        produto = await criar_produto(db, estoque=5, preco_venda_centavos=10000, peso_gramas=300)

        vazio = (await cliente_pf.post("/api/v1/checkout/resumo", json={})).json()
        assert vazio["pode_finalizar"] is False
        assert any("e-mail" in p for p in vazio["pendencias"])  # RN-CLI-04
        assert any("vazio" in p for p in vazio["pendencias"])
        assert any("endereço" in p for p in vazio["pendencias"])

        await _confirmar_email(cliente_pf, config_teste)
        await cliente_pf.post("/api/v1/minha-conta/enderecos", json=ENDERECO)
        await cliente_pf.put(f"{URL}/itens/{produto.id}", json={"quantidade": 1})

        await admin_logado.cliente.put(
            "/api/v1/admin/configuracoes/loja", json={"valor_minimo_pedido_centavos": 20000}
        )
        abaixo = (await cliente_pf.post("/api/v1/checkout/resumo", json={})).json()
        assert any("valor mínimo" in p for p in abaixo["pendencias"])  # RN-PED-08
        await admin_logado.cliente.put("/api/v1/admin/configuracoes/loja", json={})

        sem_pagamento = (await cliente_pf.post("/api/v1/checkout/resumo", json={})).json()
        assert (
            "Nenhuma forma de pagamento disponível no momento. Fale com a loja."
            in (sem_pagamento["pendencias"])
        )  # RN-PAG-01: nada habilitado pelo admin
        await admin_logado.cliente.put(
            "/api/v1/admin/configuracoes/pagamento",
            json={"pix_manual_ativo": True, "pix_chave": "loja@exemplo.com.br",
                  "pix_titular": "Elicibelts Ltda", "desconto_pix_percentual": 5},
        )  # fmt: skip

        sem_frete = (await cliente_pf.post("/api/v1/checkout/resumo", json={})).json()
        assert sem_frete["pendencias"] == [
            "Escolha a forma de entrega.",
            "Escolha a forma de pagamento.",
        ]
        assert sem_frete["endereco"]["cep"] == "01310100"
        assert [f["codigo"] for f in sem_frete["formas_pagamento"]] == ["PIX", "PIX_MANUAL"] or [
            f["codigo"] for f in sem_frete["formas_pagamento"]
        ] == ["PIX_MANUAL"]
        codigo = sem_frete["opcoes_frete"][0]["codigo"]

        pronto = (
            await cliente_pf.post(
                "/api/v1/checkout/resumo",
                json={"opcao_frete": codigo, "forma_pagamento": "PIX_MANUAL"},
            )
        ).json()
        assert pronto["pode_finalizar"] is True
        assert pronto["frete"]["preco_centavos"] == 1500  # faixa especial de SP
        # RN-DES-04: 5% de desconto Pix sobre os produtos (não sobre o frete)
        assert pronto["desconto_pagamento_centavos"] == 500
        assert pronto["total_centavos"] == 11000

    async def test_endereco_de_outro_cliente_e_ignorado(
        self, cliente_pf: AsyncClient, db: AsyncSession
    ) -> None:
        """IDOR: informar o ID de um endereço alheio não o seleciona."""
        resumo = (await cliente_pf.post("/api/v1/checkout/resumo", json={"endereco_id": 1})).json()
        assert resumo["endereco"] is None
