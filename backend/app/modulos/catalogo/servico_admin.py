"""Cadastro de categorias, marcas, produtos e imagens pelo administrador (RF-ADM-03/04).

Toda escrita: valida, grava auditoria (RN-ADM-02) e limpa o cache da vitrine.
"""

from pathlib import Path
from typing import Any

from sqlalchemy import Select, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.compartilhado.esquemas import ParametrosPaginacao
from app.compartilhado.texto import gerar_slug
from app.modulos.auditoria import servico as auditoria
from app.modulos.catalogo import imagens as arquivos
from app.modulos.catalogo.cache import cache_catalogo
from app.modulos.catalogo.esquemas import CategoriaEntrada, MarcaEntrada, ProdutoEntrada
from app.modulos.catalogo.modelos import Categoria, ImagemProduto, Marca, Produto
from app.modulos.estoque.modelos import MovimentacaoEstoque
from app.nucleo.config import obter_configuracoes
from app.nucleo.erros import ConflitoErro, DadosInvalidosErro, NaoEncontradoErro, RegraNegocioErro
from app.nucleo.requisicao import ContextoRequisicao

MAXIMO_IMAGENS_POR_PRODUTO = 8


def _conflito(campo: str, mensagem: str, codigo: str) -> ConflitoErro:
    return ConflitoErro(mensagem, codigo=codigo, detalhes=[{"campo": campo, "mensagem": mensagem}])


def _pasta_imagens_produtos() -> Path:
    return obter_configuracoes().pasta_imagens / "produtos"


