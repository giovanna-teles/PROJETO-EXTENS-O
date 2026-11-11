"""Fábricas de dados de teste do catálogo."""

from io import BytesIO
from itertools import count
from typing import Any

from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.texto import gerar_slug
from app.modulos.catalogo.modelos import Categoria, Marca, Produto
from app.modulos.estoque.modelos import TipoMovimentacao
from app.modulos.estoque.servico import movimentar

_sequencia = count(1)


async def criar_categoria(db: AsyncSession, nome: str | None = None, **extra: Any) -> Categoria:
    nome = nome or f"Categoria {next(_sequencia)}"
    categoria = Categoria(nome=nome, slug=gerar_slug(nome), **extra)
    db.add(categoria)
    await db.flush()
    return categoria


async def criar_marca(db: AsyncSession, nome: str | None = None, **extra: Any) -> Marca:
    marca = Marca(nome=nome or f"Marca {next(_sequencia)}", **extra)
    db.add(marca)
    await db.flush()
    return marca


async def criar_produto(
    db: AsyncSession,
    *,
    categoria: Categoria | None = None,
    marca: Marca | None = None,
    estoque: int = 0,
    **campos: Any,
) -> Produto:
    numero = next(_sequencia)
    categoria = categoria or await criar_categoria(db)
    marca = marca or await criar_marca(db)
    dados: dict[str, Any] = {
        "sku": f"SKU-{numero}",
        "nome": f"Correia teste {numero}",
        "ncm": "40103200",
        "peso_gramas": 200,
        "embalagem_altura_mm": 50,
        "embalagem_largura_mm": 200,
        "embalagem_comprimento_mm": 200,
        "preco_custo_centavos": 2000,
        "preco_venda_centavos": 5000,
    }
    dados.update(campos)
    produto = Produto(
        categoria_id=categoria.id,
        marca_id=marca.id,
        slug=gerar_slug(f"{dados['nome']}-{dados['sku']}"),
        **dados,
    )
    db.add(produto)
    await db.flush()
    if estoque:
        await movimentar(db, produto.id, TipoMovimentacao.ENTRADA, estoque)
    await db.commit()
    return produto


async def criar_tabela_frete(db: AsyncSession) -> None:
    """Econômico (todas as UFs + preço especial em SP) e Expresso, até 1 kg e até 10 kg."""
    from app.modulos.frete.modelos import FaixaFrete  # noqa: PLC0415

    db.add_all(
        [
            FaixaFrete(servico="Econômico", uf="*", peso_maximo_gramas=1000, preco_centavos=2000,
                       prazo_dias_uteis=8),
            FaixaFrete(servico="Econômico", uf="*", peso_maximo_gramas=10000, preco_centavos=3500,
                       prazo_dias_uteis=9),
            FaixaFrete(servico="Econômico", uf="SP", peso_maximo_gramas=10000, preco_centavos=1500,
                       prazo_dias_uteis=3),
            FaixaFrete(servico="Expresso", uf="*", peso_maximo_gramas=1000, preco_centavos=4000,
                       prazo_dias_uteis=2),
        ]
    )  # fmt: skip
    await db.commit()


def imagem_png(largura: int = 40, altura: int = 30, cor: str = "blue") -> bytes:
    saida = BytesIO()
    Image.new("RGB", (largura, altura), cor).save(saida, format="PNG")
    return saida.getvalue()


def dados_produto(categoria_id: int, marca_id: int, **sobrescrever: Any) -> dict[str, Any]:
    """Corpo JSON válido para POST/PUT /admin/produtos."""
    dados: dict[str, Any] = {
        "sku": "elc-a32",
        "nome": "Correia em V Clássica A32",
        "categoria_id": categoria_id,
        "marca_id": marca_id,
        "perfil": "A",
        "comprimento_mm": 813,
        "tipo_medida_comprimento": "INTERNO",
        "largura_mm": 13,
        "altura_mm": 8,
        "ncm": "4010.32.00",
        "peso_gramas": 150,
        "embalagem_altura_mm": 50,
        "embalagem_largura_mm": 200,
        "embalagem_comprimento_mm": 200,
        "preco_custo_centavos": 1700,
        "preco_venda_centavos": 2890,
        "estoque_minimo": 5,
        "especificacoes_extras": {"Cor": "Preta"},
    }
    dados.update(sobrescrever)
    return dados
