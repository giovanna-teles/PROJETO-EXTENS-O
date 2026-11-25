"""Rotas do financeiro (RF-ADM-13..17) — somente administrador."""

import calendar
from datetime import date, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, status
from pydantic import Field, model_validator
from sqlalchemy import select

from app.compartilhado.datas import hoje_local
from app.compartilhado.esquemas import (
    EsquemaEntrada,
    EsquemaSaida,
    Pagina,
    ParametrosPaginacao,
    obter_paginacao,
)
from app.compartilhado.validadores import (
    Telefone,
    normalizar_cnpj,
    somente_digitos,
    validar_cnpj,
    validar_cpf,
)
from app.modulos.autenticacao.dependencias import AdminLogado
from app.modulos.configuracoes.servico import (
    ConfiguracoesFinanceiro,
    obter_configuracoes_financeiro,
    salvar_configuracoes_financeiro,
)
from app.modulos.financeiro import servico
from app.modulos.financeiro.modelos import (
    CategoriaFinanceira,
    Fornecedor,
    GrupoDre,
    Lancamento,
    Recorrencia,
    TipoCategoria,
    TipoLancamento,
)
from app.modulos.pedidos.modelos import Pedido
from app.nucleo.banco import BancoDados
from app.nucleo.erros import DadosInvalidosErro
from app.nucleo.requisicao import Contexto

roteador = APIRouter(prefix="/admin/financeiro", tags=["Admin — Financeiro"])
Paginacao = Annotated[ParametrosPaginacao, Depends(obter_paginacao)]
MAXIMO_DIAS_FLUXO = 730
TAMANHO_CPF = 11

# ---------------------------------------------------------------------------------- esquemas


class LancamentoEntrada(EsquemaEntrada):
    tipo: Literal["RECEBER", "PAGAR"]
    descricao: Annotated[str, Field(min_length=3, max_length=200)]
    categoria_id: int
    valor_centavos: Annotated[int, Field(gt=0, le=1_000_000_000)]
    vencimento_em: date
    competencia_em: date | None = None
    fornecedor_id: int | None = None
    recorrencia: Literal["NENHUMA", "MENSAL"] = "NENHUMA"
    observacao: Annotated[str, Field(max_length=500)] | None = None


class Baixa(EsquemaEntrada):
    pago_em: date
    valor_pago_centavos: Annotated[int, Field(ge=0, le=1_000_000_000)] | None = None


class Cancelamento(EsquemaEntrada):
    motivo: Annotated[str, Field(min_length=5, max_length=255)]


class LancamentoSaida(EsquemaSaida):
    id: int
    tipo: str
    descricao: str
    categoria_id: int
    categoria_nome: str
    fornecedor_id: int | None
    fornecedor_nome: str | None
    pedido_id: int | None
    pedido_numero: str | None
    valor_centavos: int
    competencia_em: date
    vencimento_em: date
    pago_em: date | None
    valor_pago_centavos: int | None
    status: str
    situacao: str  # ABERTA | VENCIDA | PAGA | CANCELADA
    recorrencia: str
    recorrencia_ativa: bool
    lancamento_origem_id: int | None
    eh_automatico: bool
    observacao: str | None
    motivo_cancelamento: str | None
    criado_em: datetime


class Resumo(EsquemaSaida):
    receber_a_vencer_centavos: int
    receber_vencido_centavos: int
    pagar_a_vencer_centavos: int
    pagar_vencido_centavos: int


class CategoriaEntrada(EsquemaEntrada):
    nome: Annotated[str, Field(min_length=2, max_length=80)]
    tipo: TipoCategoria
    grupo_dre: GrupoDre
    eh_ativo: bool = True


class CategoriaSaida(EsquemaSaida):
    id: int
    nome: str
    tipo: str
    grupo_dre: str
    codigo_sistema: str | None
    eh_ativo: bool


class FornecedorEntrada(EsquemaEntrada):
    razao_social: Annotated[str, Field(min_length=2, max_length=150)]
    cnpj_cpf: Annotated[str, Field(max_length=18)] | None = None
    contato: Annotated[str, Field(max_length=100)] | None = None
    email: Annotated[str, Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")] | None = (
        None
    )
    telefone: Telefone | None = None
    eh_ativo: bool = True

    @model_validator(mode="after")
    def _documento(self) -> "FornecedorEntrada":
        if self.cnpj_cpf:
            digitos = somente_digitos(self.cnpj_cpf)
            if len(digitos) == TAMANHO_CPF and validar_cpf(digitos):
                self.cnpj_cpf = digitos
            elif validar_cnpj(self.cnpj_cpf):
                self.cnpj_cpf = normalizar_cnpj(self.cnpj_cpf)
            else:
                raise ValueError("CPF ou CNPJ inválido.")
        return self


class FornecedorSaida(EsquemaSaida):
    id: int
    razao_social: str
    cnpj_cpf: str | None
    contato: str | None
    email: str | None
    telefone: str | None
    eh_ativo: bool


# ---------------------------------------------------------------------------------- conversão


