"""Esquemas base (Pydantic) e paginação."""

import math
from typing import Annotated

from fastapi import Query
from pydantic import BaseModel, ConfigDict


class EsquemaEntrada(BaseModel):
    """Base para dados recebidos: rejeita campos desconhecidos e remove espaços nas pontas."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EsquemaSaida(BaseModel):
    """Base para respostas: permite montar a partir de objetos do ORM."""

    model_config = ConfigDict(from_attributes=True)


class Pagina[T](BaseModel):
    itens: list[T]
    total: int
    pagina: int
    tamanho: int
    total_paginas: int

    @classmethod
    def montar(cls, itens: list[T], total: int, pagina: int, tamanho: int) -> "Pagina[T]":
        return cls(
            itens=itens,
            total=total,
            pagina=pagina,
            tamanho=tamanho,
            total_paginas=max(1, math.ceil(total / tamanho)),
        )


class ParametrosPaginacao(BaseModel):
    pagina: int
    tamanho: int

    @property
    def deslocamento(self) -> int:
        return (self.pagina - 1) * self.tamanho


def obter_paginacao(
    pagina: Annotated[int, Query(ge=1, description="Página (começa em 1)")] = 1,
    tamanho: Annotated[int, Query(ge=1, le=100, description="Itens por página")] = 20,
) -> ParametrosPaginacao:
    return ParametrosPaginacao(pagina=pagina, tamanho=tamanho)
