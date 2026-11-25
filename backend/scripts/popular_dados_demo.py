"""Carrega categorias, marcas e produtos de DEMONSTRAÇÃO (desenvolvimento e testes E2E).

Uso (dentro da pasta backend):
    python -m uv run python -m scripts.popular_dados_demo

Por padrão carrega o CATÁLOGO REAL da loja (scripts/popular_catalogo_real.py). Os produtos
fictícios abaixo só entram com CATALOGO_DEMO=true (testes E2E e de carga).

Só executa se o catálogo estiver vazio (não duplica nem apaga nada). Medidas e perfis seguem
padrões reais de mercado; preços e estoques são fictícios. NCMs calculados pela regra da
posição 4010.3x — VALIDAR com o contador antes do uso real (RN-NFE-04).
"""

import asyncio
import os
import random
import sys
from dataclasses import dataclass, field
from datetime import timedelta

from sqlalchemy import func, select

from app.compartilhado.texto import gerar_slug
from app.integracoes.pagamento import obter_gateway
from app.modelos import Base  # noqa: F401 — registra todas as tabelas
from app.modulos.catalogo.cache import cache_catalogo
from app.modulos.catalogo.modelos import Categoria, Marca, Produto
from app.modulos.configuracoes.modelos import Configuracao
from app.modulos.configuracoes.servico import CHAVE_PAGAMENTO, ConfiguracoesPagamento
from app.modulos.estoque.modelos import TipoMovimentacao
from app.modulos.estoque.servico import movimentar
from app.modulos.frete.modelos import FaixaFrete
from app.nucleo.banco import agora_utc, obter_fabrica_sessoes, obter_motor
from scripts.popular_catalogo_real import popular as popular_catalogo_real

CATEGORIAS = [
    ("Correias em V Clássicas", "Perfis Z, A, B, C, D e E para transmissão de potência em geral."),
    (
        "Correias em V Estreitas",
        "Perfis SPZ, SPA, SPB, SPC e 3V/5V/8V: mais potência em menos espaço.",
    ),
    ("Correias em V Dentadas", "Perfis AX, BX, CX e XP: maior flexibilidade para polias pequenas."),
    ("Correias Poly-V", "Correias micro-V/ribbed (PJ, PK, PL, PM) para altas rotações."),
    ("Correias Sincronizadoras", "Correias dentadas (HTD, T, XL, L, H) para sincronismo preciso."),
    ("Correias Planas", "Correias planas para transportadores e transmissões leves."),
    ("Correias Variadoras", "Para variadores de velocidade."),
    ("Correias Hexagonais", "Duplo V, para eixos com sentidos de rotação opostos."),
    ("Correias em Banda Múltipla", "Várias correias unidas: evita vibração e tombamento."),
    ("Correias Agrícolas", "Para colheitadeiras, plantadeiras e implementos."),
]
MARCAS = ["Gates", "ContiTech", "Optibelt", "Goodyear", "Bando", "Dayco", "Mitsuboshi", "Megadyne"]


@dataclass
class Modelo:
    categoria: int  # índice em CATEGORIAS
    perfil: str
    codigo: str
    comprimento_mm: int
    medida: str
    preco_reais: float
    largura: float | None = None
    altura: float | None = None
    extras: dict[str, object] = field(default_factory=dict)


def _ncm(categoria: int, comprimento_mm: int) -> str:
    """Posição 4010.3x conforme tipo e circunferência externa (em cm)."""
    cm = comprimento_mm / 10
    if categoria == 3:  # Poly-V (nervurada)
        return "40103100" if 60 < cm <= 180 else "40103300" if 180 < cm <= 240 else "40103900"
    if categoria == 4:  # sincronizadora
        return "40103500" if 60 < cm <= 150 else "40103600" if 150 < cm <= 198 else "40103900"
    if categoria in (0, 1, 2, 8, 9):  # trapezoidais não nervuradas
        return "40103200" if 60 < cm <= 180 else "40103400" if 180 < cm <= 240 else "40103900"
    return "40103900"


