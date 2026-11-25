from dataclasses import dataclass


@dataclass(frozen=True)
class VolumeFrete:
    """Um produto do carrinho, com medidas da embalagem (mm/g) e valor unitário (seguro)."""

    produto_id: int
    quantidade: int
    peso_gramas: int
    altura_mm: int
    largura_mm: int
    comprimento_mm: int
    valor_unitario_centavos: int


@dataclass(frozen=True)
class CotacaoExterna:
    codigo: str
    servico: str
    transportadora: str
    preco_centavos: int
    prazo_dias_uteis: int
