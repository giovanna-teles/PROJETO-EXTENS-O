"""Consulta de CEP SIMULADA — usada nos testes (sem depender da internet)."""

from app.integracoes.cep.base import EnderecoCep

CEPS_CONHECIDOS = {
    "01310100": EnderecoCep(
        cep="01310100",
        logradouro="Avenida Paulista",
        bairro="Bela Vista",
        cidade="São Paulo",
        uf="SP",
        codigo_ibge="3550308",
    ),
    "20040002": EnderecoCep(
        cep="20040002",
        logradouro="Rua da Assembleia",
        bairro="Centro",
        cidade="Rio de Janeiro",
        uf="RJ",
        codigo_ibge="3304557",
    ),
}


class ConsultorCepSimulado:
    async def consultar(self, cep: str) -> EnderecoCep | None:
        return CEPS_CONHECIDOS.get(cep)
