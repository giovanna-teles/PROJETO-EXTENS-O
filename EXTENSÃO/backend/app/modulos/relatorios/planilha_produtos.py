"""Importação e exportação de produtos por planilha (RF-ADM-05) — Excel (.xlsx) ou CSV.

Regras (pendência P-24 — confirmar com a PO):
- A planilha exportada é o modelo da importação (mesmas colunas).
- SKU existente = ATUALIZA; SKU novo = CRIA. Célula vazia numa atualização mantém o valor atual.
- Categoria e marca são procuradas pelo NOME e precisam existir (não são criadas sozinhas).
- Estoque NÃO é importado: só muda por movimentação registrada (RN-EST-02).
- Tudo ou nada: com qualquer erro, nada é gravado e o sistema mostra os erros linha a linha.
  A "prévia" valida sem gravar.
"""

import csv
import io
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

import anyio
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.catalogo import servico_admin
from app.modulos.catalogo.esquemas import ProdutoEntrada
from app.modulos.catalogo.modelos import Categoria, Marca, Produto
from app.modulos.relatorios.exportar import _texto_seguro
from app.modulos.usuarios.modelos import Usuario
from app.nucleo.erros import DadosInvalidosErro, traduzir_erro_validacao
from app.nucleo.requisicao import ContextoRequisicao

TAMANHO_MAXIMO = 5 * 1024 * 1024
MAXIMO_LINHAS = 5000

# (campo, título na planilha, tipo)
COLUNAS: tuple[tuple[str, str, str], ...] = (
    ("sku", "SKU", "texto"), ("nome", "Nome", "texto"), ("categoria", "Categoria", "texto"),
    ("marca", "Marca", "texto"), ("descricao", "Descrição", "texto"),
    ("codigo_fabricante", "Código do fabricante", "texto"), ("perfil", "Perfil", "texto"),
    ("comprimento_mm", "Comprimento (mm)", "inteiro"), ("largura_mm", "Largura (mm)", "decimal"),
    ("altura_mm", "Altura (mm)", "decimal"), ("ncm", "NCM", "texto"), ("cest", "CEST", "texto"),
    ("origem_mercadoria", "Origem da mercadoria", "inteiro"),
    ("peso_gramas", "Peso (g)", "inteiro"),
    ("embalagem_altura_mm", "Embalagem: altura (mm)", "inteiro"),
    ("embalagem_largura_mm", "Embalagem: largura (mm)", "inteiro"),
    ("embalagem_comprimento_mm", "Embalagem: comprimento (mm)", "inteiro"),
    ("preco_custo_centavos", "Preço de custo (R$)", "reais"),
    ("preco_venda_centavos", "Preço de venda (R$)", "reais"),
    ("estoque_minimo", "Estoque mínimo", "inteiro"), ("eh_ativo", "Ativo (Sim/Não)", "booleano"),
)  # fmt: skip
SO_LEITURA = (("estoque_fisico", "Estoque físico (só leitura)"),)


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().replace("_", " ").split())


TITULOS = {_normalizar(t): c for c, t, _ in COLUNAS} | {_normalizar(c): c for c, _, _ in COLUNAS}
TIPOS = {c: tipo for c, _, tipo in COLUNAS}


# ------------------------------------------------------------------------------- exportação


def _reais(centavos: int) -> str:
    return f"{centavos / 100:.2f}".replace(".", ",")


