"""Rotas de estoque do administrador (RF-ADM-06): /api/v1/admin/estoque/..."""

from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import Field

from app.compartilhado.esquemas import (
    EsquemaEntrada,
    EsquemaSaida,
    Pagina,
    ParametrosPaginacao,
    obter_paginacao,
)
from app.modulos.autenticacao.dependencias import AdminLogado
from app.modulos.catalogo.esquemas import ProdutoAdminResumo
from app.modulos.catalogo.modelos import Produto
from app.modulos.estoque import servico
from app.modulos.estoque.modelos import MovimentacaoEstoque, TipoMovimentacao
from app.nucleo.banco import BancoDados
from app.nucleo.erros import DadosInvalidosErro
from app.nucleo.requisicao import Contexto

roteador = APIRouter(prefix="/admin/estoque", tags=["Admin — Estoque"])


class NovaMovimentacao(EsquemaEntrada):
    produto_id: int
    tipo: TipoMovimentacao
    quantidade: Annotated[int, Field(gt=0, le=1_000_000)]
    motivo: Annotated[str, Field(max_length=255)] | None = None
    custo_unitario_centavos: Annotated[int, Field(ge=0, le=100_000_000)] | None = None
    documento_referencia: Annotated[str, Field(max_length=60)] | None = None
    # Etapa 8 (decisão da PO): a entrada pode gerar a conta a pagar ao fornecedor.
    gerar_conta_pagar: bool = False
    fornecedor_id: int | None = None
    vencimento_em: date | None = None


class MovimentacaoSaida(EsquemaSaida):
    id: int
    produto_id: int
    produto_sku: str
    produto_nome: str
    tipo: str
    quantidade: int
    fisico_antes: int
    fisico_depois: int
    reservado_antes: int
    reservado_depois: int
    custo_unitario_centavos: int | None
    pedido_id: int | None
    documento_referencia: str | None
    motivo: str | None
    usuario_id: int | None
    criado_em: datetime

    @classmethod
    def montar(cls, m: MovimentacaoEstoque, sku: str, nome: str) -> "MovimentacaoSaida":
        dados = {campo: getattr(m, campo) for campo in cls.model_fields if hasattr(m, campo)}
        return cls(**dados, produto_sku=sku, produto_nome=nome)


def _conta(dados: NovaMovimentacao) -> servico.ContaDaCompra | None:
    if not dados.gerar_conta_pagar:
        return None
    if dados.vencimento_em is None:
        raise DadosInvalidosErro(
            "Informe o vencimento da conta a pagar.",
            detalhes=[{"campo": "vencimento_em", "mensagem": "Obrigatório."}],
        )
    return servico.ContaDaCompra(dados.fornecedor_id, dados.vencimento_em)


@roteador.post(
    "/movimentacoes",
    status_code=status.HTTP_201_CREATED,
    summary="Registra entrada, ajuste de inventário ou perda",
)
async def registrar(
    dados: NovaMovimentacao, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> MovimentacaoSaida:
    movimentacao = await servico.registrar_movimentacao_manual(
        db, produto_id=dados.produto_id, tipo=dados.tipo, quantidade=dados.quantidade,
        motivo=dados.motivo, custo_unitario_centavos=dados.custo_unitario_centavos,
        documento_referencia=dados.documento_referencia, usuario_id=admin.usuario.id, ctx=ctx,
        conta_pagar=_conta(dados),
    )  # fmt: skip
    produto = await db.get(Produto, dados.produto_id)
    assert produto is not None  # noqa: S101 — a movimentação acabou de validar o produto
    return MovimentacaoSaida.montar(movimentacao, produto.sku, produto.nome)


@roteador.get("/movimentacoes", summary="Histórico de movimentações")
async def listar(
    _admin: AdminLogado,
    db: BancoDados,
    paginacao: Annotated[ParametrosPaginacao, Depends(obter_paginacao)],
    produto_id: int | None = None,
    tipo: Annotated[TipoMovimentacao | None, Query()] = None,
) -> Pagina[MovimentacaoSaida]:
    linhas, total = await servico.listar_movimentacoes(
        db, paginacao, produto_id=produto_id, tipo=tipo
    )
    return Pagina[MovimentacaoSaida].montar(
        [MovimentacaoSaida.montar(m, sku, nome) for m, sku, nome in linhas],
        total,
        paginacao.pagina,
        paginacao.tamanho,
    )


@roteador.get("/alertas", summary="Produtos abaixo do estoque mínimo (RN-EST-07)")
async def alertas(_admin: AdminLogado, db: BancoDados) -> list[ProdutoAdminResumo]:
    produtos = await servico.produtos_abaixo_do_minimo(db)
    return [ProdutoAdminResumo.model_validate(p) for p in produtos]
