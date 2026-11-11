"""Configurações da loja (frete grátis, pedido mínimo, CEP de origem, provedor de frete).

Os padrões abaixo deixam tudo DESLIGADO/zerado: nenhuma regra comercial é inventada —
o administrador decide os valores na tela de Configurações.
"""

from typing import Annotated, Literal

from pydantic import EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.esquemas import EsquemaEntrada
from app.compartilhado.validadores import Cep, Cnpj, InscricaoEstadual, Telefone, Uf
from app.modulos.auditoria import servico as auditoria
from app.modulos.catalogo.cache import CacheTTL
from app.modulos.configuracoes.modelos import Configuracao
from app.nucleo.requisicao import ContextoRequisicao

CHAVE_LOJA = "loja"
_cache = CacheTTL(ttl_segundos=30)


class ConfiguracoesLoja(EsquemaEntrada):
    cep_origem: Cep | None = None
    # RN-DES-05: frete grátis acima de um valor (liga/desliga).
    frete_gratis_ativo: bool = False
    frete_gratis_valor_minimo_centavos: Annotated[int, Field(ge=0, le=100_000_000)] = 0
    # RN-PED-08: valor mínimo do pedido (0 = sem mínimo).
    valor_minimo_pedido_centavos: Annotated[int, Field(ge=0, le=100_000_000)] = 0
    # RN-FRE-02: tabela manual até existir conta no agregador.
    provedor_frete: Literal["tabela", "melhor_envio"] = "tabela"


CHAVE_PAGAMENTO = "pagamento"


class ConfiguracoesPagamento(EsquemaEntrada):
    """RF-ADM-08: formas de pagamento habilitadas pelo admin (RN-PAG-01).

    Tudo começa DESLIGADO. Prazos de expiração: proposta P-03 (Pix 30 min); para
    transferência foi adotado o equivalente aos 3 dias do boleto (72 h) — editáveis.
    """

    pix_manual_ativo: bool = False
    pix_chave: Annotated[str, Field(max_length=77)] | None = None
    pix_titular: Annotated[str, Field(max_length=150)] | None = None
    transferencia_ativa: bool = False
    transferencia_instrucoes: Annotated[str, Field(max_length=500)] | None = None
    pix_automatico_ativo: bool = False  # exige gateway configurado
    desconto_pix_percentual: Annotated[int, Field(ge=0, le=30)] = 0  # RN-DES-04
    expiracao_pix_minutos: Annotated[int, Field(ge=10, le=1440)] = 30  # RN-EST-05
    expiracao_transferencia_horas: Annotated[int, Field(ge=1, le=240)] = 72


async def obter_configuracoes_pagamento(db: AsyncSession) -> ConfiguracoesPagamento:
    if (em_cache := _cache.obter(CHAVE_PAGAMENTO)) is not None:
        return em_cache  # type: ignore[no-any-return]
    registro = await db.get(Configuracao, CHAVE_PAGAMENTO)
    config = (
        ConfiguracoesPagamento.model_validate(registro.valor)
        if registro
        else ConfiguracoesPagamento()
    )
    _cache.guardar(CHAVE_PAGAMENTO, config)
    return config


