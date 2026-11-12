"""Ponto de entrada da API Elicibelts.

Execução: `uv run uvicorn app.main:app --reload` (dentro da pasta backend).
"""

import mimetypes
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.modulos.auditoria.rotas import roteador as roteador_auditoria
from app.modulos.autenticacao.rotas import roteador as roteador_autenticacao
from app.modulos.backup.rotas import roteador as roteador_backup
from app.modulos.carrinho.rotas import roteador as roteador_carrinho
from app.modulos.catalogo.rotas import roteador as roteador_catalogo
from app.modulos.catalogo.rotas_admin import roteador as roteador_admin_catalogo
from app.modulos.cep.rotas import roteador as roteador_cep
from app.modulos.configuracoes.rotas import roteador as roteador_configuracoes
from app.modulos.descontos.rotas_admin import roteador as roteador_admin_descontos
from app.modulos.estoque.rotas_admin import roteador as roteador_admin_estoque
from app.modulos.financeiro.rotas import roteador as roteador_financeiro
from app.modulos.notificacoes.middleware import DespacharEmailsMiddleware
from app.modulos.notificacoes.rotas import roteador as roteador_emails
from app.modulos.pedidos.rotas import roteador as roteador_pedidos
from app.modulos.pedidos.tarefas import tarefas_em_segundo_plano
from app.modulos.posvenda.rotas import roteador as roteador_posvenda
from app.modulos.relatorios.rotas import roteador as roteador_relatorios
from app.modulos.saude.rotas import roteador as roteador_saude
from app.modulos.usuarios.rotas import roteador as roteador_minha_conta
from app.modulos.usuarios.rotas_admin import roteador as roteador_admin_clientes
from app.nucleo.banco import obter_motor
from app.nucleo.config import Ambiente, Configuracoes, obter_configuracoes
from app.nucleo.erros import registrar_tratadores_erro
from app.nucleo.logs import configurar_logs, obter_logger
from app.nucleo.middlewares import CabecalhosSegurancaMiddleware, CorrelacaoMiddleware
from app.nucleo.spa import montar_spa

# O registro do Windows nem sempre conhece .webp: sem isto as fotos saem como
# "application/octet-stream" e, com o cabeçalho nosniff, o navegador pode recusá-las.
mimetypes.add_type("image/webp", ".webp")

logger = obter_logger(__name__)


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI) -> AsyncIterator[None]:
    """Inicialização e encerramento ordenado (fecha conexões do banco)."""
    logger.info("aplicacao_iniciada", versao=__version__)
    async with tarefas_em_segundo_plano(obter_configuracoes().intervalo_tarefas_segundos):
        yield
    await obter_motor().dispose()
    logger.info("aplicacao_encerrada")


def criar_app(config: Configuracoes | None = None) -> FastAPI:
    """Fábrica da aplicação — facilita testes com configurações diferentes."""
    config = config or obter_configuracoes()
    configurar_logs(config.nivel_log, formato_json=config.ambiente != Ambiente.DESENVOLVIMENTO)

    app = FastAPI(
        title="Elicibelts API",
        version=__version__,
        description="API da loja e gestão Elicibelts.",
        lifespan=ciclo_de_vida,
        # Documentação interativa apenas fora da produção (doc 05).
        docs_url=None if config.eh_producao else "/api/docs",
        redoc_url=None,
        openapi_url=None if config.eh_producao else "/api/openapi.json",
    )

    registrar_tratadores_erro(app)

    # Ordem: o último adicionado é o mais externo.
    # Nível 5: quase o mesmo tamanho do nível 9 (padrão), com bem menos processamento (RNF-01).
    app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)
    if not config.eh_producao:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=config.origens_cors,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    # Despacha os e-mails enfileirados pela requisição (Etapa 7) — dentro da correlação de logs.
    app.add_middleware(DespacharEmailsMiddleware)
    app.add_middleware(CabecalhosSegurancaMiddleware, hsts=config.eh_producao)
    app.add_middleware(CorrelacaoMiddleware)

    api_v1 = APIRouter(prefix="/api/v1")
    for roteador in (
        roteador_saude,
        roteador_autenticacao,
        roteador_minha_conta,
        roteador_cep,
        roteador_catalogo,
        roteador_carrinho,
        roteador_configuracoes,
        roteador_admin_clientes,
        roteador_admin_catalogo,
        roteador_admin_descontos,
        roteador_admin_estoque,
        roteador_pedidos,
        roteador_posvenda,
        roteador_emails,
        roteador_financeiro,
        roteador_relatorios,
        roteador_backup,
        roteador_auditoria,
    ):
        api_v1.include_router(roteador)
    app.include_router(api_v1)

    # Fotos dos produtos (já processadas e com nome aleatório — ver catalogo/imagens.py).
    pasta_fotos = config.pasta_imagens / "produtos"
    pasta_fotos.mkdir(parents=True, exist_ok=True)
    app.mount("/imagens/produtos", StaticFiles(directory=pasta_fotos), name="imagens_produtos")

    # Deve ser o último: captura todas as rotas que não são da API.
    montar_spa(app, config.caminho_frontend_dist)
    return app


app = criar_app()
