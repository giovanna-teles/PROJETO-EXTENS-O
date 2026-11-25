"""Formato comum dos relatórios (REL-01..15): o mesmo objeto vira tela, CSV, Excel e PDF."""

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

TipoColuna = Literal["texto", "inteiro", "moeda", "percentual", "data"]


@dataclass(frozen=True)
class Coluna:
    chave: str
    titulo: str
    tipo: TipoColuna = "texto"


@dataclass
class Relatorio:
    codigo: str  # REL-01…
    titulo: str
    colunas: list[Coluna]
    linhas: list[dict[str, Any]]
    inicio: date | None = None
    fim: date | None = None
    totais: dict[str, Any] | None = None  # mesma chave das colunas
    observacoes: list[str] = field(default_factory=list)

    @property
    def periodo(self) -> str:
        if self.inicio and self.fim:
            return f"{self.inicio:%d/%m/%Y} a {self.fim:%d/%m/%Y}"
        return "Posição atual"

    def para_json(self) -> dict[str, Any]:
        return {
            "codigo": self.codigo,
            "titulo": self.titulo,
            "periodo": self.periodo,
            "inicio": self.inicio,
            "fim": self.fim,
            "colunas": [
                {"chave": c.chave, "titulo": c.titulo, "tipo": c.tipo} for c in self.colunas
            ],
            "linhas": self.linhas,
            "totais": self.totais,
            "observacoes": self.observacoes,
        }


def percentual(parte: int, todo: int) -> float | None:
    """Em %, com 1 casa (ex.: 12.5). None quando não há base."""
    return round(parte * 100 / todo, 1) if todo else None
