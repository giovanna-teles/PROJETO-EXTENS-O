"""Configurações da loja e tabela de frete (RF-ADM-20)."""

from typing import Annotated

from fastapi import APIRouter
from pydantic import Field

from app.compartilhado.esquemas import EsquemaEntrada, EsquemaSaida
from app.compartilhado.validadores import UFS
from app.modulos.autenticacao.dependencias import AdminLogado
from app.modulos.configuracoes import servico
from app.modulos.configuracoes.servico import ConfiguracoesLoja
from app.modulos.frete import servico as frete
from app.modulos.frete.modelos import TODAS_AS_UFS
from app.nucleo.banco import BancoDados
from app.nucleo.config import obter_configuracoes
from app.nucleo.erros import DadosInvalidosErro
from app.nucleo.requisicao import Contexto

roteador = APIRouter(tags=["Configurações"])
MAXIMO_FAIXAS_FRETE = 500


class ConfiguracoesPublicas(EsquemaSaida):
    frete_gratis_ativo: bool
    frete_gratis_valor_minimo_centavos: int
    valor_minimo_pedido_centavos: int


class ConfiguracoesAdmin(ConfiguracoesLoja):
    melhor_envio_configurado: bool = False  # só informa se há token — o token nunca é exibido
    melhor_envio_ambiente: str = "sandbox"


class FaixaFreteEntrada(EsquemaEntrada):
    servico: Annotated[str, Field(min_length=2, max_length=40)]
    uf: Annotated[str, Field(min_length=1, max_length=2)] = TODAS_AS_UFS
    peso_maximo_gramas: Annotated[int, Field(gt=0, le=1_000_000)]
    preco_centavos: Annotated[int, Field(ge=0, le=10_000_000)]
    prazo_dias_uteis: Annotated[int, Field(gt=0, le=90)]


class FaixaFreteSaida(EsquemaSaida):
    id: int
    servico: str
    uf: str
    peso_maximo_gramas: int
    preco_centavos: int
    prazo_dias_uteis: int


class TabelaFreteEntrada(EsquemaEntrada):
    faixas: Annotated[list[FaixaFreteEntrada], Field(max_length=MAXIMO_FAIXAS_FRETE)]


@roteador.get("/configuracoes/publicas", summary="Regras comerciais exibidas na loja")
async def publicas(db: BancoDados) -> ConfiguracoesPublicas:
    return ConfiguracoesPublicas.model_validate(
        await servico.obter_configuracoes_loja(db), from_attributes=True
    )


def _admin(config: ConfiguracoesLoja) -> ConfiguracoesAdmin:
    tecnica = obter_configuracoes()
    return ConfiguracoesAdmin(
        **config.model_dump(),
        melhor_envio_configurado=bool(tecnica.melhor_envio_token),
        melhor_envio_ambiente=tecnica.melhor_envio_ambiente,
    )


@roteador.get("/admin/configuracoes/loja", summary="Configurações da loja")
async def obter_loja(_admin_logado: AdminLogado, db: BancoDados) -> ConfiguracoesAdmin:
    return _admin(await servico.obter_configuracoes_loja(db))


@roteador.put("/admin/configuracoes/loja", summary="Salva as configurações da loja")
async def salvar_loja(
    dados: ConfiguracoesLoja, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> ConfiguracoesAdmin:
    if dados.provedor_frete == "melhor_envio" and not dados.cep_origem:
        raise DadosInvalidosErro(
            "Informe o CEP de origem para usar o Melhor Envio.",
            detalhes=[{"campo": "cep_origem", "mensagem": "Obrigatório para o Melhor Envio."}],
        )
    return _admin(await servico.salvar_configuracoes_loja(db, dados, admin.usuario.id, ctx))


@roteador.get("/admin/frete/tabela", summary="Tabela de frete manual")
async def obter_tabela(_admin_logado: AdminLogado, db: BancoDados) -> list[FaixaFreteSaida]:
    return [FaixaFreteSaida.model_validate(f) for f in await frete.listar_tabela(db)]


@roteador.put("/admin/frete/tabela", summary="Substitui a tabela de frete manual")
async def salvar_tabela(
    dados: TabelaFreteEntrada, admin: AdminLogado, db: BancoDados, ctx: Contexto
) -> list[FaixaFreteSaida]:
    faixas = []
    for indice, faixa in enumerate(dados.faixas):
        uf = faixa.uf.strip().upper()
        if uf != TODAS_AS_UFS and uf not in UFS:
            raise DadosInvalidosErro(
                "UF inválida na tabela de frete.",
                detalhes=[
                    {"campo": f"faixas.{indice}.uf", "mensagem": "UF inválida (ou * para todas)."}
                ],
            )
        faixas.append({**faixa.model_dump(), "uf": uf, "servico": faixa.servico.strip()})
    salvas = await frete.substituir_tabela(db, faixas, admin.usuario.id, ctx)
    return [FaixaFreteSaida.model_validate(f) for f in salvas]
