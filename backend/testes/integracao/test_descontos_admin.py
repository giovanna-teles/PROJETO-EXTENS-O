"""Administração de cupons, faixas por quantidade, configurações e tabela de frete."""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.descontos.modelos import Cupom, UsoCupom
from app.modulos.usuarios.modelos import Usuario
from testes.conftest import AdminTeste
from testes.fabricas import criar_categoria, criar_produto

URL = "/api/v1/admin"


class TestPermissoes:
    async def test_somente_admin(self, cliente_pf: AsyncClient) -> None:
        for url in (
            "/cupons",
            "/configuracoes/loja",
            "/frete/tabela",
            "/produtos/1/faixas-desconto",
        ):
            assert (await cliente_pf.get(f"{URL}{url}")).status_code == 403


class TestCupons:
    async def test_crud_e_escopos(self, admin_logado: AdminTeste, db: AsyncSession) -> None:
        api = admin_logado.cliente
        categoria = await criar_categoria(db)
        produto = await criar_produto(db, sku="ELC-A32")

        criado = await api.post(
            f"{URL}/cupons",
            json={"codigo": "bemvindo", "tipo": "PERCENTUAL", "valor": 10,
                  "escopo": "CATEGORIAS", "categoria_ids": [categoria.id]},
        )  # fmt: skip
        assert criado.status_code == 201, criado.text
        assert criado.json()["codigo"] == "BEMVINDO"
        assert criado.json()["categoria_ids"] == [categoria.id]

        duplicado = await api.post(
            f"{URL}/cupons", json={"codigo": "BEMVINDO", "tipo": "VALOR_FIXO", "valor": 500}
        )
        assert duplicado.json()["erro"]["codigo"] == "CUPOM_DUPLICADO"

        por_sku = await api.put(
            f"{URL}/cupons/{criado.json()['id']}",
            json={"codigo": "BEMVINDO", "tipo": "VALOR_FIXO", "valor": 1500,
                  "escopo": "PRODUTOS", "skus": ["elc-a32"]},
        )  # fmt: skip
        assert por_sku.json()["skus"] == ["ELC-A32"]

        sku_errado = await api.put(
            f"{URL}/cupons/{criado.json()['id']}",
            json={"codigo": "BEMVINDO", "tipo": "VALOR_FIXO", "valor": 1, "escopo": "PRODUTOS",
                  "skus": ["NAO-EXISTE"]},
        )  # fmt: skip
        assert "NAO-EXISTE" in sku_errado.json()["erro"]["detalhes"][0]["mensagem"]

        lista = (await api.get(f"{URL}/cupons")).json()
        assert lista[0]["usos_realizados"] == 0
        assert produto.sku == "ELC-A32"

    async def test_validacoes(self, admin_logado: AdminTeste) -> None:
        api = admin_logado.cliente
        for corpo in (
            {"codigo": "X", "tipo": "PERCENTUAL", "valor": 10},  # código curto
            {"codigo": "CEMUM", "tipo": "PERCENTUAL", "valor": 101},
            {"codigo": "CAT", "tipo": "PERCENTUAL", "valor": 5, "escopo": "CATEGORIAS"},
            {"codigo": "DATAS", "tipo": "PERCENTUAL", "valor": 5,
             "valido_de": "2026-12-10T00:00:00Z", "valido_ate": "2026-12-01T00:00:00Z"},
        ):  # fmt: skip
            assert (await api.post(f"{URL}/cupons", json=corpo)).status_code == 422, corpo

    async def test_cupom_usado_nao_pode_ser_excluido(
        self, admin_logado: AdminTeste, db: AsyncSession, cliente_pf: AsyncClient
    ) -> None:
        cupom = Cupom(codigo="USADO", tipo="PERCENTUAL", valor=5)
        livre = Cupom(codigo="LIVRE", tipo="PERCENTUAL", valor=5)
        db.add_all([cupom, livre])
        await db.flush()
        usuario = (await db.scalars(select(Usuario))).first()
        assert usuario is not None
        db.add(UsoCupom(cupom_id=cupom.id, usuario_id=usuario.id))
        await db.commit()
        api = admin_logado.cliente
        em_uso = await api.delete(f"{URL}/cupons/{cupom.id}")
        assert em_uso.json()["erro"]["codigo"] == "CUPOM_EM_USO"
        assert (await api.delete(f"{URL}/cupons/{livre.id}")).status_code == 204
        assert (await api.delete(f"{URL}/cupons/{livre.id}")).status_code == 404


