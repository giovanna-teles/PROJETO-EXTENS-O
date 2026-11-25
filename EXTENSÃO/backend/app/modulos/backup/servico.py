"""Backup e restauração (RNF-08, RF-ADM-23).

Um backup é um único .zip com:
- `banco.db` — cópia CONSISTENTE do SQLite feita com a API de backup do próprio SQLite
  (funciona com a loja no ar, sem travar as vendas);
- as pastas de imagens de produtos, comprovantes e documentos (NF-e, etiquetas, estornos);
- a chave de criptografia local (sem ela, 2FA e chaves Pix cifradas não podem ser lidos).
  ⚠️ Por isso o .zip é tão sensível quanto o próprio banco: guarde em local protegido.

Automático: o primeiro ciclo de tarefas de cada dia gera o backup (a loja roda num computador
pessoal, que pode estar desligado de madrugada). Retenção: 30 dias.

Restauração: pelo terminal, com a loja PARADA (`scripts/restaurar_backup.ps1`) — trocar o
banco de uma loja em funcionamento pela própria tela poderia corromper dados (decisão P-25).
"""

import shutil
import sqlite3
import zipfile
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy.engine import make_url

from app.compartilhado.datas import FUSO_BRASILIA
from app.nucleo.banco import agora_utc
from app.nucleo.config import Configuracoes, obter_configuracoes
from app.nucleo.erros import RegraNegocioErro
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)
PREFIXO = "elicibelts-"
LEIA_ME = """BACKUP DA LOJA ELICIBELTS
=========================
Conteúdo: banco de dados (banco.db), imagens, comprovantes, documentos fiscais e a chave
de criptografia (chave_criptografia.txt).

ATENÇÃO: este arquivo contém dados pessoais de clientes e a chave que protege dados
sensíveis. Guarde em local protegido e nunca envie a terceiros.

Para restaurar: feche a loja e rode, na pasta do projeto,
  powershell -ExecutionPolicy Bypass -File scripts\\restaurar_backup.ps1 -Arquivo <este .zip>
"""


@dataclass(frozen=True)
class InfoBackup:
    nome: str
    tamanho_bytes: int
    criado_em: datetime


class BackupIndisponivelErro(RegraNegocioErro):
    codigo = "BACKUP_INDISPONIVEL"


def caminho_banco(config: Configuracoes) -> Path:
    if not config.eh_sqlite:
        raise BackupIndisponivelErro(
            "O backup automático é do SQLite. Com outro banco, use a ferramenta do próprio banco."
        )
    return Path(make_url(config.database_url).database or "")


def _pastas(config: Configuracoes) -> dict[str, Path]:
    return {
        "imagens": config.pasta_imagens,
        "comprovantes": config.pasta_comprovantes,
        "documentos": config.pasta_documentos,
    }


def fazer_backup(config: Configuracoes | None = None) -> InfoBackup:
    """Síncrono (roda numa thread): copia o banco com a API de backup e compacta tudo."""
    config = config or obter_configuracoes()
    origem = caminho_banco(config)
    if not origem.is_file():
        raise BackupIndisponivelErro("Banco de dados não encontrado.")
    config.pasta_backups.mkdir(parents=True, exist_ok=True)
    momento = agora_utc().astimezone(FUSO_BRASILIA)
    nome = f"{PREFIXO}{momento:%Y%m%d-%H%M%S}.zip"
    destino = config.pasta_backups / nome
    temporario = config.pasta_backups / f".{nome}.db"
    try:
        # closing(): no Windows o "with" do sqlite3 só faz commit e deixaria o arquivo preso.
        with (
            closing(sqlite3.connect(origem)) as fonte,
            closing(sqlite3.connect(temporario)) as copia,
        ):
            fonte.backup(copia)  # cópia consistente, mesmo com a loja recebendo pedidos
        with zipfile.ZipFile(destino, "w", compression=zipfile.ZIP_DEFLATED) as arquivo:
            arquivo.write(temporario, "banco.db")
            arquivo.writestr("LEIA-ME.txt", LEIA_ME)
            for nome_pasta, pasta in _pastas(config).items():
                if pasta.is_dir():
                    for item in pasta.rglob("*"):
                        if item.is_file():
                            arquivo.write(
                                item, f"{nome_pasta}/{item.relative_to(pasta).as_posix()}"
                            )
            chave = config.caminho_chave_local
            if chave.is_file():
                arquivo.write(chave, "chave_criptografia.txt")
    finally:
        temporario.unlink(missing_ok=True)
    logger.info("backup_gerado", arquivo=nome, tamanho=destino.stat().st_size)
    return InfoBackup(nome, destino.stat().st_size, momento)


