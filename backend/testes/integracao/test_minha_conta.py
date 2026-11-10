"""Minha conta: perfil, endereços (com IDOR), CEP e LGPD (RF-CLI-05, RF-CLI-15)."""

from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integracoes.cep.viacep import ConsultorViaCep
from app.modulos.usuarios.modelos import Endereco, Usuario
from app.nucleo.erros import ServicoIndisponivelErro
from testes.conftest import SENHA_PADRAO, ativar_csrf, dados_pf

URL_ENDERECOS = "/api/v1/minha-conta/enderecos"


def endereco(**sobrescrever: Any) -> dict[str, Any]:
    dados: dict[str, Any] = {
        "apelido": "Fábrica",
        "destinatario": "Maria da Silva",
        "cep": "01310-100",
        "logradouro": "Avenida Paulista",
        "numero": "1000",
        "complemento": "Galpão 2",
        "bairro": "Bela Vista",
        "cidade": "São Paulo",
        "uf": "sp",
        "codigo_ibge": "3550308",
    }
    dados.update(sobrescrever)
    return dados


class TestPerfil:
    async def test_exige_login(self, cliente: AsyncClient) -> None:
        resposta = await cliente.get("/api/v1/minha-conta")
        assert resposta.status_code == 401
        assert resposta.json()["erro"]["codigo"] == "NAO_AUTENTICADO"

    async def test_obter_e_atualizar(self, cliente_pf: AsyncClient) -> None:
        perfil = (await cliente_pf.get("/api/v1/minha-conta")).json()
        assert perfil["cpf"] == "52998224725"

        resposta = await cliente_pf.patch(
            "/api/v1/minha-conta", json={"nome": "Maria Souza", "telefone": "11 91234-5678"}
        )
        assert resposta.status_code == 200
        assert resposta.json()["nome"] == "Maria Souza"
        assert resposta.json()["telefone"] == "+5511912345678"

    async def test_nao_altera_email_nem_documento(self, cliente_pf: AsyncClient) -> None:
        resposta = await cliente_pf.patch("/api/v1/minha-conta", json={"cpf": "11144477735"})
        assert resposta.status_code == 422

    async def test_pf_nao_recebe_campos_de_pj(self, cliente_pf: AsyncClient) -> None:
        resposta = await cliente_pf.patch(
            "/api/v1/minha-conta", json={"razao_social": "Empresa X Ltda"}
        )
        assert resposta.status_code == 422
        assert resposta.json()["erro"]["detalhes"][0]["campo"] == "razao_social"

    async def test_campo_obrigatorio_nao_pode_ser_nulo(self, cliente_pf: AsyncClient) -> None:
        resposta = await cliente_pf.patch("/api/v1/minha-conta", json={"nome": None})
        assert resposta.status_code == 422

    async def test_atualizacao_vazia_nao_altera(self, cliente_pf: AsyncClient) -> None:
        assert (await cliente_pf.patch("/api/v1/minha-conta", json={})).status_code == 200


class TestEnderecos:
    async def test_crud_e_principal(self, cliente_pf: AsyncClient) -> None:
        primeiro = (await cliente_pf.post(URL_ENDERECOS, json=endereco())).json()
        assert primeiro["eh_principal"] is True  # primeiro endereço vira principal
        assert primeiro["cep"] == "01310100"
        assert primeiro["uf"] == "SP"

        segundo = (
            await cliente_pf.post(URL_ENDERECOS, json=endereco(apelido="Escritório", numero="5"))
        ).json()
        assert segundo["eh_principal"] is False

        await cliente_pf.post(f"{URL_ENDERECOS}/{segundo['id']}/principal")
        lista = (await cliente_pf.get(URL_ENDERECOS)).json()
        assert [e["eh_principal"] for e in lista] == [False, True]

        alterado = await cliente_pf.put(
            f"{URL_ENDERECOS}/{primeiro['id']}", json=endereco(numero="2000")
        )
        assert alterado.json()["numero"] == "2000"

        # Remover o principal promove o restante.
        assert (await cliente_pf.delete(f"{URL_ENDERECOS}/{segundo['id']}")).status_code == 204
        lista = (await cliente_pf.get(URL_ENDERECOS)).json()
        assert len(lista) == 1
        assert lista[0]["eh_principal"] is True

    async def test_validacao(self, cliente_pf: AsyncClient) -> None:
        resposta = await cliente_pf.post(URL_ENDERECOS, json=endereco(cep="123", uf="ZZ"))
        campos = {d["campo"] for d in resposta.json()["erro"]["detalhes"]}
        assert {"cep", "uf"} <= campos

    async def test_limite_de_enderecos(self, cliente_pf: AsyncClient) -> None:
        for i in range(10):
            await cliente_pf.post(URL_ENDERECOS, json=endereco(numero=str(i)))
        resposta = await cliente_pf.post(URL_ENDERECOS, json=endereco())
        assert resposta.json()["erro"]["codigo"] == "LIMITE_ENDERECOS"

    async def test_nao_acessa_endereco_de_outro_cliente(
        self, cliente_pf: AsyncClient, novo_cliente: Any
    ) -> None:
        """IDOR (doc 05): trocar o ID na URL não dá acesso ao endereço de outra pessoa."""
        alheio = (await cliente_pf.post(URL_ENDERECOS, json=endereco())).json()
        async with novo_cliente() as invasor:
            await invasor.post(
                "/api/v1/auth/cadastro",
                json=dados_pf(email="invasor@x.com", cpf="11144477735"),
            )
            ativar_csrf(invasor)
            url = f"{URL_ENDERECOS}/{alheio['id']}"
            assert (await invasor.put(url, json=endereco())).status_code == 404
            assert (await invasor.delete(url)).status_code == 404
            assert (await invasor.post(f"{url}/principal")).status_code == 404
            assert (await invasor.get(URL_ENDERECOS)).json() == []


