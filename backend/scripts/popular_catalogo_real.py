"""Catálogo REAL da loja: correias planas de poliamida vendidas por metro (sob medida).

Chamado por `scripts.popular_dados_demo` (é o padrão; o catálogo fictício de demonstração só
entra com CATALOGO_DEMO=true, usado nos testes E2E e de carga). Só executa com o catálogo vazio.

Fotos em `scripts/catalogo_real/<arquivo>.jpg`. Nomes, construção e medidas das etiquetas vieram
da pasta "CADASTRO PRODUTOS". PREÇOS, CUSTOS E ESTOQUES SÃO ESTIMATIVAS DE MERCADO — conferir e
ajustar no painel (Admin → Produtos). NCM 4010.39.00 (outras correias de transmissão) — VALIDAR
com o contador antes de emitir NF-e (RN-NFE-04).
"""

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select

from app.compartilhado.texto import gerar_slug
from app.modulos.catalogo.cache import cache_catalogo
from app.modulos.catalogo.imagens import salvar_imagem
from app.modulos.catalogo.modelos import Categoria, ImagemProduto, Marca, Produto
from app.modulos.estoque.modelos import TipoMovimentacao
from app.modulos.estoque.servico import movimentar
from app.nucleo.banco import obter_fabrica_sessoes
from app.nucleo.config import obter_configuracoes

PASTA_FOTOS = Path(__file__).parent / "catalogo_real"
CATEGORIA = (
    "Correias Planas",
    "Correias planas de poliamida (núcleo de alta tração) com coberturas de borracha, tecido "
    "ou couro, para transmissão de potência e transporte leve. Vendidas por metro, sob medida.",
)
MARCA = "Elicibelts"
LARGURA_BASE_MM = 60
ESTOQUE_INICIAL_METROS = 20


@dataclass(frozen=True)
class CorreiaPlana:
    codigo: str
    construcao: str  # camadas: face superior / núcleo / face inferior
    descricao: str
    preco_metro: float  # R$ por metro linear, largura até LARGURA_BASE_MM
    custo_metro: float
    peso_metro_g: int
    foto: str
    espessura_mm: float | None = None
    medida_etiqueta: str | None = None  # peça fotografada (comprimento x largura, mm)


CORREIAS = [
    CorreiaPlana(
        "CT-40", "Borracha / poliamida / borracha",
        "Correia plana robusta de 4 mm, com núcleo de poliamida e cobertura de borracha nas "
        "duas faces: alta aderência e tração para transmissões de potência pesadas.",
        165.0, 95.0, 330, "ct-40.jpg", espessura_mm=4.0, medida_etiqueta="2510 x 60 mm",
    ),
    CorreiaPlana(
        "TT14", "Tecido / poliamida / tecido",
        "Correia plana com núcleo de poliamida e tecido nas duas faces: baixo atrito e "
        "funcionamento silencioso, ideal para dobradeiras, máquinas têxteis e de papel.",
        98.0, 55.0, 180, "tt14.jpg", medida_etiqueta="3900 x 60 mm",
    ),
    CorreiaPlana(
        "S3", "Borracha / poliamida / borracha",
        "Correia plana com cobertura de borracha nas duas faces sobre núcleo de poliamida: boa "
        "aderência nas polias e transmissão estável para equipamentos industriais em geral.",
        120.0, 68.0, 240, "s3.jpg", medida_etiqueta="1040 x 55 mm",
    ),
    CorreiaPlana(
        "EB18TT", "Tecido / poliamida / tecido",
        "Correia plana branca com tecido nas duas faces sobre núcleo de poliamida: superfície "
        "limpa e de baixo atrito, indicada para máquinas de embalagem e transporte leve.",
        135.0, 76.0, 220, "eb18tt.jpg",
    ),
    CorreiaPlana(
        "P18PN", "Cobertura preta texturizada / poliamida",
        "Correia plana preta com superfície texturizada sobre núcleo de poliamida: aderência "
        "para tração e transporte de peças, com dorso de baixo atrito.",
        140.0, 79.0, 260, "p18pn.jpg",
    ),
    CorreiaPlana(
        "KK10", "Couro / poliamida / couro",
        "Correia plana com couro nas duas faces sobre núcleo de poliamida: excelente aderência "
        "e flexibilidade, tradicional em transmissões de máquinas operatrizes.",
        115.0, 65.0, 230, "kk10.jpg",
    ),
    CorreiaPlana(
        "K20", "Couro / poliamida / tecido",
        "Correia plana com couro na face de tração e tecido no dorso, sobre núcleo de "
        "poliamida: alta aderência nas polias e dorso de baixo atrito.",
        155.0, 88.0, 300, "k20.jpg",
    ),
    CorreiaPlana(
        "TB10", "Tecido / filme de poliamida / borracha",
        "Correia plana com filme de poliamida entre tecido e borracha: face de borracha para "
        "tração e dorso de tecido de baixo atrito.",
        105.0, 59.0, 200, "tb10.jpg",
    ),
]  # fmt: skip


