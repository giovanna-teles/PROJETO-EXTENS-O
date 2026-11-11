"""Configurações da loja (frete grátis, pedido mínimo, CEP de origem, provedor de frete).

Os padrões abaixo deixam tudo DESLIGADO/zerado: nenhuma regra comercial é inventada —
o administrador decide os valores na tela de Configurações.
"""

from typing import Annotated, Literal

from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.compartilhado.esquemas import EsquemaEntrada
from app.compartilhado.validadores import Cep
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
