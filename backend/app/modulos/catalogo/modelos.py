"""Tabelas do catálogo (doc 04 §3). Campos técnicos pesquisados no mercado de correias
industriais — versão inicial a ser refinada com o cliente."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.nucleo.banco import Base, ComDatasMixin, DataHoraUTC


class Aplicacao(StrEnum):
    INDUSTRIAL = "INDUSTRIAL"
    AGRICOLA = "AGRICOLA"
    AUTOMOTIVA = "AUTOMOTIVA"
    LINHA_BRANCA = "LINHA_BRANCA"
    OUTRA = "OUTRA"


class TipoMedidaComprimento(StrEnum):
    INTERNO = "INTERNO"  # Li
    PRIMITIVO = "PRIMITIVO"  # Lp / Ld (referência)
    EXTERNO = "EXTERNO"  # La


class UnidadeComercial(StrEnum):
    UN = "UN"
    PC = "PC"
    JG = "JG"


class Categoria(ComDatasMixin, Base):
    __tablename__ = "categorias"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), unique=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    descricao: Mapped[str | None] = mapped_column(String(500))
    ordem: Mapped[int] = mapped_column(default=0)
    eh_ativo: Mapped[bool] = mapped_column(default=True)


class Marca(ComDatasMixin, Base):
    __tablename__ = "marcas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), unique=True)
    eh_ativo: Mapped[bool] = mapped_column(default=True)


class Produto(ComDatasMixin, Base):
    __tablename__ = "produtos"
    __table_args__ = (
        # Integridade do estoque garantida também pelo banco (RN-EST-01).
        CheckConstraint("estoque_fisico >= 0", name="estoque_fisico_nao_negativo"),
        CheckConstraint("estoque_reservado >= 0", name="estoque_reservado_nao_negativo"),
        CheckConstraint("estoque_reservado <= estoque_fisico", name="reservado_ate_fisico"),
        CheckConstraint("estoque_minimo >= 0", name="estoque_minimo_nao_negativo"),
        CheckConstraint("preco_venda_centavos > 0", name="preco_venda_positivo"),
        CheckConstraint("preco_custo_centavos >= 0", name="preco_custo_nao_negativo"),
        CheckConstraint(
            "preco_promocional_centavos IS NULL OR (preco_promocional_centavos > 0 "
            "AND preco_promocional_centavos < preco_venda_centavos)",
            name="promocao_menor_que_preco",
        ),
        # RN-PRO-05: frete depende de peso e dimensões.
        CheckConstraint(
            "peso_gramas > 0 AND embalagem_altura_mm > 0 AND embalagem_largura_mm > 0 "
            "AND embalagem_comprimento_mm > 0",
            name="logistica_obrigatoria",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    # Identificação
    sku: Mapped[str] = mapped_column(String(40), unique=True)
    nome: Mapped[str] = mapped_column(String(150))
    slug: Mapped[str] = mapped_column(String(200), unique=True)
    descricao: Mapped[str | None] = mapped_column(Text)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categorias.id"), index=True)
    marca_id: Mapped[int] = mapped_column(ForeignKey("marcas.id"), index=True)
    codigo_fabricante: Mapped[str | None] = mapped_column(String(60), index=True)
    referencias_cruzadas: Mapped[str | None] = mapped_column(String(500))
    gtin_ean: Mapped[str | None] = mapped_column(String(14))
    aplicacao: Mapped[str] = mapped_column(String(20), default=Aplicacao.INDUSTRIAL)

    # Especificação técnica
    perfil: Mapped[str | None] = mapped_column(String(20), index=True)
    comprimento_mm: Mapped[int | None] = mapped_column(index=True)
    tipo_medida_comprimento: Mapped[str | None] = mapped_column(String(10))
    largura_mm: Mapped[float | None]
    altura_mm: Mapped[float | None]
    passo_mm: Mapped[float | None]
    numero_dentes: Mapped[int | None]
    numero_nervuras: Mapped[int | None]
    numero_bandas: Mapped[int | None]
    material: Mapped[str | None] = mapped_column(String(60))
    material_cordonel: Mapped[str | None] = mapped_column(String(60))
    temperatura_min_c: Mapped[int | None]
    temperatura_max_c: Mapped[int | None]
    velocidade_max_ms: Mapped[float | None]
    resistente_oleo: Mapped[bool] = mapped_column(default=False)
    resistente_calor: Mapped[bool] = mapped_column(default=False)
    antiestatica: Mapped[bool] = mapped_column(default=False)
    norma_tecnica: Mapped[str | None] = mapped_column(String(60))
    especificacoes_extras: Mapped[dict[str, str] | None] = mapped_column(JSON)

    # Fiscal (NF-e)
    ncm: Mapped[str] = mapped_column(String(8))
    cest: Mapped[str | None] = mapped_column(String(7))
    origem_mercadoria: Mapped[int] = mapped_column(default=0)
    unidade_comercial: Mapped[str] = mapped_column(String(6), default=UnidadeComercial.UN)

    # Logística (frete)
    peso_gramas: Mapped[int]
    embalagem_altura_mm: Mapped[int]
    embalagem_largura_mm: Mapped[int]
    embalagem_comprimento_mm: Mapped[int]

    # Comercial (valores em centavos — ADR-08)
    preco_custo_centavos: Mapped[int]
    preco_venda_centavos: Mapped[int]
    preco_promocional_centavos: Mapped[int | None]
    promocao_inicio_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    promocao_fim_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)

    # Estoque — alterado SOMENTE pelo serviço de estoque (RN-EST-02)
    estoque_fisico: Mapped[int] = mapped_column(default=0)
    estoque_reservado: Mapped[int] = mapped_column(default=0)
    estoque_minimo: Mapped[int] = mapped_column(default=0)
    localizacao_estoque: Mapped[str | None] = mapped_column(String(40))

    eh_ativo: Mapped[bool] = mapped_column(default=True, index=True)
    eh_destaque: Mapped[bool] = mapped_column(default=False)

    categoria: Mapped[Categoria] = relationship(lazy="raise")
    marca: Mapped[Marca] = relationship(lazy="raise")
    imagens: Mapped[list["ImagemProduto"]] = relationship(
        back_populates="produto",
        order_by="(ImagemProduto.eh_principal.desc(), ImagemProduto.ordem, ImagemProduto.id)",
        cascade="all, delete-orphan",
        lazy="raise",
    )

    @property
    def estoque_disponivel(self) -> int:
        """RN-EST-01: disponível = físico − reservado."""
        return self.estoque_fisico - self.estoque_reservado

    @property
    def abaixo_do_minimo(self) -> bool:
        return self.estoque_disponivel < self.estoque_minimo


class ImagemProduto(ComDatasMixin, Base):
    __tablename__ = "imagens_produto"

    id: Mapped[int] = mapped_column(primary_key=True)
    produto_id: Mapped[int] = mapped_column(
        ForeignKey("produtos.id", ondelete="CASCADE"), index=True
    )
    arquivo: Mapped[str] = mapped_column(String(100), unique=True)
    texto_alternativo: Mapped[str] = mapped_column(String(200))
    ordem: Mapped[int] = mapped_column(default=0)
    eh_principal: Mapped[bool] = mapped_column(default=False)

    produto: Mapped[Produto] = relationship(back_populates="imagens", lazy="raise")

    @property
    def url(self) -> str:
        return f"/imagens/produtos/{self.arquivo}"
