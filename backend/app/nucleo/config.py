"""Configurações da aplicação, lidas de variáveis de ambiente / arquivo `.env`.

Nenhum segredo fica no código (doc 06, "NUNCA fazer" #1): tudo vem do ambiente.
"""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Raiz do repositório: backend/app/nucleo/config.py -> sobe 3 níveis.
RAIZ_PROJETO = Path(__file__).resolve().parents[3]


class Ambiente(StrEnum):
    """Ambientes de execução suportados."""

    DESENVOLVIMENTO = "desenvolvimento"
    TESTE = "teste"
    PRODUCAO = "producao"


class Configuracoes(BaseSettings):
    """Parâmetros técnicos do sistema. Parâmetros de negócio ficam na tabela `configuracoes`."""

    model_config = SettingsConfigDict(
        env_file=RAIZ_PROJETO / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ambiente: Ambiente = Ambiente.DESENVOLVIMENTO
    nome_aplicacao: str = "Elicibelts"
    nivel_log: str = "INFO"

    database_url: str = Field(
        default=f"sqlite+aiosqlite:///{(RAIZ_PROJETO / 'dados' / 'elicibelts.db').as_posix()}",
        description="URL do banco. Para migrar a PostgreSQL basta trocar este valor (RNF-11).",
    )

    # Origens liberadas no CORS — usado apenas em desenvolvimento (Vite em outra porta).
    origens_cors: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Pasta com o build do React servido pela própria API (mesma origem em produção).
    caminho_frontend_dist: Path = RAIZ_PROJETO / "frontend" / "dist"

    @property
    def eh_producao(self) -> bool:
        return self.ambiente == Ambiente.PRODUCAO

    @property
    def eh_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def obter_configuracoes() -> Configuracoes:
    """Retorna a instância única (cacheada) das configurações."""
    return Configuracoes()