def listar_backups(config: Configuracoes | None = None) -> list[InfoBackup]:
    config = config or obter_configuracoes()
    if not config.pasta_backups.is_dir():
        return []
    backups = []
    for arquivo in config.pasta_backups.glob(f"{PREFIXO}*.zip"):
        try:
            criado = datetime.strptime(arquivo.stem.removeprefix(PREFIXO), "%Y%m%d-%H%M%S")
        except ValueError:
            continue
        backups.append(
            InfoBackup(arquivo.name, arquivo.stat().st_size, criado.replace(tzinfo=FUSO_BRASILIA))
        )
    return sorted(backups, key=lambda b: b.criado_em, reverse=True)


def remover_antigos(config: Configuracoes | None = None) -> int:
    """RNF-08: mantém 30 dias (o backup mais recente nunca é apagado)."""
    config = config or obter_configuracoes()
    limite = agora_utc().astimezone(FUSO_BRASILIA) - timedelta(days=config.retencao_backups_dias)
    removidos = 0
    for backup in listar_backups(config)[1:]:
        if backup.criado_em < limite:
            (config.pasta_backups / backup.nome).unlink(missing_ok=True)
            removidos += 1
    return removidos


def ja_fez_backup_hoje(config: Configuracoes | None = None) -> bool:
    hoje = agora_utc().astimezone(FUSO_BRASILIA).date()
    return any(b.criado_em.date() == hoje for b in listar_backups(config))


def restaurar(arquivo_zip: Path, config: Configuracoes | None = None) -> Path:
    """Restaura o backup (loja PARADA). Antes, guarda o estado atual num backup de segurança.

    Retorna o caminho do backup de segurança gerado.
    """
    config = config or obter_configuracoes()
    if not zipfile.is_zipfile(arquivo_zip):
        raise BackupIndisponivelErro("O arquivo não é um backup válido (.zip).")
    with zipfile.ZipFile(arquivo_zip) as arquivo:
        nomes = set(arquivo.namelist())
        if "banco.db" not in nomes:
            raise BackupIndisponivelErro("O arquivo não contém o banco de dados (banco.db).")
        for nome in nomes:  # proteção contra "zip slip" (caminhos com ../)
            if nome.startswith(("/", "\\")) or ".." in Path(nome).parts:
                raise BackupIndisponivelErro("Backup com caminho inválido — restauração cancelada.")
        banco = caminho_banco(config)
        seguranca = fazer_backup(config) if banco.is_file() else None
        banco.parent.mkdir(parents=True, exist_ok=True)
        for sufixo in ("-wal", "-shm"):
            Path(f"{banco}{sufixo}").unlink(missing_ok=True)
        with arquivo.open("banco.db") as origem, banco.open("wb") as destino:
            shutil.copyfileobj(origem, destino)
        for nome_pasta, pasta in _pastas(config).items():
            itens = [n for n in nomes if n.startswith(f"{nome_pasta}/") and not n.endswith("/")]
            if not itens:
                continue
            if pasta.is_dir():
                shutil.rmtree(pasta)
            for nome in itens:
                alvo = pasta / Path(nome).relative_to(nome_pasta)
                alvo.parent.mkdir(parents=True, exist_ok=True)
                with arquivo.open(nome) as origem, alvo.open("wb") as destino:
                    shutil.copyfileobj(origem, destino)
        if "chave_criptografia.txt" in nomes:
            config.caminho_chave_local.parent.mkdir(parents=True, exist_ok=True)
            config.caminho_chave_local.write_bytes(arquivo.read("chave_criptografia.txt"))
    logger.info("backup_restaurado", arquivo=arquivo_zip.name)
    return config.pasta_backups / seguranca.nome if seguranca else arquivo_zip
