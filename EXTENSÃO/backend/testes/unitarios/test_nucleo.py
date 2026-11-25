"""Testes unitários do núcleo técnico."""

from pathlib import Path

import pytest
from sqlalchemy import text

from app.nucleo import banco
from app.nucleo.config import Ambiente, Configuracoes
from app.nucleo.erros import (
    ConflitoErro,
    NaoAutenticadoErro,
    NaoEncontradoErro,
    PermissaoNegadaErro,
    RegraNegocioErro,
    montar_corpo_erro,
)


class TestConfiguracoes:
    def test_padrao_e_desenvolvimento_com_sqlite(self) -> None:
        config = Configuracoes(_env_file=None)  # _env_file=None: ignora o .env local
        assert config.ambiente == Ambiente.DESENVOLVIMENTO
        assert config.eh_sqlite
        assert not config.eh_producao

    def test_producao_detectada(self) -> None:
        config = Configuracoes(_env_file=None, ambiente=Ambiente.PRODUCAO)
        assert config.eh_producao

    def test_postgres_nao_e_sqlite(self) -> None:
        config = Configuracoes(
            _env_file=None,
            database_url="postgresql+asyncpg://u@h/db",
        )
        assert not config.eh_sqlite


class TestErros:
    @pytest.mark.parametrize(
        ("classe", "status", "codigo"),
        [
            (RegraNegocioErro, 422, "REGRA_NEGOCIO"),
            (NaoEncontradoErro, 404, "NAO_ENCONTRADO"),
            (NaoAutenticadoErro, 401, "NAO_AUTENTICADO"),
            (PermissaoNegadaErro, 403, "PERMISSAO_NEGADA"),
            (ConflitoErro, 409, "CONFLITO"),
        ],
    )
    def test_status_e_codigo_padrao(self, classe: type, status: int, codigo: str) -> None:
        erro = classe("mensagem")
        assert erro.status_http == status
        assert erro.codigo == codigo

    def test_codigo_personalizado(self) -> None:
        erro = RegraNegocioErro("Sem estoque", codigo="ESTOQUE_INSUFICIENTE")
        assert erro.codigo == "ESTOQUE_INSUFICIENTE"
        assert erro.mensagem == "Sem estoque"

    def test_corpo_erro_sem_detalhes(self) -> None:
        corpo = montar_corpo_erro("X", "msg")
        assert corpo == {"erro": {"codigo": "X", "mensagem": "msg", "id_correlacao": None}}

    def test_corpo_erro_com_detalhes(self) -> None:
        corpo = montar_corpo_erro("X", "msg", [{"campo": "a", "mensagem": "b"}])
        assert corpo["erro"]["detalhes"] == [{"campo": "a", "mensagem": "b"}]


class TestBanco:
    async def test_pragmas_sqlite_aplicados(self, config_teste: Configuracoes) -> None:
        """ADR-02: WAL e chaves estrangeiras precisam estar ativos em toda conexão."""
        async with banco.obter_motor().connect() as conexao:
            modo = (await conexao.execute(text("PRAGMA journal_mode"))).scalar_one()
            fks = (await conexao.execute(text("PRAGMA foreign_keys"))).scalar_one()
        await banco.obter_motor().dispose()
        assert modo == "wal"
        assert fks == 1

    def test_cria_pasta_do_banco(self, tmp_path: Path) -> None:
        destino = tmp_path / "nova" / "pasta" / "x.db"
        banco._garantir_pasta_do_banco(f"sqlite+aiosqlite:///{destino.as_posix()}")
        assert destino.parent.is_dir()

    def test_agora_utc_tem_fuso(self) -> None:
        assert banco.agora_utc().tzinfo is not None
