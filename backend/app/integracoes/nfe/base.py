from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class EmitenteNfe:
    cnpj: str | None
    razao_social: str | None
    inscricao_estadual: str | None
    uf: str | None
    cidade: str | None


@dataclass(frozen=True)
class DestinatarioNfe:
    nome: str
    tipo_pessoa: str | None
    documento: str | None
    inscricao_estadual: str | None
    logradouro: str
    numero: str
    complemento: str | None
    bairro: str
    cidade: str
    uf: str
    cep: str
    codigo_ibge: str | None
    email: str


@dataclass(frozen=True)
class ItemNfe:
    codigo: str
    descricao: str
    ncm: str
    quantidade: int
    valor_unitario_centavos: int
    valor_total_centavos: int


@dataclass(frozen=True)
class DadosEmissaoNfe:
    referencia: str  # número do pedido
    numero: int
    serie: int
    emitida_em: datetime
    emitente: EmitenteNfe
    destinatario: DestinatarioNfe
    itens: list[ItemNfe]
    produtos_centavos: int
    desconto_centavos: int
    frete_centavos: int
    total_centavos: int


@dataclass(frozen=True)
class NfeEmitida:
    status: str  # AUTORIZADA | REJEITADA | PROCESSANDO
    chave_acesso: str | None
    protocolo: str | None
    mensagem: str
    xml: bytes | None = None
    danfe_pdf: bytes | None = field(default=None, repr=False)


class EmissorNfe(Protocol):
    nome: str

    async def emitir(self, dados: DadosEmissaoNfe) -> NfeEmitida: ...

    async def cancelar(self, chave_acesso: str, justificativa: str) -> None: ...