V = {"A": (13, 8), "B": (17, 11), "C": (22, 14), "Z": (10, 6)}
MODELOS = [
    Modelo(0, "A", "A32", 813, "INTERNO", 28.9, *V["A"]),
    Modelo(0, "A", "A42", 1067, "INTERNO", 34.5, *V["A"]),
    Modelo(0, "A", "A55", 1397, "INTERNO", 41.9, *V["A"]),
    Modelo(0, "B", "B38", 965, "INTERNO", 39.9, *V["B"]),
    Modelo(0, "B", "B50", 1270, "INTERNO", 47.5, *V["B"]),
    Modelo(0, "B", "B68", 1727, "INTERNO", 62.9, *V["B"]),
    Modelo(0, "C", "C75", 1905, "INTERNO", 98.0, *V["C"]),
    Modelo(0, "C", "C90", 2286, "INTERNO", 119.0, *V["C"]),
    Modelo(0, "Z", "Z30", 762, "INTERNO", 22.5, *V["Z"]),
    Modelo(1, "SPZ", "SPZ1000", 1000, "PRIMITIVO", 45.0, 9.7, 8),
    Modelo(1, "SPZ", "SPZ1250", 1250, "PRIMITIVO", 52.0, 9.7, 8),
    Modelo(1, "SPA", "SPA1500", 1500, "PRIMITIVO", 74.0, 12.7, 10),
    Modelo(1, "SPA", "SPA2000", 2000, "PRIMITIVO", 92.0, 12.7, 10),
    Modelo(1, "SPB", "SPB2240", 2240, "PRIMITIVO", 138.0, 16.3, 13),
    Modelo(2, "AX", "AX40", 1016, "INTERNO", 49.9, 13, 8),
    Modelo(2, "BX", "BX55", 1397, "INTERNO", 72.0, 17, 11),
    Modelo(3, "PK", "6PK1200", 1200, "EXTERNO", 58.0, 21.4, 4.5, {"numero_nervuras": 6}),
    Modelo(3, "PK", "8PK1500", 1500, "EXTERNO", 89.0, 28.5, 4.5, {"numero_nervuras": 8}),
    Modelo(3, "PJ", "4PJ610", 610, "EXTERNO", 26.0, 9.4, 3.5, {"numero_nervuras": 4}),
    Modelo(3, "PL", "10PL1500", 1500, "EXTERNO", 165.0, 47.5, 9.5, {"numero_nervuras": 10}),
    Modelo(4, "HTD 8M", "8M-1200-30", 1200, "PRIMITIVO", 189.0, 30, 5.6,
           {"passo_mm": 8.0, "numero_dentes": 150}),
    Modelo(4, "HTD 5M", "5M-450-15", 450, "PRIMITIVO", 54.0, 15, 3.6,
           {"passo_mm": 5.0, "numero_dentes": 90}),
    Modelo(4, "T10", "T10-890-25", 890, "PRIMITIVO", 132.0, 25, 4.5,
           {"passo_mm": 10.0, "numero_dentes": 89, "material": "Poliuretano (PU)",
            "material_cordonel": "Aço"}),
    Modelo(4, "XL", "210XL037", 533, "PRIMITIVO", 31.0, 9.5, 2.3,
           {"passo_mm": 5.08, "numero_dentes": 105}),
    Modelo(4, "L", "300L100", 762, "PRIMITIVO", 68.0, 25.4, 3.6,
           {"passo_mm": 9.525, "numero_dentes": 80}),
    Modelo(5, "Plana", "PL-50X2-1000", 1000, "EXTERNO", 85.0, 50, 2),
    Modelo(6, "Variadora", "VAR-22X8-1000", 1000, "PRIMITIVO", 112.0, 22, 8),
    Modelo(7, "AA", "AA60", 1524, "INTERNO", 96.0, 13, 10),
    Modelo(8, "B", "3-B68", 1727, "INTERNO", 215.0, 58, 13, {"numero_bandas": 3}),
    Modelo(9, "HC", "HC-1120", 2845, "INTERNO", 239.0, 22, 14,
           {"resistente_oleo": True, "aplicacao": "AGRICOLA"}),
]  # fmt: skip


def _nome_singular(categoria: str) -> str:
    """'Correias em V Clássicas' -> 'Correia em V Clássica'."""
    return categoria.replace("Correias", "Correia").removesuffix("s")