class TestCep:
    async def test_cep_encontrado(self, cliente: AsyncClient) -> None:
        resposta = await cliente.get("/api/v1/cep/01310-100")
        assert resposta.status_code == 200
        assert resposta.json()["cidade"] == "São Paulo"

    async def test_cep_inexistente_e_invalido(self, cliente: AsyncClient) -> None:
        assert (await cliente.get("/api/v1/cep/99999999")).status_code == 404
        assert (await cliente.get("/api/v1/cep/123")).status_code == 422

    async def test_viacep_sucesso_inexistente_e_cache(self) -> None:
        chamadas: list[str] = []

        def responder(requisicao: httpx.Request) -> httpx.Response:
            chamadas.append(str(requisicao.url))
            if "99999999" in str(requisicao.url):
                return httpx.Response(200, json={"erro": "true"})
            return httpx.Response(
                200,
                json={
                    "logradouro": "Praça da Sé",
                    "bairro": "Sé",
                    "localidade": "São Paulo",
                    "uf": "SP",
                    "ibge": "3550308",
                },
            )

        consultor = ConsultorViaCep(httpx.AsyncClient(transport=httpx.MockTransport(responder)))
        endereco_cep = await consultor.consultar("01001000")
        assert endereco_cep is not None
        assert endereco_cep.logradouro == "Praça da Sé"
        await consultor.consultar("01001000")
        assert len(chamadas) == 1  # segunda consulta veio do cache
        assert await consultor.consultar("99999999") is None

    async def test_viacep_fora_do_ar(self) -> None:
        def falhar(_: httpx.Request) -> httpx.Response:
            raise httpx.ConnectTimeout("timeout")

        consultor = ConsultorViaCep(httpx.AsyncClient(transport=httpx.MockTransport(falhar)))
        with pytest.raises(ServicoIndisponivelErro):
            await consultor.consultar("01001000")


class TestLgpd:
    async def test_exportar_meus_dados(self, cliente_pf: AsyncClient) -> None:
        await cliente_pf.post(URL_ENDERECOS, json=endereco())
        resposta = await cliente_pf.get("/api/v1/minha-conta/exportar")
        assert resposta.status_code == 200
        assert "attachment" in resposta.headers["content-disposition"]
        dados = resposta.json()
        assert dados["perfil"]["cpf"] == "52998224725"
        assert len(dados["enderecos"]) == 1
        assert {c["documento"] for c in dados["consentimentos"]} == {"TERMOS", "PRIVACIDADE"}
        assert "senha_hash" not in dados["perfil"]

    async def test_excluir_conta_anonimiza(self, cliente_pf: AsyncClient, db: AsyncSession) -> None:
        await cliente_pf.post(URL_ENDERECOS, json=endereco())
        errada = await cliente_pf.post("/api/v1/minha-conta/excluir", json={"senha": "x"})
        assert errada.status_code == 422

        resposta = await cliente_pf.post(
            "/api/v1/minha-conta/excluir", json={"senha": SENHA_PADRAO}
        )
        assert resposta.status_code == 200

        usuario = await db.scalar(select(Usuario))
        assert usuario is not None
        assert usuario.nome == "Titular removido"
        assert usuario.cpf is None
        assert usuario.email.endswith("@anonimizado.invalid")
        assert usuario.anonimizado_em is not None
        assert await db.scalar(select(Endereco)) is None

        # Sessão encerrada; login com os dados antigos não funciona mais.
        assert (await cliente_pf.get("/api/v1/minha-conta")).status_code == 401
        login = await cliente_pf.post(
            "/api/v1/auth/entrar", json={"email": "maria@exemplo.com.br", "senha": SENHA_PADRAO}
        )
        assert login.status_code == 401

    async def test_cpf_liberado_apos_exclusao(self, cliente_pf: AsyncClient) -> None:
        await cliente_pf.post("/api/v1/minha-conta/excluir", json={"senha": SENHA_PADRAO})
        novo = await cliente_pf.post("/api/v1/auth/cadastro", json=dados_pf())
        assert novo.status_code == 201