async def _saidas(db: BancoDados, lancamentos: list[Lancamento]) -> list[LancamentoSaida]:
    categorias = {c.id: c.nome for c in await db.scalars(select(CategoriaFinanceira))}
    ids_fornecedor = {x.fornecedor_id for x in lancamentos if x.fornecedor_id}
    fornecedores = (
        {f.id: f.razao_social for f in await db.scalars(
            select(Fornecedor).where(Fornecedor.id.in_(ids_fornecedor)))}
        if ids_fornecedor else {}
    )  # fmt: skip
    ids_pedido = {x.pedido_id for x in lancamentos if x.pedido_id}
    pedidos: dict[int, str] = {}
    if ids_pedido:
        linhas = await db.execute(select(Pedido.id, Pedido.numero).where(Pedido.id.in_(ids_pedido)))
        pedidos = dict(linhas.all())
    return [
        LancamentoSaida(
            **{c: getattr(x, c) for c in LancamentoSaida.model_fields if hasattr(x, c)
               and c not in ("situacao",)},
            categoria_nome=categorias.get(x.categoria_id, "-"),
            fornecedor_nome=fornecedores.get(x.fornecedor_id) if x.fornecedor_id else None,
            pedido_numero=pedidos.get(x.pedido_id) if x.pedido_id else None,
            situacao=servico.situacao(x),
        )
        for x in lancamentos
    ]  # fmt: skip


def _dados(entrada: LancamentoEntrada) -> servico.DadosLancamento:
    return servico.DadosLancamento(
        tipo=TipoLancamento(entrada.tipo), descricao=entrada.descricao,
        categoria_id=entrada.categoria_id, valor_centavos=entrada.valor_centavos,
        vencimento_em=entrada.vencimento_em, competencia_em=entrada.competencia_em,
        fornecedor_id=entrada.fornecedor_id, recorrencia=Recorrencia(entrada.recorrencia),
        observacao=entrada.observacao,
    )  # fmt: skip


# ----------------------------------------------------------------------------- lançamentos


@roteador.get("/resumo", summary="Totais em aberto (a vencer e vencidos)")
async def resumo(_admin: AdminLogado, db: BancoDados) -> Resumo:
    return Resumo(**await servico.resumo(db))


@roteador.get("/lancamentos", summary="Contas a pagar e a receber")
async def listar(
    _admin: AdminLogado,
    db: BancoDados,
    paginacao: Paginacao,
    tipo: Annotated[TipoLancamento | None, Query()] = None,
    situacao: Annotated[Literal["ABERTA", "VENCIDA", "PAGA", "CANCELADA"] | None, Query()] = None,
    categoria_id: int | None = None,
    fornecedor_id: int | None = None,
    vencimento_de: date | None = None,
    vencimento_ate: date | None = None,
    busca: Annotated[str | None, Query(max_length=100)] = None,
) -> Pagina[LancamentoSaida]:
    lancamentos, total = await servico.listar(
        db, paginacao,
        servico.FiltroLancamentos(
            tipo=tipo, situacao=situacao, categoria_id=categoria_id, fornecedor_id=fornecedor_id,
            vencimento_de=vencimento_de, vencimento_ate=vencimento_ate, busca=busca,
        ),
    )  # fmt: skip
    return Pagina[LancamentoSaida].montar(
        await _saidas(db, lancamentos), total, paginacao.pagina, paginacao.tamanho
    )


