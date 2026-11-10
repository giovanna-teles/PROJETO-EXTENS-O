"""Rotas do administrador: categorias, marcas, produtos e imagens."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status

from app.compartilhado.esquemas import Pagina, ParametrosPaginacao, obter_paginacao
from app.modulos.autenticacao.dependencias import AdminLogado
from app.modulos.catalogo import servico_admin as servico
from app.modulos.catalogo.esquemas import (
    CategoriaEntrada,
    CategoriaSaida,
    MarcaEntrada,
    MarcaSaida,
    ProdutoAdminResumo,
    ProdutoAdminSaida,
    ProdutoEntrada,
)
from app.nucleo.banco import BancoDados
from app.nucleo.config import obter_configuracoes
from app.nucleo.erros import DadosInvalidosErro
from app.nucleo.requisicao import Contexto

roteador = APIRouter(prefix="/admin", tags=["Admin — Catálogo"])

SEM_CONTEUDO = status.HTTP_204_NO_CONTENT


# ----------------------------------------------------------------------------------- categorias


@roteador.get("/categorias", summary="Lista todas as categorias")
async def listar_categorias(_admin: AdminLogado, db: BancoDados) -> list[CategoriaSaida]:
    return [CategoriaSaida.model_validate(c) for c in await servico.listar_categorias(db)]


@roteador.post("/categorias", status_code=status.HTTP_201_CREATED, summary="Cria categoria")
async def criar_categoria(
    dados: CategoriaEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> CategoriaSaida:
    categoria = await servico.criar_categoria(db, dados, admin.usuario.id, ctx)
    return CategoriaSaida.model_validate(categoria)


@roteador.put("/categorias/{categoria_id}", summary="Atualiza categoria")
async def atualizar_categoria(
    categoria_id: int, dados: CategoriaEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> CategoriaSaida:
    categoria = await servico.atualizar_categoria(db, categoria_id, dados, admin.usuario.id, ctx)
    return CategoriaSaida.model_validate(categoria)


@roteador.delete("/categorias/{categoria_id}", status_code=SEM_CONTEUDO, summary="Remove categoria")
async def remover_categoria(
    categoria_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> Response:
    await servico.remover_categoria(db, categoria_id, admin.usuario.id, ctx)
    return Response(status_code=SEM_CONTEUDO)


# --------------------------------------------------------------------------------------- marcas


@roteador.get("/marcas", summary="Lista todas as marcas")
async def listar_marcas(_admin: AdminLogado, db: BancoDados) -> list[MarcaSaida]:
    return [MarcaSaida.model_validate(m) for m in await servico.listar_marcas(db)]


@roteador.post("/marcas", status_code=status.HTTP_201_CREATED, summary="Cria marca")
async def criar_marca(
    dados: MarcaEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> MarcaSaida:
    return MarcaSaida.model_validate(await servico.criar_marca(db, dados, admin.usuario.id, ctx))


@roteador.put("/marcas/{marca_id}", summary="Atualiza marca")
async def atualizar_marca(
    marca_id: int, dados: MarcaEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> MarcaSaida:
    marca = await servico.atualizar_marca(db, marca_id, dados, admin.usuario.id, ctx)
    return MarcaSaida.model_validate(marca)


@roteador.delete("/marcas/{marca_id}", status_code=SEM_CONTEUDO, summary="Remove marca")
async def remover_marca(
    marca_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> Response:
    await servico.remover_marca(db, marca_id, admin.usuario.id, ctx)
    return Response(status_code=SEM_CONTEUDO)


# ------------------------------------------------------------------------------------- produtos


@roteador.get("/produtos", summary="Lista produtos (inclui inativos)")
async def listar_produtos(
    _admin: AdminLogado,
    db: BancoDados,
    paginacao: Annotated[ParametrosPaginacao, Depends(obter_paginacao)],
    busca: Annotated[str | None, Query(max_length=100)] = None,
    categoria_id: int | None = None,
    marca_id: int | None = None,
    situacao: Literal["todos", "ativos", "inativos"] = "todos",
    estoque_baixo: bool = False,
) -> Pagina[ProdutoAdminResumo]:
    produtos, total = await servico.listar_produtos(
        db, paginacao, busca=busca, categoria_id=categoria_id, marca_id=marca_id,
        situacao=situacao, somente_estoque_baixo=estoque_baixo,
    )  # fmt: skip
    return Pagina[ProdutoAdminResumo].montar(
        [ProdutoAdminResumo.model_validate(p) for p in produtos],
        total,
        paginacao.pagina,
        paginacao.tamanho,
    )


@roteador.get("/produtos/{produto_id}", summary="Detalhe completo do produto")
async def obter_produto(produto_id: int, _admin: AdminLogado, db: BancoDados) -> ProdutoAdminSaida:
    return ProdutoAdminSaida.model_validate(await servico.obter_produto(db, produto_id))


@roteador.post("/produtos", status_code=status.HTTP_201_CREATED, summary="Cadastra produto")
async def criar_produto(
    dados: ProdutoEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> ProdutoAdminSaida:
    produto = await servico.criar_produto(db, dados, admin.usuario.id, ctx)
    return ProdutoAdminSaida.model_validate(produto)


@roteador.put("/produtos/{produto_id}", summary="Atualiza produto")
async def atualizar_produto(
    produto_id: int, dados: ProdutoEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> ProdutoAdminSaida:
    produto = await servico.atualizar_produto(db, produto_id, dados, admin.usuario.id, ctx)
    return ProdutoAdminSaida.model_validate(produto)


@roteador.post("/produtos/{produto_id}/ativar", summary="Ativa o produto na loja")
async def ativar(
    produto_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> ProdutoAdminSaida:
    produto = await servico.alterar_situacao(db, produto_id, True, admin.usuario.id, ctx)
    return ProdutoAdminSaida.model_validate(produto)


@roteador.post("/produtos/{produto_id}/inativar", summary="Retira o produto da loja")
async def inativar(
    produto_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> ProdutoAdminSaida:
    produto = await servico.alterar_situacao(db, produto_id, False, admin.usuario.id, ctx)
    return ProdutoAdminSaida.model_validate(produto)


@roteador.delete("/produtos/{produto_id}", status_code=SEM_CONTEUDO, summary="Exclui produto")
async def remover_produto(
    produto_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> Response:
    await servico.remover_produto(db, produto_id, admin.usuario.id, ctx)
    return Response(status_code=SEM_CONTEUDO)


# -------------------------------------------------------------------------------------- imagens


@roteador.post(
    "/produtos/{produto_id}/imagens",
    status_code=status.HTTP_201_CREATED,
    summary="Envia uma foto do produto (JPG, PNG ou WebP)",
)
async def enviar_imagem(
    produto_id: int,
    arquivo: Annotated[UploadFile, File()],
    texto_alternativo: Annotated[str, Form(min_length=3, max_length=200)],
    admin: AdminLogado,
    db: BancoDados,
    ctx: Contexto,
) -> ProdutoAdminSaida:
    limite = obter_configuracoes().tamanho_maximo_imagem_mb * 1024 * 1024
    conteudo = await arquivo.read(limite + 1)
    if len(conteudo) > limite:
        mensagem = f"A imagem deve ter no máximo {limite // (1024 * 1024)} MB."
        raise DadosInvalidosErro(mensagem, detalhes=[{"campo": "arquivo", "mensagem": mensagem}])
    produto = await servico.adicionar_imagem(
        db, produto_id, conteudo, texto_alternativo.strip(), admin.usuario.id, ctx
    )
    return ProdutoAdminSaida.model_validate(produto)


@roteador.delete("/produtos/{produto_id}/imagens/{imagem_id}", summary="Remove uma foto")
async def remover_imagem(
    produto_id: int, imagem_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> ProdutoAdminSaida:
    produto = await servico.remover_imagem(db, produto_id, imagem_id, admin.usuario.id, ctx)
    return ProdutoAdminSaida.model_validate(produto)


@roteador.post("/produtos/{produto_id}/imagens/{imagem_id}/principal", summary="Foto principal")
async def definir_principal(
    produto_id: int, imagem_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> ProdutoAdminSaida:
    produto = await servico.definir_imagem_principal(
        db, produto_id, imagem_id, admin.usuario.id, ctx
    )
    return ProdutoAdminSaida.model_validate(produto)