class TestFaixas:
    async def test_substituir_e_exibir_na_loja(
        self, admin_logado: AdminTeste, db: AsyncSession, cliente: AsyncClient
    ) -> None:
        produto = await criar_produto(db, estoque=5)
        url = f"{URL}/produtos/{produto.id}/faixas-desconto"
        salvas = await admin_logado.cliente.put(
            url, json={"faixas": [{"quantidade_minima": 20, "percentual_desconto": 8},
                                  {"quantidade_minima": 10, "percentual_desconto": 5}]},
        )  # fmt: skip
        assert [f["quantidade_minima"] for f in salvas.json()] == [10, 20]
        loja = (await cliente.get(f"/api/v1/catalogo/produtos/{produto.slug}")).json()
        assert loja["faixas_desconto"] == [
            {"quantidade_minima": 10, "percentual_desconto": 5},
            {"quantidade_minima": 20, "percentual_desconto": 8},
        ]
        repetidas = await admin_logado.cliente.put(
            url, json={"faixas": [{"quantidade_minima": 10, "percentual_desconto": 5}] * 2}
        )
        assert repetidas.status_code == 422
        assert (
            await admin_logado.cliente.put(
                f"{URL}/produtos/999/faixas-desconto", json={"faixas": []}
            )
        ).status_code == 404


class TestConfiguracoesETabela:
    async def test_configuracoes_da_loja(
        self, admin_logado: AdminTeste, cliente: AsyncClient
    ) -> None:
        api = admin_logado.cliente
        padrao = (await api.get(f"{URL}/configuracoes/loja")).json()
        assert padrao["frete_gratis_ativo"] is False  # nada é ligado sem decisão do admin
        assert padrao["melhor_envio_configurado"] is False

        sem_cep = await api.put(
            f"{URL}/configuracoes/loja", json={"provedor_frete": "melhor_envio"}
        )
        assert sem_cep.json()["erro"]["detalhes"][0]["campo"] == "cep_origem"

        salvo = await api.put(
            f"{URL}/configuracoes/loja",
            json={"cep_origem": "01310-100", "frete_gratis_ativo": True,
                  "frete_gratis_valor_minimo_centavos": 50000},
        )  # fmt: skip
        assert salvo.json()["cep_origem"] == "01310100"
        publicas = (await cliente.get("/api/v1/configuracoes/publicas")).json()
        assert publicas == {
            "frete_gratis_ativo": True, "frete_gratis_valor_minimo_centavos": 50000,
            "valor_minimo_pedido_centavos": 0,
        }  # fmt: skip

    async def test_tabela_de_frete(self, admin_logado: AdminTeste) -> None:
        api = admin_logado.cliente
        faixas = [
            {"servico": "Econômico", "uf": "*", "peso_maximo_gramas": 1000, "preco_centavos": 1990, "prazo_dias_uteis": 8},
            {"servico": "Econômico", "uf": "sp", "peso_maximo_gramas": 1000, "preco_centavos": 990, "prazo_dias_uteis": 3},
        ]  # fmt: skip
        salvas = (await api.put(f"{URL}/frete/tabela", json={"faixas": faixas})).json()
        assert {f["uf"] for f in salvas} == {"*", "SP"}
        invalida = await api.put(
            f"{URL}/frete/tabela", json={"faixas": [{**faixas[0], "uf": "XX"}]}
        )
        assert invalida.json()["erro"]["detalhes"][0]["campo"] == "faixas.0.uf"
        assert len((await api.get(f"{URL}/frete/tabela")).json()) == 2
