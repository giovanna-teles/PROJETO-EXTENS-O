"""Esquemas do catálogo (admin e loja)."""

from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.compartilhado.esquemas import EsquemaEntrada, EsquemaSaida
from app.compartilhado.validadores import somente_digitos
from app.modulos.catalogo.modelos import Aplicacao, Produto, TipoMedidaComprimento, UnidadeComercial
from app.modulos.catalogo.precos import preco_atual, promocao_vigente

MAXIMO_EXTRAS = 30
TAMANHO_NOME_EXTRA = 60


def _erro(mensagem: str) -> PydanticCustomError:
    return PydanticCustomError("valor_invalido", mensagem)


def _digitos(tamanhos: tuple[int, ...], nome: str):  # type: ignore[no-untyped-def]
    def validar(valor: str) -> str:
        digitos = somente_digitos(valor)
        if len(digitos) not in tamanhos:
            raise _erro(f"{nome} deve ter {' ou '.join(map(str, tamanhos))} dígitos.")
        return digitos

    return validar


Ncm = Annotated[str, AfterValidator(_digitos((8,), "NCM"))]
Cest = Annotated[str, AfterValidator(_digitos((7,), "CEST"))]
Gtin = Annotated[str, AfterValidator(_digitos((8, 12, 13, 14), "GTIN/EAN"))]
Centavos = Annotated[int, Field(ge=0, le=100_000_000)]
Milimetros = Annotated[int, Field(gt=0, le=100_000)]
TextoOpcional60 = Annotated[str, Field(max_length=60)] | None


# ------------------------------------------------------------------------- categorias e marcas


class CategoriaEntrada(EsquemaEntrada):
    nome: Annotated[str, Field(min_length=2, max_length=80)]
    descricao: Annotated[str, Field(max_length=500)] | None = None
    ordem: Annotated[int, Field(ge=0, le=9999)] = 0
    eh_ativo: bool = True


class CategoriaSaida(EsquemaSaida):
    id: int
    nome: str
    slug: str
    descricao: str | None
    ordem: int
    eh_ativo: bool


class MarcaEntrada(EsquemaEntrada):
    nome: Annotated[str, Field(min_length=2, max_length=80)]
    eh_ativo: bool = True


class MarcaSaida(EsquemaSaida):
    id: int
    nome: str
    eh_ativo: bool


class ReferenciaSimples(EsquemaSaida):
    id: int
    nome: str


# ------------------------------------------------------------------------------------ produtos


