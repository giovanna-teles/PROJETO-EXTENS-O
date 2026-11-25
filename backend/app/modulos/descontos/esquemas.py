"""Esquemas de cupons e faixas de desconto por quantidade."""

from datetime import UTC, datetime
from typing import Annotated, Self

from pydantic import Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.compartilhado.esquemas import EsquemaEntrada, EsquemaSaida
from app.modulos.descontos.precificacao import EscopoCupom, TipoCupom

MAXIMO_FAIXAS = 10


def _erro(mensagem: str) -> PydanticCustomError:
    return PydanticCustomError("valor_invalido", mensagem)


class CupomEntrada(EsquemaEntrada):
    codigo: Annotated[str, Field(pattern=r"^[A-Za-z0-9_\-]{3,30}$")]
    descricao: Annotated[str, Field(max_length=200)] | None = None
    tipo: TipoCupom
    valor: Annotated[int, Field(gt=0, le=100_000_000)]
    valido_de: datetime | None = None
    valido_ate: datetime | None = None
    valor_minimo_pedido_centavos: Annotated[int, Field(ge=0, le=100_000_000)] = 0
    limite_usos_total: Annotated[int, Field(ge=1)] | None = None
    limite_usos_por_cliente: Annotated[int, Field(ge=1)] | None = None
    escopo: EscopoCupom = EscopoCupom.TODOS
    categoria_ids: list[int] = Field(default_factory=list)
    skus: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list)
    eh_ativo: bool = True

    @field_validator("codigo")
    @classmethod
    def _maiusculo(cls, valor: str) -> str:
        return valor.upper()

    @field_validator("valido_de", "valido_ate")
    @classmethod
    def _com_fuso(cls, valor: datetime | None) -> datetime | None:
        return valor.replace(tzinfo=UTC) if valor and valor.tzinfo is None else valor

    @model_validator(mode="after")
    def _coerencia(self) -> Self:
        if self.tipo == TipoCupom.PERCENTUAL and self.valor > 100:  # noqa: PLR2004
            raise _erro("O desconto percentual deve ser de 1% a 100%.")
        if self.valido_de and self.valido_ate and self.valido_ate <= self.valido_de:
            raise _erro("O fim da validade deve ser depois do início.")
        if self.escopo == EscopoCupom.CATEGORIAS and not self.categoria_ids:
            raise _erro("Selecione ao menos uma categoria.")
        if self.escopo == EscopoCupom.PRODUTOS and not self.skus:
            raise _erro("Informe ao menos um SKU.")
        return self


class CupomSaida(EsquemaSaida):
    id: int
    codigo: str
    descricao: str | None
    tipo: str
    valor: int
    valido_de: datetime | None
    valido_ate: datetime | None
    valor_minimo_pedido_centavos: int
    limite_usos_total: int | None
    limite_usos_por_cliente: int | None
    escopo: str
    categoria_ids: list[int]
    skus: list[str]
    eh_ativo: bool
    usos_realizados: int


class FaixaDesconto(EsquemaEntrada):
    quantidade_minima: Annotated[int, Field(ge=2, le=100_000)]
    percentual_desconto: Annotated[int, Field(ge=1, le=90)]


class FaixasEntrada(EsquemaEntrada):
    faixas: Annotated[list[FaixaDesconto], Field(max_length=MAXIMO_FAIXAS)]

    @model_validator(mode="after")
    def _sem_repeticao(self) -> Self:
        quantidades = [f.quantidade_minima for f in self.faixas]
        if len(set(quantidades)) != len(quantidades):
            raise _erro("Cada faixa deve ter uma quantidade mínima diferente.")
        return self
