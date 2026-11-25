"""Fixtures compartilhadas dos testes.

Cada teste usa um banco SQLite temporário e isolado — nunca o banco real em dados/.
"""

import json
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pyotp
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.integracoes import cep
from app.main import criar_app
from app.modelos import Base  # registra todas as tabelas no metadata
from app.modulos.autenticacao import senhas, servico
from app.modulos.autenticacao.dependencias import CABECALHO_CSRF, COOKIE_CSRF
from app.modulos.catalogo.cache import cache_catalogo
from app.modulos.configuracoes import servico as configuracoes_loja
from app.nucleo import banco, criptografia
from app.nucleo.config import Ambiente, Configuracoes, obter_configuracoes
from app.nucleo.limitador import limitador

SENHA_PADRAO = "CorreiaForte2026"


def _limpar_caches() -> None:
    obter_configuracoes.cache_clear()
    banco.obter_motor.cache_clear()
    banco.obter_fabrica_sessoes.cache_clear()
    criptografia.limpar_cache()
    senhas.limpar_cache()
    cep.obter_consultor_cep.cache_clear()
    limitador.limpar()
    cache_catalogo.limpar()
    configuracoes_loja.limpar_cache()


@pytest.fixture
def config_teste(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Configuracoes]:
    """Configuração apontando para pastas temporárias e parâmetros rápidos de hash."""
    url = f"sqlite+aiosqlite:///{(tmp_path / 'teste.db').as_posix()}"
    variaveis = {
        "AMBIENTE": Ambiente.TESTE.value,
        "DATABASE_URL": url,
        "CAMINHO_FRONTEND_DIST": str(tmp_path / "dist_inexistente"),
        "CAMINHO_CHAVE_LOCAL": str(tmp_path / "chave.key"),
        "PASTA_EMAILS": str(tmp_path / "emails"),
        "PASTA_IMAGENS": str(tmp_path / "imagens"),
        "PASTA_COMPROVANTES": str(tmp_path / "comprovantes"),
        "PASTA_DOCUMENTOS": str(tmp_path / "documentos"),
        "PASTA_BACKUPS": str(tmp_path / "backups"),
        "PROVEDOR_NFE": "nenhum",
        "ETIQUETAS_SIMULADAS": "false",
        "MELHOR_ENVIO_TOKEN": "",
        "PROVEDOR_CEP": "simulado",
        "GATEWAY_PAGAMENTO": "simulado",
        "WEBHOOK_SEGREDO": "segredo-de-teste-webhook",
        "INTERVALO_TAREFAS_SEGUNDOS": "0",
        "URL_PUBLICA": "http://loja.teste",
        # Argon2 leve só nos testes (em produção os parâmetros são os da OWASP).
        "ARGON2_TEMPO": "1",
        "ARGON2_MEMORIA_KIB": "8",
        "ARGON2_PARALELISMO": "1",
    }
    for chave, valor in variaveis.items():
        monkeypatch.setenv(chave, valor)
    _limpar_caches()
    yield obter_configuracoes()
    _limpar_caches()


@pytest.fixture
async def app(config_teste: Configuracoes) -> AsyncIterator[FastAPI]:
    aplicacao = criar_app(config_teste)
    async with banco.obter_motor().begin() as conexao:
        await conexao.run_sync(Base.metadata.create_all)
    yield aplicacao
    await banco.obter_motor().dispose()


@pytest.fixture
async def db(app: FastAPI) -> AsyncIterator[AsyncSession]:
    async with banco.obter_fabrica_sessoes()() as sessao:
        yield sessao


def _novo_cliente(app: FastAPI) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://teste")


@pytest.fixture
async def cliente(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """Cliente HTTP que chama a API em memória (sem abrir porta de rede)."""
    async with _novo_cliente(app) as c:
        yield c


# ------------------------------------------------------------------------- dados e helpers


CPFS_VALIDOS = ["52998224725", "11144477735", "39053344705", "12345678909", "98765432100"]
CNPJ_VALIDO = "11222333000181"
CNPJ_ALFANUMERICO_VALIDO = "12ABC34501DE35"


def dados_pf(**sobrescrever: Any) -> dict[str, Any]:
    dados: dict[str, Any] = {
        "tipo_pessoa": "PF",
        "nome": "Maria da Silva",
        "email": "maria@exemplo.com.br",
        "senha": SENHA_PADRAO,
        "telefone": "(11) 98765-4321",
        "cpf": "529.982.247-25",
        "data_nascimento": date(1990, 5, 20).isoformat(),
        "aceite_termos": True,
    }
    dados.update(sobrescrever)
    return dados


def dados_pj(**sobrescrever: Any) -> dict[str, Any]:
    dados: dict[str, Any] = {
        "tipo_pessoa": "PJ",
        "nome": "João Responsável",
        "email": "compras@industria.com.br",
        "senha": SENHA_PADRAO,
        "telefone": "1133334444",
        "cnpj": "11.222.333/0001-81",
        "razao_social": "Indústria Exemplo Ltda",
        "nome_fantasia": "Exemplo",
        "inscricao_estadual": "ISENTO",
        "aceite_termos": True,
    }
    dados.update(sobrescrever)
    return dados


def ativar_csrf(c: AsyncClient) -> None:
    """Replica o que o front faz: copia o cookie CSRF para o cabeçalho."""
    c.headers[CABECALHO_CSRF] = c.cookies.get(COOKIE_CSRF) or ""


def ler_emails(config: Configuracoes, destinatario: str) -> list[dict[str, str]]:
    pasta = config.pasta_emails
    if not pasta.is_dir():
        return []
    emails = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(pasta.glob("*.json"))]
    return [e for e in emails if e["destinatario"] == destinatario]


def extrair_token(email: dict[str, str]) -> str:
    return email["texto"].split("token=")[1].split()[0]


@pytest.fixture
async def cliente_pf(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """Cliente HTTP já cadastrado (PF) e logado, com CSRF configurado."""
    async with _novo_cliente(app) as c:
        resposta = await c.post("/api/v1/auth/cadastro", json=dados_pf())
        assert resposta.status_code == 201, resposta.text
        ativar_csrf(c)
        yield c


@dataclass
class AdminTeste:
    cliente: AsyncClient
    segredo: str
    codigos: list[str]
    email: str = "admin@elicibelts.com.br"


@pytest.fixture
async def admin_criado(db: AsyncSession) -> servico.AdministradorCriado:
    return await servico.criar_administrador(
        db, nome="Administrador", email="admin@elicibelts.com.br", senha=SENHA_PADRAO
    )


@pytest.fixture
async def admin_logado(
    app: FastAPI, admin_criado: servico.AdministradorCriado
) -> AsyncIterator[AdminTeste]:
    async with _novo_cliente(app) as c:
        resposta = await c.post(
            "/api/v1/auth/entrar",
            json={
                "email": "admin@elicibelts.com.br",
                "senha": SENHA_PADRAO,
                "codigo_2fa": pyotp.TOTP(admin_criado.segredo_totp).now(),
            },
        )
        assert resposta.status_code == 200, resposta.text
        ativar_csrf(c)
        yield AdminTeste(c, admin_criado.segredo_totp, admin_criado.codigos_recuperacao)


@pytest.fixture
def novo_cliente(app: FastAPI) -> Any:
    """Fábrica de clientes HTTP extras (ex.: dois usuários diferentes no mesmo teste)."""
    return lambda: _novo_cliente(app)
