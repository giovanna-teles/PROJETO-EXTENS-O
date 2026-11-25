"""Testes de integração da fundação: saúde, erros padronizados, segurança e SPA."""

from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import criar_app
from app.nucleo.config import Configuracoes
from app.nucleo.erros import RegraNegocioErro


async def test_saude_ok(cliente: AsyncClient) -> None:
    resposta = await cliente.get("/api/v1/saude")
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["status"] == "ok"
    assert corpo["banco"] == "ok"
    assert corpo["versao"]


async def test_saude_degradada_quando_banco_falha(
    cliente: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def falhar(*_a: object, **_k: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("disco cheio"))

    monkeypatch.setattr(AsyncSession, "execute", falhar)
    resposta = await cliente.get("/api/v1/saude")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "degradado", "versao": "0.1.0", "banco": "indisponivel"}


async def test_cabecalhos_de_seguranca(cliente: AsyncClient) -> None:
    """Doc 05 §3: cabeçalhos obrigatórios em toda resposta."""
    resposta = await cliente.get("/api/v1/saude")
    h = resposta.headers
    assert "default-src 'self'" in h["content-security-policy"]
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"
    assert h["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "strict-transport-security" not in h  # HSTS só em produção


async def test_id_correlacao_gerado(cliente: AsyncClient) -> None:
    resposta = await cliente.get("/api/v1/saude")
    assert len(resposta.headers["x-request-id"]) == 32


async def test_id_correlacao_valido_reaproveitado(cliente: AsyncClient) -> None:
    resposta = await cliente.get("/api/v1/saude", headers={"X-Request-ID": "abc-12345678"})
    assert resposta.headers["x-request-id"] == "abc-12345678"


async def test_id_correlacao_malicioso_descartado(cliente: AsyncClient) -> None:
    """Evita injeção de quebra de linha / lixo nos logs."""
    resposta = await cliente.get("/api/v1/saude", headers={"X-Request-ID": "x\tinjecao<script>"})
    assert resposta.headers["x-request-id"] != "x\tinjecao<script>"


async def test_rota_api_inexistente_retorna_erro_padronizado(cliente: AsyncClient) -> None:
    resposta = await cliente.get("/api/v1/nao-existe")
    assert resposta.status_code == 404
    erro = resposta.json()["erro"]
    assert erro["codigo"] == "NAO_ENCONTRADO"
    assert erro["id_correlacao"] == resposta.headers["x-request-id"]


async def test_metodo_nao_permitido(cliente: AsyncClient) -> None:
    resposta = await cliente.delete("/api/v1/saude")
    assert resposta.status_code == 405
    assert resposta.json()["erro"]["codigo"] == "METODO_NAO_PERMITIDO"


async def test_erros_de_negocio_validacao_e_inesperado(app: FastAPI) -> None:
    """Exceções viram JSON padronizado e nunca vazam detalhes internos."""

    class Entrada(BaseModel):
        quantidade: int

    @app.get("/api/v1/_teste/regra")
    async def regra() -> None:
        raise RegraNegocioErro("Estoque insuficiente.", codigo="ESTOQUE_INSUFICIENTE")

    @app.post("/api/v1/_teste/validacao")
    async def validacao(entrada: Entrada) -> Entrada:
        return entrada

    @app.get("/api/v1/_teste/explode")
    async def explode() -> None:
        raise RuntimeError("segredo interno do servidor")

    transporte = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transporte, base_url="http://teste") as c:
        r1 = await c.get("/api/v1/_teste/regra")
        r2 = await c.post("/api/v1/_teste/validacao", json={"quantidade": "muitas"})
        r3 = await c.get("/api/v1/_teste/explode")

    assert r1.status_code == 422
    assert r1.json()["erro"]["codigo"] == "ESTOQUE_INSUFICIENTE"

    assert r2.status_code == 422
    assert r2.json()["erro"]["codigo"] == "DADOS_INVALIDOS"
    assert r2.json()["erro"]["detalhes"][0]["campo"] == "quantidade"

    assert r3.status_code == 500
    assert r3.json()["erro"]["codigo"] == "ERRO_INTERNO"
    assert "segredo" not in r3.text


async def test_documentacao_disponivel_fora_da_producao(cliente: AsyncClient) -> None:
    resposta = await cliente.get("/api/docs")
    assert resposta.status_code == 200
    assert "cdn.jsdelivr.net" in resposta.headers["content-security-policy"]


class TestSpa:
    @pytest.fixture
    def pasta_dist(self, tmp_path: Path) -> Path:
        dist = tmp_path / "dist"
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text("<html>SPA Elicibelts</html>", encoding="utf-8")
        (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
        (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
        (tmp_path / "segredo.txt").write_text("não pode vazar", encoding="utf-8")
        return dist

    @pytest.fixture
    async def cliente_spa(self, config_teste: Configuracoes, pasta_dist: Path) -> AsyncClient:
        config = config_teste.model_copy(update={"caminho_frontend_dist": pasta_dist})
        return AsyncClient(transport=ASGITransport(app=criar_app(config)), base_url="http://t")

    async def test_rotas_do_front_retornam_index(self, cliente_spa: AsyncClient) -> None:
        for caminho in ("/", "/catalogo", "/admin/pedidos/10"):
            resposta = await cliente_spa.get(caminho)
            assert resposta.status_code == 200
            assert "SPA Elicibelts" in resposta.text

    async def test_assets_e_arquivos_da_raiz(self, cliente_spa: AsyncClient) -> None:
        assert (await cliente_spa.get("/assets/app.js")).text == "console.log(1)"
        assert (await cliente_spa.get("/favicon.svg")).text == "<svg/>"

    async def test_api_inexistente_nao_cai_no_index(self, cliente_spa: AsyncClient) -> None:
        resposta = await cliente_spa.get("/api/v1/nada")
        assert resposta.status_code == 404
        assert resposta.json()["erro"]["codigo"] == "NAO_ENCONTRADO"

    async def test_bloqueia_path_traversal(self, cliente_spa: AsyncClient) -> None:
        resposta = await cliente_spa.get("/..%2Fsegredo.txt")
        assert "não pode vazar" not in resposta.text