class ProdutoEntrada(EsquemaEntrada):
    """Cadastro completo do produto. O estoque NÃO é informado aqui (só por movimentação)."""

    # Identificação
    sku: Annotated[str, Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9\-_.]+$")]
    nome: Annotated[str, Field(min_length=3, max_length=150)]
    descricao: Annotated[str, Field(max_length=5000)] | None = None
    categoria_id: int
    marca_id: int
    codigo_fabricante: TextoOpcional60 = None
    referencias_cruzadas: Annotated[str, Field(max_length=500)] | None = None
    gtin_ean: Gtin | None = None
    aplicacao: Aplicacao = Aplicacao.INDUSTRIAL

    # Especificação técnica (opcional: cada tipo de correia usa um subconjunto)
    perfil: Annotated[str, Field(max_length=20)] | None = None
    comprimento_mm: Annotated[int, Field(gt=0, le=100_000)] | None = None
    tipo_medida_comprimento: TipoMedidaComprimento | None = None
    largura_mm: Annotated[float, Field(gt=0, le=5000)] | None = None
    altura_mm: Annotated[float, Field(gt=0, le=500)] | None = None
    passo_mm: Annotated[float, Field(gt=0, le=200)] | None = None
    numero_dentes: Annotated[int, Field(gt=0, le=10_000)] | None = None
    numero_nervuras: Annotated[int, Field(gt=0, le=200)] | None = None
    numero_bandas: Annotated[int, Field(gt=0, le=50)] | None = None
    material: TextoOpcional60 = None
    material_cordonel: TextoOpcional60 = None
    temperatura_min_c: Annotated[int, Field(ge=-100, le=300)] | None = None
    temperatura_max_c: Annotated[int, Field(ge=-100, le=300)] | None = None
    velocidade_max_ms: Annotated[float, Field(gt=0, le=200)] | None = None
    resistente_oleo: bool = False
    resistente_calor: bool = False
    antiestatica: bool = False
    norma_tecnica: TextoOpcional60 = None
    especificacoes_extras: dict[str, Annotated[str, Field(max_length=200)]] | None = None

    # Fiscal (RN-PRO-06: NCM obrigatório)
    ncm: Ncm
    cest: Cest | None = None
    origem_mercadoria: Annotated[int, Field(ge=0, le=8)] = 0
    unidade_comercial: UnidadeComercial = UnidadeComercial.UN

    # Logística (RN-PRO-05: obrigatórios para o frete)
    peso_gramas: Annotated[int, Field(gt=0, le=1_000_000)]
    embalagem_altura_mm: Milimetros
    embalagem_largura_mm: Milimetros
    embalagem_comprimento_mm: Milimetros

    # Comercial (RN-PRO-01: o admin define e atualiza os preços)
    preco_custo_centavos: Centavos
    preco_venda_centavos: Annotated[int, Field(gt=0, le=100_000_000)]
    preco_promocional_centavos: Annotated[int, Field(gt=0, le=100_000_000)] | None = None
    promocao_inicio_em: datetime | None = None
    promocao_fim_em: datetime | None = None
    estoque_minimo: Annotated[int, Field(ge=0, le=1_000_000)] = 0
    localizacao_estoque: Annotated[str, Field(max_length=40)] | None = None
    eh_ativo: bool = True
    eh_destaque: bool = False

    @field_validator("sku")
    @classmethod
    def _sku_maiusculo(cls, valor: str) -> str:
        return valor.upper()

    @field_validator("especificacoes_extras")
    @classmethod
    def _limitar_extras(cls, valor: dict[str, str] | None) -> dict[str, str] | None:
        if valor and (
            len(valor) > MAXIMO_EXTRAS or any(len(chave) > TAMANHO_NOME_EXTRA for chave in valor)
        ):
            raise _erro(
                f"Máximo de {MAXIMO_EXTRAS} especificações extras, "
                f"com nomes de até {TAMANHO_NOME_EXTRA} caracteres."
            )
        return valor or None

    @field_validator("promocao_inicio_em", "promocao_fim_em")
    @classmethod
    def _com_fuso(cls, valor: datetime | None) -> datetime | None:
        if valor is not None and valor.tzinfo is None:
            return valor.replace(tzinfo=UTC)
        return valor

    @model_validator(mode="after")
    def _coerencia(self) -> Self:
        promo = self.preco_promocional_centavos
        if promo is not None and promo >= self.preco_venda_centavos:
            raise _erro("O preço promocional deve ser menor que o preço de venda.")
        if promo is None and (self.promocao_inicio_em or self.promocao_fim_em):
            raise _erro("Informe o preço promocional para definir a vigência da promoção.")
        if (
            self.promocao_inicio_em
            and self.promocao_fim_em
            and self.promocao_fim_em <= self.promocao_inicio_em
        ):
            raise _erro("O fim da promoção deve ser depois do início.")
        if (
            self.temperatura_min_c is not None
            and self.temperatura_max_c is not None
            and self.temperatura_min_c > self.temperatura_max_c
        ):
            raise _erro("A temperatura mínima não pode ser maior que a máxima.")
        return self


class ImagemSaida(EsquemaSaida):
    id: int
    url: str
    texto_alternativo: str
    eh_principal: bool


class ProdutoAdminSaida(EsquemaSaida):
    """Visão completa para o administrador (inclui custo e estoque)."""

    id: int
    sku: str
    nome: str
    slug: str
    descricao: str | None
    categoria: ReferenciaSimples
    marca: ReferenciaSimples
    codigo_fabricante: str | None
    referencias_cruzadas: str | None
    gtin_ean: str | None
    aplicacao: str
    perfil: str | None
    comprimento_mm: int | None
    tipo_medida_comprimento: str | None
    largura_mm: float | None
    altura_mm: float | None
    passo_mm: float | None
    numero_dentes: int | None
    numero_nervuras: int | None
    numero_bandas: int | None
    material: str | None
    material_cordonel: str | None
    temperatura_min_c: int | None
    temperatura_max_c: int | None
    velocidade_max_ms: float | None
    resistente_oleo: bool
    resistente_calor: bool
    antiestatica: bool
    norma_tecnica: str | None
    especificacoes_extras: dict[str, str] | None
    ncm: str
    cest: str | None
    origem_mercadoria: int
    unidade_comercial: str
    peso_gramas: int
    embalagem_altura_mm: int
    embalagem_largura_mm: int
    embalagem_comprimento_mm: int
    preco_custo_centavos: int
    preco_venda_centavos: int
    preco_promocional_centavos: int | None
    promocao_inicio_em: datetime | None
    promocao_fim_em: datetime | None
    estoque_fisico: int
    estoque_reservado: int
    estoque_disponivel: int
    estoque_minimo: int
    abaixo_do_minimo: bool
    localizacao_estoque: str | None
    eh_ativo: bool
    eh_destaque: bool
    imagens: list[ImagemSaida]
    criado_em: datetime
    atualizado_em: datetime


