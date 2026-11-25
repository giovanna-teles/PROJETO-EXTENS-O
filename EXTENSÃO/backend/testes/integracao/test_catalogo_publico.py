"""Catálogo público (RF-CLI-06..08): vitrine, filtros, ordenação e página do produto."""

from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.catalogo.cache import cache_catalogo
from app.modulos.catalogo.modelos import ImagemProduto
from app.nucleo.banco import agora_utc
from testes.conftest import AdminTeste
from testes.fabricas import criar_categoria, criar_marca, criar_produto

URL = "/api/v1/catalogo"


async def _montar_catalogo(db: AsyncSession) -> dict[str, int]:
    classicas = await criar_categoria(db, "Correias em V Clássicas", ordem=1)
    sincronizadoras = await criar_categoria(db, "Correias Sincronizadoras", ordem=2)
    oculta = await criar_categoria(db, "Categoria Oculta", eh_ativo=False)
    gates = await criar_marca(db, "Gates")
    bando = await criar_marca(db, "Bando")
    agora = agora_utc()

    a32 = await criar_produto(
        db, categoria=classicas, marca=gates, sku="ELC-A32", nome="Correia A32", perfil="A",
        comprimento_mm=813, preco_venda_centavos=3000, estoque=10, eh_destaque=True,
        codigo_fabricante="A32",
    )  # fmt: skip
    b50 = await criar_produto(
        db, categoria=classicas, marca=bando, sku="ELC-B50", nome="Correia B50", perfil="B",
        comprimento_mm=1270, preco_venda_centavos=5000, preco_promocional_centavos=2500,
        promocao_fim_em=agora + timedelta(days=5), estoque=2,
    )  # fmt: skip
    await criar_produto(
        db, categoria=sincronizadoras, marca=gates, sku="ELC-8M", nome="Correia HTD 8M",
        perfil="HTD 8M", comprimento_mm=1200, preco_venda_centavos=18900, estoque=0,
        referencias_cruzadas="8M-1200-30, 1200-8M-30",
    )  # fmt: skip
    await criar_produto(
        db, categoria=classicas, marca=gates, sku="ELC-INATIVO", nome="Correia inativa",
        eh_ativo=False, estoque=5,
    )  # fmt: skip
    await criar_produto(db, categoria=oculta, marca=gates, sku="ELC-OCULTA", estoque=5)
    await criar_produto(
        db, categoria=classicas, marca=bando, sku="ELC-PROMO-VENCIDA", nome="Correia C90",
        preco_venda_centavos=9000, preco_promocional_centavos=100,
        promocao_fim_em=agora - timedelta(days=1), estoque=1,
    )  # fmt: skip
    return {"a32": a32.id, "b50": b50.id, "gates": gates.id}


def _skus(resposta: dict[str, object]) -> list[str]:
    return [p["sku"] for p in resposta["itens"]]  # type: ignore[attr-defined]


class TestListagem:
    async def test_somente_produtos_visiveis(self, cliente: AsyncClient, db: AsyncSession) -> None:
        """RN-PRO-02: inativos e de categoria inativa não aparecem."""
        await _montar_catalogo(db)
        resposta = (await cliente.get(f"{URL}/produtos", params={"ordenar": "nome"})).json()
        assert _skus(resposta) == ["ELC-A32", "ELC-B50", "ELC-PROMO-VENCIDA", "ELC-8M"]
        assert resposta["total"] == 4

    async def test_nunca_expoe_custo_nem_dados_internos(
        self, cliente: AsyncClient, db: AsyncSession
    ) -> None:
        await _montar_catalogo(db)
        texto = (await cliente.get(f"{URL}/produtos")).text
        detalhe = (await cliente.get(f"{URL}/produtos/correia-a32-elc-a32")).text
        for campo in ("preco_custo", "estoque_minimo", "localizacao", "ncm", "estoque_reservado"):
            assert campo not in texto
            assert campo not in detalhe

    async def test_filtros(self, cliente: AsyncClient, db: AsyncSession) -> None:
        ids = await _montar_catalogo(db)

        async def filtrar(**params: str | int | bool) -> list[str]:
            return _skus((await cliente.get(f"{URL}/produtos", params=params)).json())

        assert await filtrar(busca="8m-1200") == ["ELC-8M"]  # referência cruzada
        assert await filtrar(busca="gates", ordenar="nome") == ["ELC-A32", "ELC-8M"]  # marca
        assert await filtrar(categoria="correias-sincronizadoras") == ["ELC-8M"]
        assert await filtrar(marca=ids["gates"], ordenar="nome") == ["ELC-A32", "ELC-8M"]
        assert await filtrar(perfil="B") == ["ELC-B50"]
        assert await filtrar(comprimento_min=1000, comprimento_max=1250) == ["ELC-8M"]
        # Preço considera a promoção vigente (B50 sai por 25,00) e ignora a vencida.
        assert await filtrar(preco_max=3000, ordenar="nome") == ["ELC-A32", "ELC-B50"]
        assert await filtrar(preco_min=9000, ordenar="nome") == ["ELC-PROMO-VENCIDA", "ELC-8M"]
        assert "ELC-8M" not in await filtrar(disponivel=True)
        assert await filtrar(busca="100%_") == []  # curingas do LIKE são tratados como texto

    async def test_ordenacao_e_paginacao(self, cliente: AsyncClient, db: AsyncSession) -> None:
        await _montar_catalogo(db)
        menor = (await cliente.get(f"{URL}/produtos", params={"ordenar": "menor_preco"})).json()
        assert _skus(menor) == ["ELC-B50", "ELC-A32", "ELC-PROMO-VENCIDA", "ELC-8M"]
        maior = (await cliente.get(f"{URL}/produtos", params={"ordenar": "maior_preco"})).json()
        assert _skus(maior)[0] == "ELC-8M"
        relevancia = (await cliente.get(f"{URL}/produtos")).json()
        assert _skus(relevancia)[0] == "ELC-A32"  # destaque com estoque primeiro
        assert _skus(relevancia)[-1] == "ELC-8M"  # sem estoque por último
        pagina = (
            await cliente.get(
                f"{URL}/produtos", params={"tamanho": 3, "pagina": 2, "ordenar": "nome"}
            )
        ).json()
        assert pagina["total_paginas"] == 2
        assert _skus(pagina) == ["ELC-8M"]

    async def test_preco_e_disponibilidade_no_resumo(
        self, cliente: AsyncClient, db: AsyncSession
    ) -> None:
        await _montar_catalogo(db)
        itens = {p["sku"]: p for p in (await cliente.get(f"{URL}/produtos")).json()["itens"]}
        assert itens["ELC-B50"]["em_promocao"] is True
        assert itens["ELC-B50"]["preco_atual_centavos"] == 2500
        assert itens["ELC-PROMO-VENCIDA"]["em_promocao"] is False
        assert itens["ELC-PROMO-VENCIDA"]["preco_atual_centavos"] == 9000
        assert itens["ELC-8M"]["estoque_disponivel"] == 0


