"""Cadastro de categorias, marcas, produtos e imagens pelo administrador (RF-ADM-03/04)."""

import anyio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.catalogo.modelos import Categoria
from app.nucleo.config import Configuracoes
from testes.conftest import AdminTeste
from testes.fabricas import criar_categoria, criar_marca, criar_produto, dados_produto, imagem_png

URL = "/api/v1/admin"


class TestPermissoes:
    async def test_somente_admin(self, cliente: AsyncClient, cliente_pf: AsyncClient) -> None:
        assert (await cliente.get(f"{URL}/produtos")).status_code == 401
        for url in (f"{URL}/produtos", f"{URL}/categorias", f"{URL}/marcas"):
            assert (await cliente_pf.get(url)).status_code == 403
        criar = await cliente_pf.post(f"{URL}/categorias", json={"nome": "Invasão"})
        assert criar.status_code == 403


class TestCategoriasEMarcas:
    async def test_crud_categoria(self, admin_logado: AdminTeste, db: AsyncSession) -> None:
        api = admin_logado.cliente
        criada = await api.post(f"{URL}/categorias", json={"nome": "Correias Poly-V", "ordem": 2})
        assert criada.status_code == 201
        assert criada.json()["slug"] == "correias-poly-v"
        categoria_id = criada.json()["id"]

        duplicada = await api.post(f"{URL}/categorias", json={"nome": "correias poly-v"})
        assert duplicada.json()["erro"]["codigo"] == "CATEGORIA_DUPLICADA"

        alterada = await api.put(
            f"{URL}/categorias/{categoria_id}",
            json={"nome": "Correias Micro-V", "eh_ativo": False},
        )
        assert alterada.json()["slug"] == "correias-micro-v"
        assert alterada.json()["eh_ativo"] is False

        await criar_produto(db, categoria=await db.get_one(Categoria, categoria_id))
        em_uso = await api.delete(f"{URL}/categorias/{categoria_id}")
        assert em_uso.json()["erro"]["codigo"] == "CATEGORIA_EM_USO"

        vazia = (await api.post(f"{URL}/categorias", json={"nome": "Temporária"})).json()
        assert (await api.delete(f"{URL}/categorias/{vazia['id']}")).status_code == 204
        assert (await api.delete(f"{URL}/categorias/{vazia['id']}")).status_code == 404
        nomes = [c["nome"] for c in (await api.get(f"{URL}/categorias")).json()]
        assert nomes == ["Correias Micro-V"]

    async def test_crud_marca(self, admin_logado: AdminTeste, db: AsyncSession) -> None:
        api = admin_logado.cliente
        marca = (await api.post(f"{URL}/marcas", json={"nome": "Gates"})).json()
        assert (await api.post(f"{URL}/marcas", json={"nome": "GATES"})).status_code == 409
        alterada = await api.put(f"{URL}/marcas/{marca['id']}", json={"nome": "Gates Brasil"})
        assert alterada.json()["nome"] == "Gates Brasil"
        assert (await api.put(f"{URL}/marcas/999", json={"nome": "X Y"})).status_code == 404

        outra = await criar_marca(db, "Usada")
        await criar_produto(db, marca=outra)
        assert (await api.delete(f"{URL}/marcas/{outra.id}")).json()["erro"]["codigo"] == (
            "MARCA_EM_USO"
        )
        assert (await api.delete(f"{URL}/marcas/{marca['id']}")).status_code == 204
        assert len((await api.get(f"{URL}/marcas")).json()) == 1