async def exportar(db: AsyncSession, formato: str) -> bytes:
    linhas = await db.execute(
        select(Produto, Categoria.nome, Marca.nome)
        .join(Categoria, Categoria.id == Produto.categoria_id)
        .join(Marca, Marca.id == Produto.marca_id)
        .order_by(Produto.sku)
    )
    dados: list[list[Any]] = []
    for p, categoria, marca in linhas:
        valores = {"categoria": categoria, "marca": marca}
        linha: list[Any] = []
        for campo, _, tipo in COLUNAS:
            valor = valores[campo] if campo in valores else getattr(p, campo)
            if tipo == "reais":
                valor = int(valor or 0) / 100 if formato == "xlsx" else _reais(int(valor or 0))
            elif tipo == "booleano":
                valor = "Sim" if valor else "Não"
            elif tipo == "texto" and isinstance(valor, str):
                valor = _texto_seguro(valor)
            linha.append(valor)
        linha.append(p.estoque_fisico)
        dados.append(linha)
    titulos = [t for _, t, _ in COLUNAS] + [t for _, t in SO_LEITURA]
    if formato == "csv":
        saida = io.StringIO()
        escritor = csv.writer(saida, delimiter=";", lineterminator="\r\n")
        escritor.writerow(titulos)
        escritor.writerows(["" if v is None else v for v in linha] for linha in dados)
        return ("﻿" + saida.getvalue()).encode("utf-8")
    planilha = Workbook()
    aba = planilha.active
    assert aba is not None  # noqa: S101
    aba.title = "Produtos"
    aba.append(titulos)
    for celula in aba[1]:
        celula.font = Font(bold=True, color="FFFFFF")
        celula.fill = PatternFill("solid", fgColor="1E4FD8")
    for linha in dados:
        aba.append(linha)
    aba.freeze_panes = "B2"
    for indice, titulo in enumerate(titulos, start=1):
        aba.column_dimensions[get_column_letter(indice)].width = max(len(titulo) + 2, 12)
    saida_bytes = io.BytesIO()
    planilha.save(saida_bytes)
    return saida_bytes.getvalue()


# ------------------------------------------------------------------------------- importação


@dataclass
class ErroLinha:
    linha: int
    sku: str
    mensagens: list[str]


@dataclass
class ResultadoImportacao:
    total_linhas: int = 0
    novos: int = 0
    atualizados: int = 0
    erros: list[ErroLinha] = field(default_factory=list)
    aplicado: bool = False


def _ler_arquivo(conteudo: bytes, nome: str) -> list[list[Any]]:
    if nome.lower().endswith(".xlsx"):
        try:
            planilha = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
        except Exception as erro:  # arquivo corrompido ou não é xlsx
            raise DadosInvalidosErro("Não foi possível ler a planilha Excel (.xlsx).") from erro
        aba = planilha.worksheets[0]
        return [list(linha) for linha in aba.iter_rows(values_only=True)]
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = conteudo.decode("cp1252")
    separador = (
        ";" if texto.split("\n", 1)[0].count(";") >= texto.split("\n", 1)[0].count(",") else ","
    )
    return [list(linha) for linha in csv.reader(io.StringIO(texto), delimiter=separador)]


def _vazio(valor: Any) -> bool:
    return valor is None or (isinstance(valor, str) and not valor.strip())


def _converter(campo: str, valor: Any) -> Any:
    tipo = TIPOS[campo]
    if tipo == "texto":
        texto = str(valor).strip()
        if campo in ("ncm", "cest") and isinstance(valor, float):
            texto = str(int(valor))
        return texto.lstrip("'")
    if tipo == "booleano":
        texto = _normalizar(str(valor))
        if texto in ("sim", "s", "1", "true", "verdadeiro", "ativo"):
            return True
        if texto in ("nao", "n", "0", "false", "falso", "inativo"):
            return False
        raise ValueError("use Sim ou Não")
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        numero = Decimal(str(valor))
    else:
        texto = str(valor).strip().replace("R$", "").replace(" ", "")
        if "," in texto:  # formato brasileiro: 1.234,56
            texto = texto.replace(".", "").replace(",", ".")
        try:
            numero = Decimal(texto)
        except InvalidOperation as erro:
            raise ValueError("número inválido") from erro
    if tipo == "reais":
        return int((numero * 100).to_integral_value())
    if tipo == "inteiro":
        if numero != numero.to_integral_value():
            raise ValueError("deve ser um número inteiro")
        return int(numero)
    return float(numero)


def _campos_existentes(produto: Produto) -> dict[str, Any]:
    return {campo: getattr(produto, campo) for campo in ProdutoEntrada.model_fields}


@dataclass
class _Contexto:
    cabecalho: list[str | None]
    categorias: dict[str, int]
    marcas: dict[str, int]
    existentes: dict[str, Produto]
    vistos: set[str] = field(default_factory=set)


def _titulo(campo: str) -> str:
    nomes = {"categoria_id": "Categoria", "marca_id": "Marca"}
    return nomes.get(campo) or next((t for c, t, _ in COLUNAS if c == campo), campo)


