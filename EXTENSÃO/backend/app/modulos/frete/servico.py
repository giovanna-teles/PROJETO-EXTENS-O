"""Cotação de frete (RN-FRE-01..03, RN-DES-05).

Fluxo:
  1. Descobre a UF do destino pelo CEP.
  2. Cota no Melhor Envio (se configurado) — em caso de falha, usa a tabela manual.
  3. Aplica o frete grátis configurado pelo admin (RN-DES-05).
"""

from dataclasses import dataclass, replace

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integracoes.cep import obter_consultor_cep
from app.integracoes.frete.base import CotacaoExterna, VolumeFrete
from app.integracoes.frete.melhor_envio import CotadorMelhorEnvio
from app.modulos.auditoria import servico as auditoria
from app.modulos.configuracoes.servico import ConfiguracoesLoja, obter_configuracoes_loja
from app.modulos.frete.modelos import TODAS_AS_UFS, FaixaFrete
from app.nucleo.config import obter_configuracoes
from app.nucleo.erros import (
    DadosInvalidosErro,
    NaoEncontradoErro,
    RegraNegocioErro,
    ServicoIndisponivelErro,
)
from app.nucleo.logs import obter_logger
from app.nucleo.requisicao import ContextoRequisicao

logger = obter_logger(__name__)


@dataclass(frozen=True)
class OpcaoFrete:
    codigo: str
    servico: str
    transportadora: str
    preco_centavos: int
    preco_original_centavos: int
    prazo_dias_uteis: int
    gratis: bool = False


async def listar_tabela(db: AsyncSession) -> list[FaixaFrete]:
    return list(
        await db.scalars(
            select(FaixaFrete).order_by(
                FaixaFrete.servico, FaixaFrete.uf, FaixaFrete.peso_maximo_gramas
            )
        )
    )


async def substituir_tabela(
    db: AsyncSession, faixas: list[dict[str, object]], admin_id: int, ctx: ContextoRequisicao
) -> list[FaixaFrete]:
    """Grava a tabela inteira de uma vez (o admin edita a planilha completa na tela)."""
    await db.execute(delete(FaixaFrete))
    db.add_all(FaixaFrete(**dados) for dados in faixas)
    await auditoria.registrar(
        db, acao="TABELA_FRETE_ALTERADA", usuario_id=admin_id, entidade="faixas_frete",
        depois={"quantidade_faixas": len(faixas)}, ip=ctx.ip,
    )  # fmt: skip
    await db.commit()
    return await listar_tabela(db)


def _cotar_pela_tabela(faixas: list[FaixaFrete], uf: str, peso: int) -> list[CotacaoExterna]:
    """Para cada serviço: a faixa da UF exata tem prioridade sobre "todas as UFs"; dentro dela,
    a de menor peso máximo que comporta o pacote."""
    cotacoes = []
    for servico in sorted({f.servico for f in faixas}):
        candidatas = [f for f in faixas if f.servico == servico and f.peso_maximo_gramas >= peso]
        da_uf = [f for f in candidatas if f.uf == uf] or [
            f for f in candidatas if f.uf == TODAS_AS_UFS
        ]
        if da_uf:
            faixa = min(da_uf, key=lambda f: f.peso_maximo_gramas)
            cotacoes.append(
                CotacaoExterna(
                    codigo=f"tabela:{faixa.id}",
                    servico=faixa.servico,
                    transportadora="Entrega Elicibelts",
                    preco_centavos=faixa.preco_centavos,
                    prazo_dias_uteis=faixa.prazo_dias_uteis,
                )
            )
    return cotacoes


async def _cotar_externo(
    config_loja: ConfiguracoesLoja, cep: str, volumes: list[VolumeFrete]
) -> list[CotacaoExterna] | None:
    config = obter_configuracoes()
    if config_loja.provedor_frete != "melhor_envio" or not config.melhor_envio_token:
        return None
    if not config_loja.cep_origem:
        logger.warning("melhor_envio_sem_cep_origem")
        return None
    cotador = CotadorMelhorEnvio(
        config.melhor_envio_token, config.melhor_envio_ambiente, config.melhor_envio_user_agent
    )
    try:
        return await cotador.cotar(config_loja.cep_origem, cep, volumes)
    except ServicoIndisponivelErro:
        logger.warning("frete_usando_tabela_por_falha_no_agregador")
        return None


def _aplicar_frete_gratis(
    cotacoes: list[CotacaoExterna], config_loja: ConfiguracoesLoja, valor_produtos: int
) -> list[OpcaoFrete]:
    """RN-DES-05: acima do valor configurado, a opção MAIS BARATA sai de graça [PROP]."""
    gratis = (
        config_loja.frete_gratis_ativo
        and valor_produtos >= config_loja.frete_gratis_valor_minimo_centavos
    )
    ordenadas = sorted(cotacoes, key=lambda c: (c.preco_centavos, c.prazo_dias_uteis))
    opcoes = []
    for indice, cotacao in enumerate(ordenadas):
        opcao = OpcaoFrete(
            codigo=cotacao.codigo,
            servico=cotacao.servico,
            transportadora=cotacao.transportadora,
            preco_centavos=cotacao.preco_centavos,
            preco_original_centavos=cotacao.preco_centavos,
            prazo_dias_uteis=cotacao.prazo_dias_uteis,
        )
        if gratis and indice == 0:
            opcao = replace(opcao, preco_centavos=0, gratis=True)
        opcoes.append(opcao)
    return opcoes


async def cotar(
    db: AsyncSession, cep: str, volumes: list[VolumeFrete], valor_produtos_centavos: int
) -> list[OpcaoFrete]:
    """RN-FRE-01: frete pelo CEP de destino, peso e dimensões dos itens."""
    if not volumes:
        raise DadosInvalidosErro("Adicione produtos para calcular o frete.")
    endereco = await obter_consultor_cep().consultar(cep)
    if endereco is None:
        raise NaoEncontradoErro("CEP não encontrado.", codigo="CEP_NAO_ENCONTRADO")

    config_loja = await obter_configuracoes_loja(db)
    cotacoes = await _cotar_externo(config_loja, cep, volumes)
    if not cotacoes:
        peso_total = sum(v.peso_gramas * v.quantidade for v in volumes)
        cotacoes = _cotar_pela_tabela(await listar_tabela(db), endereco.uf, peso_total)
    if not cotacoes:
        raise RegraNegocioErro(
            "Ainda não entregamos neste CEP com este peso. Fale com o atendimento.",
            codigo="SEM_OPCAO_FRETE",
        )
    return _aplicar_frete_gratis(cotacoes, config_loja, valor_produtos_centavos)
