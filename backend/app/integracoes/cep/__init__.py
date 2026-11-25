"""Consulta de endereço por CEP."""

from functools import lru_cache

from app.integracoes.cep.base import ConsultorCep, EnderecoCep
from app.integracoes.cep.simulado import ConsultorCepSimulado
from app.integracoes.cep.viacep import ConsultorViaCep
from app.nucleo.config import obter_configuracoes


@lru_cache
def obter_consultor_cep() -> ConsultorCep:
    if obter_configuracoes().provedor_cep == "simulado":
        return ConsultorCepSimulado()
    return ConsultorViaCep()


__all__ = ["ConsultorCep", "EnderecoCep", "obter_consultor_cep"]
