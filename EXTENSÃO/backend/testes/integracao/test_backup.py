"""Backup e restauração (RNF-08, RF-ADM-23) — Etapa 11."""

import asyncio
import os
import zipfile
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.datas import FUSO_BRASILIA
from app.modulos.backup import servico
from app.modulos.pedidos import tarefas
from app.modulos.usuarios.modelos import Usuario
from app.nucleo import banco
from app.nucleo.banco import agora_utc
from app.nucleo.config import Configuracoes
from scripts import backup as script_backup
from testes.conftest import AdminTeste


async def _fechar_conexoes() -> None:
    """Simula a loja fechada: nenhuma conexão aberta no arquivo do banco."""
    await banco.obter_motor().dispose()


class TestBackup:
    async def test_gera_zip_completo_e_lista(
        self, admin_logado: AdminTeste, config_teste: Configuracoes
    ) -> None:
        config_teste.pasta_imagens.mkdir(parents=True, exist_ok=True)
        (config_teste.pasta_imagens / "foto.webp").write_bytes(b"imagem")
        (config_teste.pasta_documentos / "nfe").mkdir(parents=True, exist_ok=True)
        (config_teste.pasta_documentos / "nfe" / "nota.xml").write_bytes(b"<xml/>")

        resposta = await admin_logado.cliente.post("/api/v1/admin/backups")
        assert resposta.status_code == 201, resposta.text
        nome = resposta.json()["nome"]
        with zipfile.ZipFile(config_teste.pasta_backups / nome) as arquivo:
            nomes = set(arquivo.namelist())
        assert {"banco.db", "LEIA-ME.txt", "imagens/foto.webp", "documentos/nfe/nota.xml",
                "chave_criptografia.txt"} <= nomes  # fmt: skip
        assert not list(config_teste.pasta_backups.glob(".*"))  # temporário removido

        lista = (await admin_logado.cliente.get("/api/v1/admin/backups")).json()
        assert [b["nome"] for b in lista["backups"]] == [nome]
        assert lista["retencao_dias"] == 30

    async def test_retencao_de_30_dias_mantem_o_mais_recente(
        self, app: object, config_teste: Configuracoes
    ) -> None:
        config_teste.pasta_backups.mkdir(parents=True, exist_ok=True)
        hoje = agora_utc().astimezone(FUSO_BRASILIA)
        for dias in (0, 10, 31, 45):
            nome = f"elicibelts-{hoje - timedelta(days=dias):%Y%m%d-%H%M%S}.zip"
            (config_teste.pasta_backups / nome).write_bytes(b"x")
        assert servico.remover_antigos(config_teste) == 2
        assert len(servico.listar_backups(config_teste)) == 2

    async def test_restaura_o_estado_anterior_e_guarda_backup_de_seguranca(
        self, admin_criado: object, db: AsyncSession, config_teste: Configuracoes
    ) -> None:
        info = servico.fazer_backup(config_teste)
        admin = await db.scalar(select(Usuario))
        assert admin
        admin.nome = "Alterado depois do backup"
        await db.commit()
        await db.close()
        await _fechar_conexoes()
        await asyncio.sleep(1.1)  # o nome do backup de segurança usa segundos

        seguranca = servico.restaurar(config_teste.pasta_backups / info.nome, config_teste)
        assert seguranca.name != info.nome
        assert seguranca.is_file()

        async with banco.obter_fabrica_sessoes()() as sessao:
            restaurado = await sessao.scalar(select(Usuario))
            assert restaurado
            assert restaurado.nome == "Administrador"

    async def test_recusa_arquivo_invalido_e_zip_malicioso(
        self, app: object, config_teste: Configuracoes, tmp_path: Path
    ) -> None:
        falso = tmp_path / "falso.zip"
        falso.write_bytes(b"nao e zip")
        with pytest.raises(servico.BackupIndisponivelErro):
            servico.restaurar(falso, config_teste)
        sem_banco = tmp_path / "sem_banco.zip"
        with zipfile.ZipFile(sem_banco, "w") as z:
            z.writestr("LEIA-ME.txt", "x")
        with pytest.raises(servico.BackupIndisponivelErro, match=r"banco\.db"):
            servico.restaurar(sem_banco, config_teste)
        malicioso = tmp_path / "malicioso.zip"
        with zipfile.ZipFile(malicioso, "w") as z:
            z.writestr("banco.db", "x")
            z.writestr("imagens/../../fora.txt", "ataque")  # "zip slip"
        with pytest.raises(servico.BackupIndisponivelErro, match="caminho inválido"):
            servico.restaurar(malicioso, config_teste)
        assert not (config_teste.pasta_imagens.parent.parent / "fora.txt").exists()

    def test_somente_sqlite(self, config_teste: Configuracoes) -> None:
        config_postgres = config_teste.model_copy(
            update={"database_url": "postgresql+asyncpg://loja@localhost/loja"}
        )
        with pytest.raises(servico.BackupIndisponivelErro):
            servico.caminho_banco(config_postgres)


class TestAutomaticoEScript:
    async def test_backup_diario_roda_uma_vez_por_dia(
        self, app: object, config_teste: Configuracoes
    ) -> None:
        await tarefas._backup_diario()
        await tarefas._backup_diario()
        assert len(servico.listar_backups(config_teste)) == 1

    async def test_script_lista_gera_e_protege_a_restauracao(
        self, app: object, config_teste: Configuracoes, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:  # fmt: skip
        assert script_backup.main(["--listar"]) == 0
        assert "Nenhum backup" in capsys.readouterr().out
        assert script_backup.main([]) == 0
        nome = servico.listar_backups(config_teste)[0].nome
        monkeypatch.setattr(script_backup, "_loja_aberta", lambda: True)
        assert script_backup.main(["--restaurar", nome, "--sim"]) == 1
        assert "loja está aberta" in capsys.readouterr().out
        monkeypatch.setattr(script_backup, "_loja_aberta", lambda: False)
        monkeypatch.setattr("builtins.input", lambda _texto: "não")
        assert script_backup.main(["--restaurar", nome]) == 1
        assert "cancelada" in capsys.readouterr().out
        assert script_backup.main(["--restaurar", "inexistente.zip", "--sim"]) == 1
        assert os.environ.get("PASTA_BACKUPS")  # nunca a pasta real dados/backups