def _montar_dados(
    celulas: dict[str, Any], existente: Produto | None, ctx: _Contexto, mensagens: list[str]
) -> dict[str, Any]:
    dados: dict[str, Any] = _campos_existentes(existente) if existente else {}
    for campo, valor in celulas.items():
        if campo in ("categoria", "marca"):
            tabela = ctx.categorias if campo == "categoria" else ctx.marcas
            encontrado = tabela.get(_normalizar(str(valor)))
            if encontrado is None:
                mensagens.append(f"{campo.capitalize()} “{valor}” não cadastrada.")
            else:
                dados[f"{campo}_id"] = encontrado
            continue
        try:
            dados[campo] = _converter(campo, valor)
        except ValueError as erro:
            mensagens.append(f"{_titulo(campo)}: {erro}.")
    return dados


def _processar_linha(
    numero: int, valores: list[Any], ctx: _Contexto
) -> tuple[ErroLinha | None, tuple[int | None, ProdutoEntrada] | None]:
    celulas = {c: v for c, v in zip(ctx.cabecalho, valores, strict=False) if c and not _vazio(v)}
    sku = str(celulas.get("sku", "")).strip()
    if not sku:
        return ErroLinha(numero, "", ["SKU: obrigatório."]), None
    mensagens: list[str] = []
    if sku.upper() in ctx.vistos:
        mensagens.append("SKU repetido na planilha.")
    ctx.vistos.add(sku.upper())
    existente = ctx.existentes.get(sku.upper())
    dados = _montar_dados(celulas, existente, ctx, mensagens)
    if mensagens:
        return ErroLinha(numero, sku, mensagens), None
    try:
        entrada = ProdutoEntrada.model_validate(dados)
    except ValidationError as erro:
        for e in erro.errors():
            campo = str(e["loc"][0]) if e["loc"] else ""
            mensagens.append(f"{_titulo(campo)}: {traduzir_erro_validacao(dict(e))}")
        return ErroLinha(numero, sku, mensagens), None
    return None, (existente.id if existente else None, entrada)


async def importar(
    db: AsyncSession, admin: Usuario, conteudo: bytes, nome_arquivo: str, simular: bool,
    ctx: ContextoRequisicao,
) -> ResultadoImportacao:  # fmt: skip
    if len(conteudo) > TAMANHO_MAXIMO:
        raise DadosInvalidosErro("A planilha deve ter no máximo 5 MB.")
    if not nome_arquivo.lower().endswith((".xlsx", ".csv")):
        raise DadosInvalidosErro("Envie a planilha em Excel (.xlsx) ou CSV.")
    linhas = await anyio.to_thread.run_sync(_ler_arquivo, conteudo, nome_arquivo)
    linhas = [x for x in linhas if any(not _vazio(v) for v in x)]
    if not linhas:
        raise DadosInvalidosErro("A planilha está vazia.")
    if len(linhas) - 1 > MAXIMO_LINHAS:
        raise DadosInvalidosErro(f"Importe no máximo {MAXIMO_LINHAS} produtos por vez.")
    contexto = _Contexto(
        cabecalho=[TITULOS.get(_normalizar(str(t or ""))) for t in linhas[0]],
        categorias={_normalizar(c.nome): c.id for c in await db.scalars(select(Categoria))},
        marcas={_normalizar(m.nome): m.id for m in await db.scalars(select(Marca))},
        existentes={p.sku.upper(): p for p in await db.scalars(select(Produto))},
    )
    if "sku" not in contexto.cabecalho:
        raise DadosInvalidosErro(
            "A primeira linha deve ter os títulos das colunas, incluindo “SKU”. "
            "Use a planilha exportada como modelo."
        )
    resultado = ResultadoImportacao(total_linhas=len(linhas) - 1)
    validos: list[tuple[int | None, ProdutoEntrada]] = []  # (id do existente, dados)
    for numero, valores in enumerate(linhas[1:], start=2):
        erro, valido = _processar_linha(numero, valores, contexto)
        if erro:
            resultado.erros.append(erro)
        if valido:
            validos.append(valido)
    resultado.novos = sum(1 for produto_id, _ in validos if produto_id is None)
    resultado.atualizados = len(validos) - resultado.novos
    if simular or resultado.erros:
        return resultado
    admin_id = admin.id
    for produto_id, entrada in validos:
        if produto_id is None:
            await servico_admin.criar_produto(db, entrada, admin_id, ctx)
        else:
            await servico_admin.atualizar_produto(db, produto_id, entrada, admin_id, ctx)
    resultado.aplicado = True
    return resultado