class ProdutoAdminResumo(EsquemaSaida):
    id: int
    sku: str
    nome: str
    categoria: ReferenciaSimples
    marca: ReferenciaSimples
    preco_venda_centavos: int
    estoque_disponivel: int
    estoque_minimo: int
    abaixo_do_minimo: bool
    eh_ativo: bool
    eh_destaque: bool


# --------------------------------------------------------------------------- loja (público)


class ImagemPublica(EsquemaSaida):
    url: str
    texto_alternativo: str


class ProdutoResumo(EsquemaSaida):
    """Cartão do produto na vitrine/catálogo. Nunca expõe custo nem dados internos."""

    id: int
    slug: str
    sku: str
    nome: str
    marca: str
    categoria: str
    categoria_slug: str
    perfil: str | None
    comprimento_mm: int | None
    preco_venda_centavos: int
    preco_atual_centavos: int
    em_promocao: bool
    estoque_disponivel: int
    imagem: ImagemPublica | None

    @classmethod
    def de_produto(cls, produto: Produto, agora: datetime) -> "ProdutoResumo":
        principal = produto.imagens[0] if produto.imagens else None
        return cls(
            id=produto.id,
            slug=produto.slug,
            sku=produto.sku,
            nome=produto.nome,
            marca=produto.marca.nome,
            categoria=produto.categoria.nome,
            categoria_slug=produto.categoria.slug,
            perfil=produto.perfil,
            comprimento_mm=produto.comprimento_mm,
            preco_venda_centavos=produto.preco_venda_centavos,
            preco_atual_centavos=preco_atual(produto, agora),
            em_promocao=promocao_vigente(produto, agora),
            estoque_disponivel=max(produto.estoque_disponivel, 0),
            imagem=ImagemPublica.model_validate(principal) if principal else None,
        )


class ProdutoDetalhe(ProdutoResumo):
    descricao: str | None
    codigo_fabricante: str | None
    referencias_cruzadas: str | None
    aplicacao: str
    tipo_medida_comprimento: str | None
    largura_mm: float | None
    altura_mm: float | None
    passo_mm: float | None
    numero_dentes: int | None
    numero_nervuras: int | None
    numero_bandas: int | None
    material: str | None
    material_cordonel: str | None
    temperatura_min_c: int | None
    temperatura_max_c: int | None
    velocidade_max_ms: float | None
    resistente_oleo: bool
    resistente_calor: bool
    antiestatica: bool
    norma_tecnica: str | None
    especificacoes_extras: dict[str, str] | None
    unidade_comercial: str
    peso_gramas: int
    promocao_fim_em: datetime | None
    imagens: list[ImagemPublica]
    # RN-DES-03: ex.: [{quantidade_minima: 10, percentual_desconto: 5}]
    faixas_desconto: list[dict[str, int]] = Field(default_factory=list)

    @classmethod
    def de_produto_completo(cls, produto: Produto, agora: datetime) -> "ProdutoDetalhe":
        resumo = ProdutoResumo.de_produto(produto, agora).model_dump()
        campos = {
            campo: getattr(produto, campo)
            for campo in cls.model_fields
            if campo not in resumo and hasattr(produto, campo)
        }
        campos["imagens"] = [ImagemPublica.model_validate(i) for i in produto.imagens]
        if not resumo["em_promocao"]:
            campos["promocao_fim_em"] = None
        return cls(**resumo, **campos)


class CategoriaVitrine(EsquemaSaida):
    nome: str
    slug: str
    descricao: str | None
    quantidade_produtos: int
    imagem: ImagemPublica | None = None  # foto de um produto da categoria (vitrine)


class Vitrine(EsquemaSaida):
    destaques: list[ProdutoResumo]
    promocoes: list[ProdutoResumo]
    categorias: list[CategoriaVitrine]


class OpcoesFiltro(EsquemaSaida):
    categorias: list[CategoriaVitrine]
    marcas: list[ReferenciaSimples]
    perfis: list[str]


Ordenacao = Literal["relevancia", "menor_preco", "maior_preco", "nome", "novidades"]