class TestProdutos:
    async def test_cadastro_completo_e_edicao(
        self, admin_logado: AdminTeste, db: AsyncSession
    ) -> None:
        api = admin_logado.cliente
        categoria, marca = await criar_categoria(db), await criar_marca(db)
        await db.commit()

        criado = await api.post(f"{URL}/produtos", json=dados_produto(categoria.id, marca.id))
        assert criado.status_code == 201, criado.text
        produto = criado.json()
        assert produto["sku"] == "ELC-A32"
        assert produto["slug"] == "correia-em-v-classica-a32-elc-a32"
        assert produto["ncm"] == "40103200"
        assert produto["estoque_fisico"] == 0  # estoque só entra por movimentação
        assert produto["abaixo_do_minimo"] is True
        assert produto["categoria"]["id"] == categoria.id

        editado = await api.put(
            f"{URL}/produtos/{produto['id']}",
            json=dados_produto(
                categoria.id, marca.id, preco_venda_centavos=3190,
                preco_promocional_centavos=2990, eh_destaque=True,
            ),
        )  # fmt: skip
        assert editado.json()["preco_venda_centavos"] == 3190
        assert editado.json()["eh_destaque"] is True

        lista = (await api.get(f"{URL}/produtos", params={"busca": "a32"})).json()
        assert lista["total"] == 1
        assert lista["itens"][0]["abaixo_do_minimo"] is True
        baixo = (await api.get(f"{URL}/produtos", params={"estoque_baixo": True})).json()
        assert baixo["total"] == 1

    async def test_validacoes(self, admin_logado: AdminTeste, db: AsyncSession) -> None:
        api = admin_logado.cliente
        existente = await criar_produto(db, sku="ELC-A32")
        dados = dados_produto(existente.categoria_id, existente.marca_id)

        duplicado = await api.post(f"{URL}/produtos", json=dados)
        assert duplicado.json()["erro"]["codigo"] == "SKU_DUPLICADO"

        sem_categoria = await api.post(
            f"{URL}/produtos", json={**dados, "sku": "OUTRO", "categoria_id": 999}
        )
        assert sem_categoria.json()["erro"]["detalhes"][0]["campo"] == "categoria_id"
        sem_marca = await api.post(
            f"{URL}/produtos", json={**dados, "sku": "OUTRO", "marca_id": 999}
        )
        assert sem_marca.json()["erro"]["detalhes"][0]["campo"] == "marca_id"

        sem_ncm = dict(dados, sku="OUTRO")
        del sem_ncm["ncm"]
        resposta = await api.post(f"{URL}/produtos", json=sem_ncm)
        assert resposta.json()["erro"]["detalhes"][0]["campo"] == "ncm"

        com_estoque = await api.post(f"{URL}/produtos", json={**dados, "estoque_fisico": 100})
        assert com_estoque.status_code == 422  # estoque não é editável pelo cadastro

    async def test_ativar_inativar_e_excluir(
        self, admin_logado: AdminTeste, db: AsyncSession
    ) -> None:
        api = admin_logado.cliente
        sem_historico = await criar_produto(db)
        com_historico = await criar_produto(db, estoque=3)

        inativo = await api.post(f"{URL}/produtos/{com_historico.id}/inativar")
        assert inativo.json()["eh_ativo"] is False
        ativo = await api.post(f"{URL}/produtos/{com_historico.id}/ativar")
        assert ativo.json()["eh_ativo"] is True

        # RN-PRO-03: produto com histórico não é excluído.
        bloqueado = await api.delete(f"{URL}/produtos/{com_historico.id}")
        assert bloqueado.json()["erro"]["codigo"] == "PRODUTO_COM_HISTORICO"
        assert (await api.delete(f"{URL}/produtos/{sem_historico.id}")).status_code == 204
        assert (await api.get(f"{URL}/produtos/{sem_historico.id}")).status_code == 404


class TestImagens:
    async def test_envio_principal_e_remocao(
        self, admin_logado: AdminTeste, db: AsyncSession, config_teste: Configuracoes
    ) -> None:
        api = admin_logado.cliente
        produto = await criar_produto(db)
        url = f"{URL}/produtos/{produto.id}/imagens"

        primeira = await api.post(
            url,
            files={"arquivo": ("foto.png", imagem_png(), "image/png")},
            data={"texto_alternativo": "Correia A32 vista de frente"},
        )
        assert primeira.status_code == 201, primeira.text
        imagens = primeira.json()["imagens"]
        assert imagens[0]["eh_principal"] is True
        assert imagens[0]["url"].endswith(".webp")

        # A imagem é servida pela própria aplicação.
        servida = await api.get(imagens[0]["url"])
        assert servida.status_code == 200
        assert servida.content[:4] == b"RIFF"

        segunda = await api.post(
            url,
            files={"arquivo": ("verso.jpg", imagem_png(cor="red"), "image/jpeg")},
            data={"texto_alternativo": "Correia A32 vista lateral"},
        )
        segunda_id = segunda.json()["imagens"][1]["id"]
        principal = await api.post(f"{url}/{segunda_id}/principal")
        assert principal.json()["imagens"][0]["id"] == segunda_id

        removida = await api.delete(f"{url}/{segunda_id}")
        restantes = removida.json()["imagens"]
        assert len(restantes) == 1
        assert restantes[0]["eh_principal"] is True  # a outra foi promovida
        arquivos = [
            a async for a in anyio.Path(config_teste.pasta_imagens, "produtos").glob("*.webp")
        ]
        assert len(arquivos) == 1  # o arquivo da removida foi apagado
        assert (await api.delete(f"{url}/{segunda_id}")).status_code == 404

    async def test_recusa_arquivo_invalido(
        self, admin_logado: AdminTeste, db: AsyncSession, config_teste: Configuracoes
    ) -> None:
        api = admin_logado.cliente
        produto = await criar_produto(db)
        url = f"{URL}/produtos/{produto.id}/imagens"
        disfarcado = await api.post(
            url,
            files={"arquivo": ("foto.png", b"<?php echo 'x'; ?>", "image/png")},
            data={"texto_alternativo": "Tentativa maliciosa"},
        )
        assert disfarcado.status_code == 422
        sem_alt = await api.post(url, files={"arquivo": ("f.png", imagem_png(), "image/png")})
        assert sem_alt.status_code == 422

        config_teste.tamanho_maximo_imagem_mb = 0
        grande = await api.post(
            url,
            files={"arquivo": ("f.png", imagem_png(), "image/png")},
            data={"texto_alternativo": "Muito grande"},
        )
        assert "no máximo" in grande.json()["erro"]["mensagem"]

    async def test_limite_de_imagens(self, admin_logado: AdminTeste, db: AsyncSession) -> None:
        api = admin_logado.cliente
        produto = await criar_produto(db)
        url = f"{URL}/produtos/{produto.id}/imagens"
        for i in range(8):
            await api.post(
                url,
                files={"arquivo": ("f.png", imagem_png(), "image/png")},
                data={"texto_alternativo": f"Foto {i}"},
            )
        excesso = await api.post(
            url,
            files={"arquivo": ("f.png", imagem_png(), "image/png")},
            data={"texto_alternativo": "Nona"},
        )
        assert excesso.json()["erro"]["codigo"] == "LIMITE_IMAGENS"
