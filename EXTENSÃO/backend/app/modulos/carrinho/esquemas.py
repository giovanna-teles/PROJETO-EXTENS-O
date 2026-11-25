"""Esquemas do carrinho, frete e checkout."""

from typing import Annotated

from pydantic import Field

from app.compartilhado.esquemas import EsquemaEntrada, EsquemaSaida
from app.compartilhado.validadores import Cep
from app.modulos.catalogo.esquemas import ImagemPublica
from app.modulos.pedidos.formas_pagamento import FormaDisponivel
from app.modulos.usuarios.esquemas import EnderecoSaida

MAXIMO_ITENS_DISTINTOS = 50
Quantidade = Annotated[int, Field(ge=0, le=10_000)]


class ItemEntrada(EsquemaEntrada):
    produto_id: int
    quantidade: Annotated[int, Field(ge=1, le=10_000)]


class DefinirQuantidade(EsquemaEntrada):
    quantidade: Quantidade  # 0 remove o item


class AplicarCupom(EsquemaEntrada):
    codigo: Annotated[str, Field(min_length=3, max_length=30)]


class ItensEntrada(EsquemaEntrada):
    itens: Annotated[list[ItemEntrada], Field(max_length=MAXIMO_ITENS_DISTINTOS)]


class CotarFrete(ItensEntrada):
    cep: Cep


class ItemCarrinhoSaida(EsquemaSaida):
    produto_id: int
    slug: str
    sku: str
    nome: str
    imagem: ImagemPublica | None
    quantidade_solicitada: int
    quantidade: int  # efetivamente considerada (limitada ao estoque)
    estoque_disponivel: int
    preco_venda_centavos: int
    preco_unitario_centavos: int  # vigente (com promoção, se houver)
    em_promocao: bool
    percentual_desconto_quantidade: int
    preco_final_unitario_centavos: int
    total_centavos: int
    aviso: str | None


class CupomAplicado(EsquemaSaida):
    codigo: str
    descricao: str
    desconto_centavos: int


class ResumoCarrinho(EsquemaSaida):
    itens: list[ItemCarrinhoSaida]
    quantidade_total: int
    subtotal_bruto_centavos: int
    desconto_quantidade_centavos: int
    subtotal_centavos: int
    cupom: CupomAplicado | None
    cupom_erro: str | None
    valor_produtos_centavos: int
    peso_total_gramas: int
    frete_gratis_a_partir_centavos: int | None
    falta_para_frete_gratis_centavos: int | None
    valor_minimo_pedido_centavos: int
    possui_ajustes: bool


class OpcaoFreteSaida(EsquemaSaida):
    codigo: str
    servico: str
    transportadora: str
    preco_centavos: int
    preco_original_centavos: int
    prazo_dias_uteis: int
    gratis: bool


class CheckoutEntrada(EsquemaEntrada):
    endereco_id: int | None = None
    opcao_frete: Annotated[str, Field(max_length=40)] | None = None
    forma_pagamento: Annotated[str, Field(max_length=20)] | None = None


class ResumoCheckout(EsquemaSaida):
    carrinho: ResumoCarrinho
    enderecos: list[EnderecoSaida]
    endereco: EnderecoSaida | None
    opcoes_frete: list[OpcaoFreteSaida]
    frete: OpcaoFreteSaida | None
    formas_pagamento: list[FormaDisponivel]
    forma_pagamento: FormaDisponivel | None
    desconto_pagamento_centavos: int
    total_centavos: int
    pendencias: list[str]
    pode_finalizar: bool