class TestProduto:
    async def test_detalhe(self, cliente: AsyncClient, db: AsyncSession) -> None:
        await _montar_catalogo(db)
        produto = (await cliente.get(f"{URL}/produtos/correia-b50-elc-b50")).json()
        assert produto["perfil"] == "B"
        assert produto["marca"] == "Bando"
        assert produto["promocao_fim_em"] is not None
        assert produto["imagens"] == []

    async def test_inativo_ou_inexistente_retorna_404(
        self, cliente: AsyncClient, db: AsyncSession
    ) -> None:
        await _montar_catalogo(db)
        assert (await cliente.get(f"{URL}/produtos/correia-inativa-elc-inativo")).status_code == 404
        assert (await cliente.get(f"{URL}/produtos/nao-existe")).status_code == 404


class TestVitrineEFiltros:
    async def test_vitrine(self, cliente: AsyncClient, db: AsyncSession) -> None:
        await _montar_catalogo(db)
        vitrine = (await cliente.get(f"{URL}/vitrine")).json()
        assert [p["sku"] for p in vitrine["destaques"]] == ["ELC-A32"]
        assert [p["sku"] for p in vitrine["promocoes"]] == ["ELC-B50"]
        assert {c["slug"]: c["quantidade_produtos"] for c in vitrine["categorias"]} == {
            "correias-em-v-classicas": 3,
            "correias-sincronizadoras": 1,
        }
        assert all(c["imagem"] is None for c in vitrine["categorias"])  # sem fotos ainda

    async def test_categoria_usa_a_foto_de_um_produto_dela(
        self, cliente: AsyncClient, db: AsyncSession
    ) -> None:
        ids = await _montar_catalogo(db)
        db.add(ImagemProduto(produto_id=ids["b50"], arquivo="b50.webp",
                             texto_alternativo="Correia B50", eh_principal=True))  # fmt: skip
        await db.commit()
        cache_catalogo.limpar()
        categorias = {
            c["slug"]: c for c in (await cliente.get(f"{URL}/vitrine")).json()["categorias"]
        }
        assert categorias["correias-em-v-classicas"]["imagem"] == {
            "url": "/imagens/produtos/b50.webp",
            "texto_alternativo": "Correia B50",
        }
        assert categorias["correias-sincronizadoras"]["imagem"] is None

    async def test_opcoes_de_filtro(self, cliente: AsyncClient, db: AsyncSession) -> None:
        await _montar_catalogo(db)
        opcoes = (await cliente.get(f"{URL}/filtros")).json()
        assert opcoes["perfis"] == ["A", "B", "HTD 8M"]
        assert [m["nome"] for m in opcoes["marcas"]] == ["Bando", "Gates"]
        assert len(opcoes["categorias"]) == 2  # a inativa não aparece

    async def test_cache_e_limpo_quando_o_admin_altera(
        self, cliente: AsyncClient, admin_logado: AdminTeste, db: AsyncSession
    ) -> None:
        ids = await _montar_catalogo(db)
        assert len((await cliente.get(f"{URL}/vitrine")).json()["destaques"]) == 1
        await admin_logado.cliente.post(f"/api/v1/admin/produtos/{ids['a32']}/inativar")
        assert (await cliente.get(f"{URL}/vitrine")).json()["destaques"] == []