async def popular() -> int:
    gerador = random.Random(2026)  # noqa: S311 — dados fictícios determinísticos, não é segurança
    async with obter_fabrica_sessoes()() as db:
        if await db.scalar(select(func.count(Categoria.id))):
            print("Catálogo já possui dados — nada foi alterado.")
            return 0

        categorias = []
        for ordem, (nome, descricao) in enumerate(CATEGORIAS):
            categoria = Categoria(
                nome=nome, slug=gerar_slug(nome), descricao=descricao, ordem=ordem
            )
            db.add(categoria)
            categorias.append(categoria)
        marcas = [Marca(nome=nome) for nome in MARCAS]
        db.add_all(marcas)
        await db.flush()

        agora = agora_utc()
        for indice, m in enumerate(MODELOS):
            marca = marcas[indice % len(marcas)]
            categoria = categorias[m.categoria]
            preco = round(m.preco_reais * 100)
            em_promocao = indice % 6 == 2
            produto = Produto(
                sku=f"ELC-{m.codigo}".upper(),
                nome=f"{_nome_singular(categoria.nome)} {m.codigo}",
                slug=gerar_slug(f"{categoria.nome} {m.codigo} elc-{m.codigo}"),
                descricao=(
                    f"Correia {m.perfil} {m.codigo} ({m.comprimento_mm} mm), marca {marca.nome}. "
                    f"{categoria.descricao}"
                ),
                categoria_id=categoria.id,
                marca_id=marca.id,
                codigo_fabricante=m.codigo,
                perfil=m.perfil,
                comprimento_mm=m.comprimento_mm,
                tipo_medida_comprimento=m.medida,
                largura_mm=m.largura,
                altura_mm=m.altura,
                material="Borracha EPDM",
                material_cordonel="Poliéster",
                temperatura_min_c=-30,
                temperatura_max_c=80,
                norma_tecnica="ISO 4184" if m.categoria in (0, 1) else None,
                ncm=_ncm(m.categoria, m.comprimento_mm),
                peso_gramas=max(60, int(m.comprimento_mm * (m.largura or 10) * 0.012)),
                embalagem_altura_mm=50,
                embalagem_largura_mm=max(150, min(400, m.comprimento_mm // 4)),
                embalagem_comprimento_mm=max(150, min(400, m.comprimento_mm // 4)),
                preco_custo_centavos=round(preco * 0.58),
                preco_venda_centavos=preco,
                preco_promocional_centavos=round(preco * 0.85) if em_promocao else None,
                promocao_fim_em=agora + timedelta(days=30) if em_promocao else None,
                estoque_minimo=5,
                localizacao_estoque=f"Prateleira {chr(65 + m.categoria)}{indice % 5 + 1}",
                eh_destaque=indice % 4 == 0,
            )
            for campo, valor in m.extras.items():  # particularidades de cada modelo
                setattr(produto, campo, valor)
            db.add(produto)
            await db.flush()
            quantidade = gerador.choice([0, 3, 8, 15, 25, 40, 60])
            if quantidade:
                await movimentar(
                    db, produto.id, TipoMovimentacao.ENTRADA, quantidade,
                    custo_unitario_centavos=produto.preco_custo_centavos,
                    documento_referencia="CARGA-INICIAL-DEMO", motivo="Carga de demonstração",
                )  # fmt: skip
        await db.commit()
    cache_catalogo.limpar()
    print(f"Catálogo de demonstração criado: {len(CATEGORIAS)} categorias, "
          f"{len(MARCAS)} marcas e {len(MODELOS)} produtos.")  # fmt: skip
    return 0


# Tabela de frete FICTÍCIA (serviço, UF, peso máx. g, preço R$, prazo dias úteis) — só para a
# demonstração funcionar; os valores reais são definidos pelo admin em Configurações.
FRETE_DEMO = [
    ("Econômico", "*", 1_000, 19.90, 8),
    ("Econômico", "*", 5_000, 29.90, 9),
    ("Econômico", "*", 30_000, 59.90, 10),
    ("Econômico", "SP", 5_000, 14.90, 4),
    ("Expresso", "*", 1_000, 34.90, 3),
    ("Expresso", "*", 5_000, 49.90, 4),
    ("Expresso", "*", 30_000, 89.90, 5),
]


async def popular_frete() -> None:
    async with obter_fabrica_sessoes()() as db:
        if await db.scalar(select(func.count(FaixaFrete.id))):
            print("Tabela de frete já possui dados — nada foi alterado.")
            return
        db.add_all(
            FaixaFrete(
                servico=servico, uf=uf, peso_maximo_gramas=peso,
                preco_centavos=round(preco * 100), prazo_dias_uteis=prazo,
            )
            for servico, uf, peso, preco, prazo in FRETE_DEMO
        )  # fmt: skip
        await db.commit()
        print(f"Tabela de frete de demonstração criada ({len(FRETE_DEMO)} faixas fictícias).")


async def popular_pagamento() -> None:
    """Formas de pagamento FICTÍCIAS: chave e conta não existem (o admin troca em Configurações)."""
    async with obter_fabrica_sessoes()() as db:
        if await db.get(Configuracao, CHAVE_PAGAMENTO):
            print("Formas de pagamento já configuradas — nada foi alterado.")
            return
        dados = ConfiguracoesPagamento(
            pix_manual_ativo=True,
            pix_chave="pix-demonstracao@elicibelts.invalid",
            pix_titular="Elicibelts (DEMONSTRAÇÃO — não pague)",
            transferencia_ativa=True,
            transferencia_instrucoes="DEMONSTRAÇÃO — Banco 000, agência 0000, conta 00000-0.",
            pix_automatico_ativo=obter_gateway() is not None,  # só com o gateway simulado
            desconto_pix_percentual=5,
        )
        db.add(Configuracao(chave=CHAVE_PAGAMENTO, valor=dados.model_dump()))
        await db.commit()
        print("Formas de pagamento de demonstração configuradas (dados fictícios).")


def _usar_catalogo_demo() -> bool:
    """O catálogo fictício só entra com CATALOGO_DEMO=true (testes E2E e de carga)."""
    return os.environ.get("CATALOGO_DEMO", "").strip().lower() in {"1", "true", "sim"}


async def _executar() -> int:
    try:
        resultado = await (popular() if _usar_catalogo_demo() else popular_catalogo_real())
        await popular_frete()
        await popular_pagamento()
        return resultado
    finally:
        await obter_motor().dispose()


def main() -> None:
    sys.exit(asyncio.run(_executar()))


if __name__ == "__main__":
    main()