def _especificacoes(c: CorreiaPlana) -> dict[str, str]:
    extras = {
        "Construção": c.construcao,
        "Venda": "Por metro linear (a quantidade é em metros)",
        "Largura": f"Sob medida — preço base para até {LARGURA_BASE_MM} mm",
        "Emenda": "Sob consulta",
    }
    if c.medida_etiqueta:
        extras["Medida da peça da foto"] = c.medida_etiqueta
    return extras


async def popular() -> int:
    pasta_imagens = obter_configuracoes().pasta_imagens / "produtos"
    async with obter_fabrica_sessoes()() as db:
        if await db.scalar(select(func.count(Categoria.id))):
            print("Catálogo já possui dados — nada foi alterado.")
            return 0

        nome_categoria, descricao_categoria = CATEGORIA
        categoria = Categoria(
            nome=nome_categoria, slug=gerar_slug(nome_categoria), descricao=descricao_categoria
        )
        marca = Marca(nome=MARCA)
        db.add_all([categoria, marca])
        await db.flush()

        for ordem, c in enumerate(CORREIAS):
            nome = f"Correia Plana de Poliamida {c.codigo} (por metro)"
            produto = Produto(
                sku=f"ELC-{c.codigo}".upper(),
                nome=nome,
                slug=gerar_slug(f"correia plana poliamida {c.codigo}"),
                descricao=f"{c.descricao} Construção: {c.construcao.lower()}.",
                categoria_id=categoria.id,
                marca_id=marca.id,
                codigo_fabricante=c.codigo,
                perfil="Plana",
                altura_mm=c.espessura_mm,
                material="Poliamida",
                temperatura_min_c=-20,
                temperatura_max_c=80,
                especificacoes_extras=_especificacoes(c),
                ncm="40103900",
                peso_gramas=c.peso_metro_g,
                embalagem_altura_mm=80,
                embalagem_largura_mm=250,
                embalagem_comprimento_mm=250,
                preco_custo_centavos=round(c.custo_metro * 100),
                preco_venda_centavos=round(c.preco_metro * 100),
                estoque_minimo=5,
                eh_destaque=ordem < 4,
            )
            db.add(produto)
            await db.flush()
            arquivo = await salvar_imagem((PASTA_FOTOS / c.foto).read_bytes(), pasta_imagens)
            db.add(
                ImagemProduto(
                    produto_id=produto.id, arquivo=arquivo, texto_alternativo=nome,
                    ordem=0, eh_principal=True,
                )
            )  # fmt: skip
            await movimentar(
                db, produto.id, TipoMovimentacao.ENTRADA, ESTOQUE_INICIAL_METROS,
                custo_unitario_centavos=produto.preco_custo_centavos,
                documento_referencia="CARGA-INICIAL", motivo="Carga inicial (conferir)",
            )  # fmt: skip
        await db.commit()
    cache_catalogo.limpar()
    print(f"Catálogo da loja criado: {len(CORREIAS)} correias planas (preços estimados).")
    return 0