async def salvar_configuracoes_pagamento(
    db: AsyncSession, dados: ConfiguracoesPagamento, admin_id: int, ctx: ContextoRequisicao
) -> ConfiguracoesPagamento:
    registro = await db.get(Configuracao, CHAVE_PAGAMENTO)
    if registro is None:
        db.add(Configuracao(chave=CHAVE_PAGAMENTO, valor=dados.model_dump()))
    else:
        registro.valor = dados.model_dump()
    # A chave Pix é dado da empresa (não do cliente), mas não precisa ficar na auditoria.
    await auditoria.registrar(
        db, acao="CONFIGURACOES_PAGAMENTO_ALTERADAS", usuario_id=admin_id,
        entidade="configuracoes", entidade_id=CHAVE_PAGAMENTO,
        depois=dados.model_dump(exclude={"pix_chave", "transferencia_instrucoes"}), ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    _cache.limpar()
    return dados


CHAVE_EMPRESA = "empresa"


class ConfiguracoesEmpresa(EsquemaEntrada):
    """Dados da empresa (pendência P-09): emitente da NF-e, remetente das etiquetas e
    identificação obrigatória do site (Dec. 7.962/2013 art. 2º — RN-DEV-09).

    Tudo começa vazio: nenhum dado é inventado. O regime tributário e a série da NF-e devem
    ser confirmados pelo contador (RN-NFE-04).
    """

    razao_social: Annotated[str, Field(max_length=150)] | None = None
    nome_fantasia: Annotated[str, Field(max_length=150)] | None = None
    cnpj: Cnpj | None = None
    inscricao_estadual: InscricaoEstadual | None = None
    regime_tributario: (
        Literal["SIMPLES_NACIONAL", "SIMPLES_EXCESSO_SUBLIMITE", "REGIME_NORMAL"] | None
    ) = None
    telefone: Telefone | None = None
    email_atendimento: EmailStr | None = None
    cep: Cep | None = None
    logradouro: Annotated[str, Field(max_length=200)] | None = None
    numero: Annotated[str, Field(max_length=20)] | None = None
    complemento: Annotated[str, Field(max_length=100)] | None = None
    bairro: Annotated[str, Field(max_length=100)] | None = None
    cidade: Annotated[str, Field(max_length=100)] | None = None
    uf: Uf | None = None
    nfe_serie: Annotated[int, Field(ge=1, le=889)] = 1

    @property
    def completa(self) -> bool:
        """Dados mínimos para emitir NF-e real e gerar etiqueta."""
        return all(
            (self.razao_social, self.cnpj, self.inscricao_estadual, self.regime_tributario,
             self.telefone, self.email_atendimento, self.cep, self.logradouro, self.numero,
             self.bairro, self.cidade, self.uf)
        )  # fmt: skip


async def obter_configuracoes_empresa(db: AsyncSession) -> ConfiguracoesEmpresa:
    if (em_cache := _cache.obter(CHAVE_EMPRESA)) is not None:
        return em_cache  # type: ignore[no-any-return]
    registro = await db.get(Configuracao, CHAVE_EMPRESA)
    config = (
        ConfiguracoesEmpresa.model_validate(registro.valor) if registro else ConfiguracoesEmpresa()
    )
    _cache.guardar(CHAVE_EMPRESA, config)
    return config


async def salvar_configuracoes_empresa(
    db: AsyncSession, dados: ConfiguracoesEmpresa, admin_id: int, ctx: ContextoRequisicao
) -> ConfiguracoesEmpresa:
    registro = await db.get(Configuracao, CHAVE_EMPRESA)
    antes = registro.valor if registro else None
    valor = dados.model_dump(mode="json")
    if registro is None:
        db.add(Configuracao(chave=CHAVE_EMPRESA, valor=valor))
    else:
        registro.valor = valor
    # Dados públicos da empresa (aparecem no site): podem ir para a auditoria.
    await auditoria.registrar(
        db, acao="CONFIGURACOES_EMPRESA_ALTERADAS", usuario_id=admin_id,
        entidade="configuracoes", entidade_id=CHAVE_EMPRESA, antes=antes, depois=valor, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    _cache.limpar()
    return dados


CHAVE_FINANCEIRO = "financeiro"


class ConfiguracoesFinanceiro(EsquemaEntrada):
    """Etapa 8. Alíquota ESTIMADA de impostos sobre a receita bruta, só para a DRE gerencial
    (decisão da PO); a guia real é lançada à mão. Em pontos-base: 600 = 6,00%. Começa em 0
    (sem estimativa) — o valor deve vir do contador."""

    aliquota_imposto_estimada_bp: Annotated[int, Field(ge=0, le=5000)] = 0
    # EM-13: resumo diário das contas a pagar vencidas e que vencem nos próximos N dias (P-21).
    dias_alerta_contas: Annotated[int, Field(ge=1, le=30)] = 7
    resumo_diario_ativo: bool = True


async def obter_configuracoes_financeiro(db: AsyncSession) -> ConfiguracoesFinanceiro:
    if (em_cache := _cache.obter(CHAVE_FINANCEIRO)) is not None:
        return em_cache  # type: ignore[no-any-return]
    registro = await db.get(Configuracao, CHAVE_FINANCEIRO)
    config = (
        ConfiguracoesFinanceiro.model_validate(registro.valor)
        if registro
        else ConfiguracoesFinanceiro()
    )
    _cache.guardar(CHAVE_FINANCEIRO, config)
    return config


async def salvar_configuracoes_financeiro(
    db: AsyncSession, dados: ConfiguracoesFinanceiro, admin_id: int, ctx: ContextoRequisicao
) -> ConfiguracoesFinanceiro:
    registro = await db.get(Configuracao, CHAVE_FINANCEIRO)
    antes = registro.valor if registro else None
    if registro is None:
        db.add(Configuracao(chave=CHAVE_FINANCEIRO, valor=dados.model_dump()))
    else:
        registro.valor = dados.model_dump()
    await auditoria.registrar(
        db, acao="CONFIGURACOES_FINANCEIRO_ALTERADAS", usuario_id=admin_id,
        entidade="configuracoes", entidade_id=CHAVE_FINANCEIRO, antes=antes,
        depois=dados.model_dump(), ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    _cache.limpar()
    return dados


async def obter_configuracoes_loja(db: AsyncSession) -> ConfiguracoesLoja:
    if (em_cache := _cache.obter(CHAVE_LOJA)) is not None:
        return em_cache  # type: ignore[no-any-return]
    registro = await db.get(Configuracao, CHAVE_LOJA)
    config = ConfiguracoesLoja.model_validate(registro.valor) if registro else ConfiguracoesLoja()
    _cache.guardar(CHAVE_LOJA, config)
    return config


async def salvar_configuracoes_loja(
    db: AsyncSession, dados: ConfiguracoesLoja, admin_id: int, ctx: ContextoRequisicao
) -> ConfiguracoesLoja:
    registro = await db.get(Configuracao, CHAVE_LOJA)
    antes = registro.valor if registro else None
    if registro is None:
        db.add(Configuracao(chave=CHAVE_LOJA, valor=dados.model_dump()))
    else:
        registro.valor = dados.model_dump()
    await auditoria.registrar(
        db, acao="CONFIGURACOES_ALTERADAS", usuario_id=admin_id, entidade="configuracoes",
        entidade_id=CHAVE_LOJA, antes=antes, depois=dados.model_dump(), ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    _cache.limpar()
    return dados


def limpar_cache() -> None:
    _cache.limpar()