async def _concluir(
    db: AsyncSession,
    *,
    acao: str,
    admin_id: int,
    entidade: str,
    entidade_id: int,
    ctx: ContextoRequisicao,
    depois: dict[str, Any] | None = None,
) -> None:
    await auditoria.registrar(
        db, acao=acao, usuario_id=admin_id, entidade=entidade, entidade_id=entidade_id,
        depois=depois, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    cache_catalogo.limpar()


# ----------------------------------------------------------------------------------- categorias


async def listar_categorias(db: AsyncSession) -> list[Categoria]:
    return list(await db.scalars(select(Categoria).order_by(Categoria.ordem, Categoria.nome)))


async def _obter_categoria(db: AsyncSession, categoria_id: int) -> Categoria:
    categoria = await db.get(Categoria, categoria_id)
    if categoria is None:
        raise NaoEncontradoErro("Categoria não encontrada.")
    return categoria


async def _validar_nome_categoria(db: AsyncSession, nome: str, ignorar_id: int | None) -> str:
    slug = gerar_slug(nome, 100)
    mesmo_nome = or_(func.lower(Categoria.nome) == nome.lower(), Categoria.slug == slug)
    repetida = await db.scalar(
        select(exists().where(mesmo_nome, Categoria.id != (ignorar_id or 0)))
    )
    if repetida:
        raise _conflito("nome", "Já existe uma categoria com este nome.", "CATEGORIA_DUPLICADA")
    return slug


async def criar_categoria(
    db: AsyncSession, dados: CategoriaEntrada, admin_id: int, ctx: ContextoRequisicao
) -> Categoria:
    slug = await _validar_nome_categoria(db, dados.nome, None)
    categoria = Categoria(slug=slug, **dados.model_dump())
    db.add(categoria)
    await db.flush()
    await _concluir(db, acao="CATEGORIA_CRIADA", admin_id=admin_id, entidade="categorias",
                    entidade_id=categoria.id, ctx=ctx, depois={"nome": categoria.nome})  # fmt: skip
    return categoria


async def atualizar_categoria(
    db: AsyncSession, categoria_id: int, dados: CategoriaEntrada, admin_id: int,
    ctx: ContextoRequisicao,
) -> Categoria:  # fmt: skip
    categoria = await _obter_categoria(db, categoria_id)
    categoria.slug = await _validar_nome_categoria(db, dados.nome, categoria_id)
    for campo, valor in dados.model_dump().items():
        setattr(categoria, campo, valor)
    await _concluir(db, acao="CATEGORIA_ATUALIZADA", admin_id=admin_id, entidade="categorias",
                    entidade_id=categoria.id, ctx=ctx, depois=dados.model_dump())  # fmt: skip
    return categoria


async def remover_categoria(
    db: AsyncSession, categoria_id: int, admin_id: int, ctx: ContextoRequisicao
) -> None:
    categoria = await _obter_categoria(db, categoria_id)
    if await db.scalar(select(exists().where(Produto.categoria_id == categoria_id))):
        raise RegraNegocioErro(
            "Esta categoria possui produtos. Mova os produtos ou desative a categoria.",
            codigo="CATEGORIA_EM_USO",
        )
    await db.delete(categoria)
    await _concluir(db, acao="CATEGORIA_REMOVIDA", admin_id=admin_id, entidade="categorias",
                    entidade_id=categoria_id, ctx=ctx)  # fmt: skip


# --------------------------------------------------------------------------------------- marcas


async def listar_marcas(db: AsyncSession) -> list[Marca]:
    return list(await db.scalars(select(Marca).order_by(Marca.nome)))


async def _obter_marca(db: AsyncSession, marca_id: int) -> Marca:
    marca = await db.get(Marca, marca_id)
    if marca is None:
        raise NaoEncontradoErro("Marca não encontrada.")
    return marca


async def _validar_nome_marca(db: AsyncSession, nome: str, ignorar_id: int | None) -> None:
    if await db.scalar(
        select(
            exists().where(func.lower(Marca.nome) == nome.lower(), Marca.id != (ignorar_id or 0))
        )
    ):
        raise _conflito("nome", "Já existe uma marca com este nome.", "MARCA_DUPLICADA")


async def criar_marca(
    db: AsyncSession, dados: MarcaEntrada, admin_id: int, ctx: ContextoRequisicao
) -> Marca:
    await _validar_nome_marca(db, dados.nome, None)
    marca = Marca(**dados.model_dump())
    db.add(marca)
    await db.flush()
    await _concluir(db, acao="MARCA_CRIADA", admin_id=admin_id, entidade="marcas",
                    entidade_id=marca.id, ctx=ctx, depois={"nome": marca.nome})  # fmt: skip
    return marca


async def atualizar_marca(
    db: AsyncSession, marca_id: int, dados: MarcaEntrada, admin_id: int, ctx: ContextoRequisicao
) -> Marca:
    marca = await _obter_marca(db, marca_id)
    await _validar_nome_marca(db, dados.nome, marca_id)
    for campo, valor in dados.model_dump().items():
        setattr(marca, campo, valor)
    await _concluir(db, acao="MARCA_ATUALIZADA", admin_id=admin_id, entidade="marcas",
                    entidade_id=marca.id, ctx=ctx, depois=dados.model_dump())  # fmt: skip
    return marca


async def remover_marca(
    db: AsyncSession, marca_id: int, admin_id: int, ctx: ContextoRequisicao
) -> None:
    marca = await _obter_marca(db, marca_id)
    if await db.scalar(select(exists().where(Produto.marca_id == marca_id))):
        raise RegraNegocioErro(
            "Esta marca possui produtos. Desative a marca em vez de removê-la.",
            codigo="MARCA_EM_USO",
        )
    await db.delete(marca)
    await _concluir(db, acao="MARCA_REMOVIDA", admin_id=admin_id, entidade="marcas",
                    entidade_id=marca_id, ctx=ctx)  # fmt: skip


# ------------------------------------------------------------------------------------- produtos


def _consulta_admin() -> Select[Produto]:
    return select(Produto).options(
        joinedload(Produto.categoria), joinedload(Produto.marca), selectinload(Produto.imagens)
    )


async def obter_produto(db: AsyncSession, produto_id: int) -> Produto:
    produto: Produto | None = await db.scalar(
        _consulta_admin().where(Produto.id == produto_id).execution_options(populate_existing=True)
    )
    if produto is None:
        raise NaoEncontradoErro("Produto não encontrado.")
    return produto


async def listar_produtos(
    db: AsyncSession,
    paginacao: ParametrosPaginacao,
    *,
    busca: str | None = None,
    categoria_id: int | None = None,
    marca_id: int | None = None,
    situacao: str = "todos",
    somente_estoque_baixo: bool = False,
) -> tuple[list[Produto], int]:
    filtros = []
    if busca and (termo := busca.strip()):
        filtros.append(
            or_(
                Produto.nome.icontains(termo, autoescape=True),
                Produto.sku.icontains(termo, autoescape=True),
                Produto.codigo_fabricante.icontains(termo, autoescape=True),
            )
        )
    if categoria_id is not None:
        filtros.append(Produto.categoria_id == categoria_id)
    if marca_id is not None:
        filtros.append(Produto.marca_id == marca_id)
    if situacao in ("ativos", "inativos"):
        filtros.append(Produto.eh_ativo.is_(situacao == "ativos"))
    if somente_estoque_baixo:
        filtros.append(Produto.estoque_fisico - Produto.estoque_reservado < Produto.estoque_minimo)
    total = await db.scalar(select(func.count(Produto.id)).where(*filtros)) or 0
    produtos = await db.scalars(
        _consulta_admin()
        .where(*filtros)
        .order_by(Produto.nome, Produto.id)
        .offset(paginacao.deslocamento)
        .limit(paginacao.tamanho)
    )
    return list(produtos.unique()), total


async def _validar_produto(db: AsyncSession, dados: ProdutoEntrada, ignorar_id: int | None) -> None:
    if await db.get(Categoria, dados.categoria_id) is None:
        raise DadosInvalidosErro(
            "Categoria inválida.",
            detalhes=[{"campo": "categoria_id", "mensagem": "Selecione uma categoria existente."}],
        )
    if await db.get(Marca, dados.marca_id) is None:
        raise DadosInvalidosErro(
            "Marca inválida.",
            detalhes=[{"campo": "marca_id", "mensagem": "Selecione uma marca existente."}],
        )
    if await db.scalar(
        select(exists().where(Produto.sku == dados.sku, Produto.id != (ignorar_id or 0)))
    ):
        raise _conflito("sku", "Já existe um produto com este SKU.", "SKU_DUPLICADO")


def _campos(dados: ProdutoEntrada) -> dict[str, Any]:
    campos = dados.model_dump()
    for texto in ("descricao", "codigo_fabricante", "referencias_cruzadas", "perfil", "material",
                  "material_cordonel", "norma_tecnica", "localizacao_estoque"):  # fmt: skip
        if isinstance(campos.get(texto), str):
            campos[texto] = campos[texto].strip() or None
    return campos


async def criar_produto(
    db: AsyncSession, dados: ProdutoEntrada, admin_id: int, ctx: ContextoRequisicao
) -> Produto:
    await _validar_produto(db, dados, None)
    produto = Produto(slug=gerar_slug(f"{dados.nome}-{dados.sku}"), **_campos(dados))
    db.add(produto)
    await db.flush()
    await _concluir(db, acao="PRODUTO_CRIADO", admin_id=admin_id, entidade="produtos",
                    entidade_id=produto.id, ctx=ctx,
                    depois={"sku": produto.sku, "preco": produto.preco_venda_centavos})  # fmt: skip
    return await obter_produto(db, produto.id)


async def atualizar_produto(
    db: AsyncSession, produto_id: int, dados: ProdutoEntrada, admin_id: int,
    ctx: ContextoRequisicao,
) -> Produto:  # fmt: skip
    produto = await obter_produto(db, produto_id)
    await _validar_produto(db, dados, produto_id)
    precos_antes = {
        "preco_venda_centavos": produto.preco_venda_centavos,
        "preco_promocional_centavos": produto.preco_promocional_centavos,
        "preco_custo_centavos": produto.preco_custo_centavos,
    }
    for campo, valor in _campos(dados).items():
        setattr(produto, campo, valor)
    produto.slug = gerar_slug(f"{dados.nome}-{dados.sku}")
    await auditoria.registrar(
        db, acao="PRODUTO_ATUALIZADO", usuario_id=admin_id, entidade="produtos",
        entidade_id=produto_id, antes=precos_antes,
        depois={campo: getattr(produto, campo) for campo in precos_antes}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    cache_catalogo.limpar()
    return await obter_produto(db, produto_id)


async def alterar_situacao(
    db: AsyncSession, produto_id: int, ativo: bool, admin_id: int, ctx: ContextoRequisicao
) -> Produto:
    """RN-PRO-02: produto inativo some da loja, mas continua nos pedidos antigos."""
    produto = await obter_produto(db, produto_id)
    produto.eh_ativo = ativo
    acao = "PRODUTO_ATIVADO" if ativo else "PRODUTO_INATIVADO"
    await _concluir(
        db, acao=acao, admin_id=admin_id, entidade="produtos", entidade_id=produto_id, ctx=ctx
    )
    return await obter_produto(db, produto_id)


async def remover_produto(
    db: AsyncSession, produto_id: int, admin_id: int, ctx: ContextoRequisicao
) -> None:
    """RN-PRO-03: produto com histórico (estoque/vendas) não é excluído — apenas inativado."""
    produto = await obter_produto(db, produto_id)
    if await db.scalar(select(exists().where(MovimentacaoEstoque.produto_id == produto_id))):
        raise RegraNegocioErro(
            "Este produto já tem histórico de estoque e não pode ser excluído. Inative-o.",
            codigo="PRODUTO_COM_HISTORICO",
        )
    nomes_arquivos = [imagem.arquivo for imagem in produto.imagens]
    await db.delete(produto)
    await _concluir(db, acao="PRODUTO_REMOVIDO", admin_id=admin_id, entidade="produtos",
                    entidade_id=produto_id, ctx=ctx, depois={"sku": produto.sku})  # fmt: skip
    for nome in nomes_arquivos:
        await arquivos.remover_arquivo(_pasta_imagens_produtos(), nome)


# -------------------------------------------------------------------------------------- imagens


async def adicionar_imagem(
    db: AsyncSession, produto_id: int, conteudo: bytes, texto_alternativo: str, admin_id: int,
    ctx: ContextoRequisicao,
) -> Produto:  # fmt: skip
    produto = await obter_produto(db, produto_id)
    if len(produto.imagens) >= MAXIMO_IMAGENS_POR_PRODUTO:
        raise RegraNegocioErro(
            f"Limite de {MAXIMO_IMAGENS_POR_PRODUTO} imagens por produto.", codigo="LIMITE_IMAGENS"
        )
    nome = await arquivos.salvar_imagem(conteudo, _pasta_imagens_produtos())
    db.add(
        ImagemProduto(
            produto_id=produto_id,
            arquivo=nome,
            texto_alternativo=texto_alternativo,
            ordem=len(produto.imagens),
            eh_principal=not produto.imagens,  # a primeira imagem vira a principal
        )
    )
    await _concluir(db, acao="IMAGEM_ADICIONADA", admin_id=admin_id, entidade="produtos",
                    entidade_id=produto_id, ctx=ctx)  # fmt: skip
    return await obter_produto(db, produto_id)


async def _obter_imagem(db: AsyncSession, produto_id: int, imagem_id: int) -> ImagemProduto:
    imagem = await db.scalar(
        select(ImagemProduto).where(
            ImagemProduto.id == imagem_id, ImagemProduto.produto_id == produto_id
        )
    )
    if imagem is None:
        raise NaoEncontradoErro("Imagem não encontrada.")
    return imagem


async def remover_imagem(
    db: AsyncSession, produto_id: int, imagem_id: int, admin_id: int, ctx: ContextoRequisicao
) -> Produto:
    imagem = await _obter_imagem(db, produto_id, imagem_id)
    era_principal, arquivo = imagem.eh_principal, imagem.arquivo
    await db.delete(imagem)
    await db.flush()
    if era_principal:
        proxima = await db.scalar(
            select(ImagemProduto)
            .where(ImagemProduto.produto_id == produto_id)
            .order_by(ImagemProduto.ordem, ImagemProduto.id)
        )
        if proxima is not None:
            proxima.eh_principal = True
    await _concluir(db, acao="IMAGEM_REMOVIDA", admin_id=admin_id, entidade="produtos",
                    entidade_id=produto_id, ctx=ctx)  # fmt: skip
    await arquivos.remover_arquivo(_pasta_imagens_produtos(), arquivo)
    return await obter_produto(db, produto_id)


async def definir_imagem_principal(
    db: AsyncSession, produto_id: int, imagem_id: int, admin_id: int, ctx: ContextoRequisicao
) -> Produto:
    await _obter_imagem(db, produto_id, imagem_id)
    for imagem in await db.scalars(
        select(ImagemProduto).where(ImagemProduto.produto_id == produto_id)
    ):
        imagem.eh_principal = imagem.id == imagem_id
    await _concluir(db, acao="IMAGEM_PRINCIPAL_ALTERADA", admin_id=admin_id,
                    entidade="produtos", entidade_id=produto_id, ctx=ctx)  # fmt: skip
    return await obter_produto(db, produto_id)
