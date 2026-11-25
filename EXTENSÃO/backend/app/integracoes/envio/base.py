from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol


@dataclass(frozen=True)
class PessoaEnvio:
    """Remetente (empresa) ou destinatário (cliente) da etiqueta."""

    nome: str
    documento: str | None  # CPF ou CNPJ
    eh_empresa: bool
    inscricao_estadual: str | None
    telefone: str | None
    email: str | None
    cep: str
    logradouro: str
    numero: str
    complemento: str | None
    bairro: str
    cidade: str
    uf: str


@dataclass(frozen=True)
class VolumeEnvio:
    peso_gramas: int
    altura_mm: int
    largura_mm: int
    comprimento_mm: int


@dataclass(frozen=True)
class ItemEnvio:
    nome: str
    quantidade: int
    valor_unitario_centavos: int


@dataclass(frozen=True)
class DadosEtiqueta:
    referencia: str  # número do pedido
    servico_codigo: str  # opção de frete escolhida no checkout (ex.: "me:1", "tabela:PAC")
    servico_nome: str
    transportadora: str
    remetente: PessoaEnvio
    destinatario: PessoaEnvio
    volume: VolumeEnvio
    itens: list[ItemEnvio]
    valor_declarado_centavos: int
    chave_nfe: str | None
    frete_cobrado_centavos: int


@dataclass(frozen=True)
class EtiquetaGerada:
    provedor: str
    id_externo: str
    transportadora: str
    servico: str
    codigo_rastreio: str | None
    url_rastreio: str | None = None
    etiqueta_url: str | None = None
    etiqueta_pdf: bytes | None = field(default=None, repr=False)
    custo_centavos: int | None = None


@dataclass(frozen=True)
class Rastreio:
    status: str  # AGUARDANDO_POSTAGEM | POSTADO | ENTREGUE | CANCELADO
    codigo_rastreio: str | None
    eventos: list[dict[str, Any]]
    postado_em: datetime | None = None
    entregue_em: datetime | None = None


class EmissorEtiquetas(Protocol):
    nome: str

    def atende(self, servico_codigo: str) -> bool:
        """A opção de frete escolhida pelo cliente pode virar etiqueta neste provedor?"""
        ...

    async def gerar(self, dados: DadosEtiqueta) -> EtiquetaGerada: ...

    async def rastrear(self, id_externo: str) -> Rastreio: ...
