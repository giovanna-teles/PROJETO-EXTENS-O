"""Regras puras do catálogo: slug, preço vigente (RN-DES-01), cache, imagens e validações."""

from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import Any

import pytest
from PIL import Image
from pydantic import ValidationError

from app.compartilhado.texto import gerar_slug
from app.modulos.catalogo.cache import CacheTTL
from app.modulos.catalogo.esquemas import ProdutoEntrada
from app.modulos.catalogo.imagens import LADO_MAXIMO_PX, converter_para_webp
from app.modulos.catalogo.modelos import Produto
from app.modulos.catalogo.precos import preco_atual, promocao_vigente
from app.nucleo.erros import DadosInvalidosErro
from testes.fabricas import dados_produto, imagem_png

AGORA = datetime(2026, 11, 10, 12, tzinfo=UTC)


def test_slug() -> None:
    assert gerar_slug("Correia em V — Perfil A 32") == "correia-em-v-perfil-a-32"
    assert gerar_slug("Ação & Promoção!!") == "acao-promocao"
    assert gerar_slug("***") == "item"
    assert len(gerar_slug("a" * 300)) == 180


class TestPrecoVigente:
    def _produto(self, **campos: Any) -> Produto:
        return Produto(preco_venda_centavos=10000, **campos)

    def test_sem_promocao(self) -> None:
        produto = self._produto(preco_promocional_centavos=None)
        assert not promocao_vigente(produto, AGORA)
        assert preco_atual(produto, AGORA) == 10000

    def test_promocao_sem_datas_vale_sempre(self) -> None:
        produto = self._produto(preco_promocional_centavos=8000)
        assert preco_atual(produto, AGORA) == 8000

    @pytest.mark.parametrize(
        ("inicio", "fim", "esperado"),
        [
            (AGORA - timedelta(days=1), AGORA + timedelta(days=1), 8000),  # dentro da vigência
            (AGORA + timedelta(hours=1), None, 10000),  # ainda não começou
            (None, AGORA - timedelta(seconds=1), 10000),  # já terminou
            (None, AGORA, 10000),  # termina exatamente agora (fim exclusivo)
            (AGORA, None, 8000),  # começa exatamente agora
        ],
    )
    def test_vigencia(self, inicio: datetime | None, fim: datetime | None, esperado: int) -> None:
        produto = self._produto(
            preco_promocional_centavos=8000, promocao_inicio_em=inicio, promocao_fim_em=fim
        )
        assert preco_atual(produto, AGORA) == esperado


def test_cache_ttl(monkeypatch: pytest.MonkeyPatch) -> None:
    relogio = iter([0.0, 10.0, 100.0])
    monkeypatch.setattr("app.modulos.catalogo.cache.time.monotonic", lambda: next(relogio))
    cache = CacheTTL(ttl_segundos=60)
    cache.guardar("x", 1)  # t=0
    assert cache.obter("x") == 1  # t=10
    assert cache.obter("x") is None  # t=100: expirou


def test_cache_limpar() -> None:
    cache = CacheTTL()
    cache.guardar("x", 1)
    cache.limpar()
    assert cache.obter("x") is None


class TestImagens:
    def test_converte_png_para_webp(self) -> None:
        webp = converter_para_webp(imagem_png())
        with Image.open(BytesIO(webp)) as imagem:
            assert imagem.format == "WEBP"
            assert imagem.size == (40, 30)

    def test_reduz_imagens_grandes(self) -> None:
        webp = converter_para_webp(imagem_png(3200, 1600))
        with Image.open(BytesIO(webp)) as imagem:
            assert max(imagem.size) == LADO_MAXIMO_PX

    def test_recusa_arquivo_que_nao_e_imagem(self) -> None:
        with pytest.raises(DadosInvalidosErro, match="inválido"):
            converter_para_webp(b"<script>alert(1)</script>")

    def test_recusa_formato_nao_aceito(self) -> None:
        saida = BytesIO()
        Image.new("RGB", (10, 10)).save(saida, format="GIF")
        with pytest.raises(DadosInvalidosErro, match="Formato não aceito"):
            converter_para_webp(saida.getvalue())

    def test_converte_modo_paleta(self) -> None:
        saida = BytesIO()
        Image.new("P", (10, 10)).save(saida, format="PNG")
        assert converter_para_webp(saida.getvalue())


class TestValidacaoProduto:
    def test_normaliza_sku_e_ncm(self) -> None:
        produto = ProdutoEntrada(**dados_produto(1, 1))
        assert produto.sku == "ELC-A32"
        assert produto.ncm == "40103200"

    @pytest.mark.parametrize(
        ("alteracao", "trecho"),
        [
            ({"preco_promocional_centavos": 2890}, "menor que o preço de venda"),
            ({"promocao_fim_em": "2026-12-01T00:00:00Z"}, "Informe o preço promocional"),
            (
                {
                    "preco_promocional_centavos": 2000,
                    "promocao_inicio_em": "2026-12-10T00:00:00Z",
                    "promocao_fim_em": "2026-12-01T00:00:00Z",
                },
                "fim da promoção",
            ),
            ({"temperatura_min_c": 90, "temperatura_max_c": 80}, "temperatura mínima"),
            ({"ncm": "4010"}, "NCM deve ter 8"),
            ({"gtin_ean": "123"}, "GTIN"),
            ({"peso_gramas": 0}, "greater than"),
            ({"sku": "com espaço"}, "pattern"),
            ({"especificacoes_extras": {f"k{i}": "v" for i in range(31)}}, "Máximo de 30"),
        ],
    )
    def test_recusa_dados_incoerentes(self, alteracao: dict[str, Any], trecho: str) -> None:
        with pytest.raises(ValidationError, match=trecho):
            ProdutoEntrada(**dados_produto(1, 1, **alteracao))

    def test_datas_sem_fuso_viram_utc(self) -> None:
        produto = ProdutoEntrada(
            **dados_produto(
                1, 1, preco_promocional_centavos=2000, promocao_fim_em="2026-12-01T10:00:00"
            )
        )
        assert produto.promocao_fim_em is not None
        assert produto.promocao_fim_em.tzinfo is not None
