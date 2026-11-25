"""Regras de frete: escolha da faixa na tabela, frete grátis e adaptador do Melhor Envio."""

import json

import httpx
import pytest

from app.integracoes.frete.base import CotacaoExterna, VolumeFrete
from app.integracoes.frete.melhor_envio import CotadorMelhorEnvio
from app.modulos.configuracoes.servico import ConfiguracoesLoja
from app.modulos.frete.modelos import FaixaFrete
from app.modulos.frete.servico import _aplicar_frete_gratis, _cotar_pela_tabela
from app.nucleo.erros import ServicoIndisponivelErro

FAIXAS = [
    FaixaFrete(id=1, servico="Econômico", uf="*", peso_maximo_gramas=1000, preco_centavos=2000, prazo_dias_uteis=8),
    FaixaFrete(id=2, servico="Econômico", uf="*", peso_maximo_gramas=5000, preco_centavos=3000, prazo_dias_uteis=9),
    FaixaFrete(id=3, servico="Econômico", uf="SP", peso_maximo_gramas=5000, preco_centavos=1500, prazo_dias_uteis=3),
    FaixaFrete(id=4, servico="Expresso", uf="*", peso_maximo_gramas=1000, preco_centavos=4000, prazo_dias_uteis=2),
]  # fmt: skip


class TestTabela:
    def test_menor_faixa_que_comporta_o_peso(self) -> None:
        cotacoes = {c.servico: c for c in _cotar_pela_tabela(FAIXAS, "RJ", 800)}
        assert cotacoes["Econômico"].preco_centavos == 2000
        assert cotacoes["Expresso"].preco_centavos == 4000

    def test_uf_especifica_tem_prioridade(self) -> None:
        cotacoes = {c.servico: c for c in _cotar_pela_tabela(FAIXAS, "SP", 800)}
        assert cotacoes["Econômico"].preco_centavos == 1500
        assert cotacoes["Econômico"].codigo == "tabela:3"

    def test_servico_sem_faixa_para_o_peso_nao_aparece(self) -> None:
        cotacoes = _cotar_pela_tabela(FAIXAS, "RJ", 3000)
        assert [c.servico for c in cotacoes] == ["Econômico"]
        assert _cotar_pela_tabela(FAIXAS, "RJ", 99999) == []


class TestFreteGratis:
    COTACOES = (
        CotacaoExterna("a", "Expresso", "X", 4000, 2),
        CotacaoExterna("b", "Econômico", "X", 2000, 8),
    )

    def test_desligado(self) -> None:
        opcoes = _aplicar_frete_gratis(list(self.COTACOES), ConfiguracoesLoja(), 999999)
        assert [o.gratis for o in opcoes] == [False, False]
        assert opcoes[0].servico == "Econômico"  # ordenado pelo mais barato

    def test_acima_do_valor_a_opcao_mais_barata_fica_gratis(self) -> None:
        config = ConfiguracoesLoja(
            frete_gratis_ativo=True, frete_gratis_valor_minimo_centavos=30000
        )
        abaixo = _aplicar_frete_gratis(list(self.COTACOES), config, 29999)
        assert not any(o.gratis for o in abaixo)
        acima = _aplicar_frete_gratis(list(self.COTACOES), config, 30000)
        assert (acima[0].gratis, acima[0].preco_centavos, acima[0].preco_original_centavos) == (
            True, 0, 2000,
        )  # fmt: skip
        assert acima[1].preco_centavos == 4000


VOLUME = VolumeFrete(1, 2, 250, 50, 200, 205, 2890)


class TestMelhorEnvio:
    async def test_monta_requisicao_e_interpreta_resposta(self) -> None:
        recebido: dict[str, object] = {}

        def responder(requisicao: httpx.Request) -> httpx.Response:
            recebido["url"] = str(requisicao.url)
            recebido["auth"] = requisicao.headers["authorization"]
            recebido["corpo"] = json.loads(requisicao.content)
            return httpx.Response(
                200,
                json=[
                    {"id": 1, "name": "PAC", "price": "23.45", "delivery_time": 7,
                     "company": {"name": "Correios"}},
                    {"id": 2, "name": "SEDEX", "error": "Serviço indisponível para o trecho"},
                    {"id": 3, "name": "Quebrado"},
                ],
            )  # fmt: skip

        cotador = CotadorMelhorEnvio(
            "token-teste", "sandbox", "Elicibelts",
            cliente=httpx.AsyncClient(transport=httpx.MockTransport(responder)),
        )  # fmt: skip
        cotacoes = await cotador.cotar("01310100", "20040002", [VOLUME])

        assert str(recebido["url"]).startswith("https://sandbox.melhorenvio.com.br")
        assert recebido["auth"] == "Bearer token-teste"
        produto = recebido["corpo"]["products"][0]  # type: ignore[index]
        assert produto == {
            "id": "1", "width": 20, "height": 5, "length": 21, "weight": 0.25,
            "insurance_value": 28.9, "quantity": 2,
        }  # fmt: skip
        assert cotacoes == [CotacaoExterna("me:1", "PAC", "Correios", 2345, 7)]

    async def test_falha_vira_servico_indisponivel(self) -> None:
        def falhar(_: httpx.Request) -> httpx.Response:
            return httpx.Response(500)

        cotador = CotadorMelhorEnvio(
            "t", "producao", "Elicibelts", httpx.AsyncClient(transport=httpx.MockTransport(falhar))
        )
        with pytest.raises(ServicoIndisponivelErro):
            await cotador.cotar("01310100", "20040002", [VOLUME])