@roteador.post("/lancamentos", status_code=status.HTTP_201_CREATED, summary="Novo lançamento")
async def criar(
    dados: LancamentoEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> LancamentoSaida:
    lancamento = await servico.criar_lancamento(db, _dados(dados), admin.usuario.id, ctx)
    return (await _saidas(db, [lancamento]))[0]


@roteador.put("/lancamentos/{lancamento_id}", summary="Edita lançamento em aberto")
async def editar(
    lancamento_id: int, dados: LancamentoEntrada, admin: AdminLogado, db: BancoDados,
    ctx: Contexto,
) -> LancamentoSaida:  # fmt: skip
    lancamento = await servico.editar_lancamento(
        db, lancamento_id, _dados(dados), admin.usuario.id, ctx
    )
    return (await _saidas(db, [lancamento]))[0]


@roteador.post("/lancamentos/{lancamento_id}/baixar", summary="Registra pagamento/recebimento")
async def baixar(
    lancamento_id: int, dados: Baixa, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> LancamentoSaida:
    lancamento = await servico.baixar(
        db, lancamento_id, dados.pago_em, dados.valor_pago_centavos, admin.usuario.id, ctx
    )
    return (await _saidas(db, [lancamento]))[0]


@roteador.post("/lancamentos/{lancamento_id}/cancelar", summary="Cancela (RN-FIN-08)")
async def cancelar(
    lancamento_id: int, dados: Cancelamento, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> LancamentoSaida:
    lancamento = await servico.cancelar(db, lancamento_id, dados.motivo, admin.usuario.id, ctx)
    return (await _saidas(db, [lancamento]))[0]


@roteador.post(
    "/lancamentos/{lancamento_id}/encerrar-recorrencia", summary="Encerra a recorrência mensal"
)
async def encerrar_recorrencia(
    lancamento_id: int, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> LancamentoSaida:
    lancamento = await servico.encerrar_recorrencia(db, lancamento_id, admin.usuario.id, ctx)
    return (await _saidas(db, [lancamento]))[0]


# ------------------------------------------------------------------------ fluxo de caixa e DRE


@roteador.get("/fluxo-caixa", summary="Fluxo de caixa realizado e previsto")
async def fluxo_caixa(
    _admin: AdminLogado,
    db: BancoDados,
    inicio: date,
    fim: date,
    agrupar: Literal["dia", "mes"] = "dia",
) -> dict[str, Any]:
    if (fim - inicio).days > MAXIMO_DIAS_FLUXO:
        raise DadosInvalidosErro("Escolha um período de até 2 anos.")
    return await servico.fluxo_de_caixa(db, inicio, fim, agrupar)


@roteador.get("/dre", summary="DRE gerencial do período (competência)")
async def dre(_admin: AdminLogado, db: BancoDados, inicio: date, fim: date) -> dict[str, Any]:
    if fim < inicio:
        raise DadosInvalidosErro("A data final deve ser depois da inicial.")
    config = await obter_configuracoes_financeiro(db)
    return await servico.dre(db, inicio, fim, config.aliquota_imposto_estimada_bp)


@roteador.get("/dre/mensal", summary="DRE mês a mês de um ano")
async def dre_mensal(
    _admin: AdminLogado,
    db: BancoDados,
    ano: Annotated[int | None, Query(ge=2020, le=2100)] = None,
) -> list[dict[str, Any]]:
    ano = ano or hoje_local().year
    config = await obter_configuracoes_financeiro(db)
    meses = []
    for mes in range(1, 13):
        inicio = date(ano, mes, 1)
        fim = date(ano, mes, calendar.monthrange(ano, mes)[1])
        meses.append(await servico.dre(db, inicio, fim, config.aliquota_imposto_estimada_bp))
    return meses


# ------------------------------------------------------------------------------- cadastros


@roteador.get("/categorias", summary="Plano de contas")
async def categorias(_admin: AdminLogado, db: BancoDados) -> list[CategoriaSaida]:
    return [CategoriaSaida.model_validate(c) for c in await servico.listar_categorias(db)]


@roteador.post("/categorias", status_code=status.HTTP_201_CREATED, summary="Nova categoria")
async def criar_categoria(
    dados: CategoriaEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> CategoriaSaida:
    categoria = await servico.salvar_categoria(
        db, None, dados.nome, dados.tipo, dados.grupo_dre, dados.eh_ativo, admin.usuario.id, ctx
    )
    return CategoriaSaida.model_validate(categoria)


@roteador.put("/categorias/{categoria_id}", summary="Edita categoria")
async def editar_categoria(
    categoria_id: int, dados: CategoriaEntrada, admin: AdminLogado, db: BancoDados,
    ctx: Contexto,
) -> CategoriaSaida:  # fmt: skip
    categoria = await servico.salvar_categoria(
        db, categoria_id, dados.nome, dados.tipo, dados.grupo_dre, dados.eh_ativo,
        admin.usuario.id, ctx,
    )  # fmt: skip
    return CategoriaSaida.model_validate(categoria)


@roteador.get("/fornecedores", summary="Fornecedores")
async def fornecedores(
    _admin: AdminLogado, db: BancoDados, somente_ativos: bool = False
) -> list[FornecedorSaida]:
    return [
        FornecedorSaida.model_validate(f)
        for f in await servico.listar_fornecedores(db, somente_ativos)
    ]


@roteador.post("/fornecedores", status_code=status.HTTP_201_CREATED, summary="Novo fornecedor")
async def criar_fornecedor(
    dados: FornecedorEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> FornecedorSaida:
    fornecedor = await servico.salvar_fornecedor(
        db, None, dados.model_dump(), admin.usuario.id, ctx
    )
    return FornecedorSaida.model_validate(fornecedor)


@roteador.put("/fornecedores/{fornecedor_id}", summary="Edita fornecedor")
async def editar_fornecedor(
    fornecedor_id: int, dados: FornecedorEntrada, admin: AdminLogado, db: BancoDados,
    ctx: Contexto,
) -> FornecedorSaida:  # fmt: skip
    fornecedor = await servico.salvar_fornecedor(
        db, fornecedor_id, dados.model_dump(), admin.usuario.id, ctx
    )
    return FornecedorSaida.model_validate(fornecedor)


@roteador.get("/configuracoes", summary="Configurações do financeiro")
async def obter_config(_admin: AdminLogado, db: BancoDados) -> ConfiguracoesFinanceiro:
    return await obter_configuracoes_financeiro(db)


@roteador.put("/configuracoes", summary="Salva as configurações do financeiro")
async def salvar_config(
    dados: ConfiguracoesFinanceiro, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> ConfiguracoesFinanceiro:
    return await salvar_configuracoes_financeiro(db, dados, admin.usuario.id, ctx)
