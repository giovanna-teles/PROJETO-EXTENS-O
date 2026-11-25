"""Área administrativa: permissões, gestão de clientes e auditoria (RF-ADM-18, RF-ADM-21)."""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.auditoria.modelos import LogAuditoria
from testes.conftest import SENHA_PADRAO, AdminTeste, dados_pf, dados_pj

URL_CLIENTES = "/api/v1/admin/clientes"


class TestPermissoes:
    async def test_anonimo_nao_acessa(self, cliente: AsyncClient) -> None:
        assert (await cliente.get(URL_CLIENTES)).status_code == 401
        assert (await cliente.get("/api/v1/admin/auditoria")).status_code == 401

    async def test_cliente_nao_acessa_area_admin(self, cliente_pf: AsyncClient) -> None:
        """Escalada de privilégio (doc 05): cliente logado recebe 403 em toda rota admin."""
        for url in (URL_CLIENTES, f"{URL_CLIENTES}/1", "/api/v1/admin/auditoria"):
            resposta = await cliente_pf.get(url)
            assert resposta.status_code == 403
            assert resposta.json()["erro"]["codigo"] == "ACESSO_RESTRITO_ADMIN"
        bloquear = await cliente_pf.post(f"{URL_CLIENTES}/1/bloquear", json={"motivo": "teste x"})
        assert bloquear.status_code == 403


class TestGestaoClientes:
    async def _cadastrar(self, cliente: AsyncClient) -> None:
        await cliente.post("/api/v1/auth/cadastro", json=dados_pf())
        await cliente.post("/api/v1/auth/cadastro", json=dados_pj())

    async def test_listar_buscar_filtrar(
        self, cliente: AsyncClient, admin_logado: AdminTeste
    ) -> None:
        await self._cadastrar(cliente)
        api = admin_logado.cliente

        todos = (await api.get(URL_CLIENTES)).json()
        assert todos["total"] == 2  # o admin não aparece na lista de clientes
        assert todos["total_paginas"] == 1

        pj = (await api.get(URL_CLIENTES, params={"tipo_pessoa": "PJ"})).json()
        assert [c["razao_social"] for c in pj["itens"]] == ["Indústria Exemplo Ltda"]

        por_cpf = (await api.get(URL_CLIENTES, params={"busca": "529.982"})).json()
        assert [c["nome"] for c in por_cpf["itens"]] == ["Maria da Silva"]

        por_nome = (await api.get(URL_CLIENTES, params={"busca": "indústria"})).json()
        assert por_nome["total"] == 1

        pagina = (await api.get(URL_CLIENTES, params={"tamanho": 1, "pagina": 2})).json()
        assert pagina["total_paginas"] == 2
        assert len(pagina["itens"]) == 1

        invalido = await api.get(URL_CLIENTES, params={"tamanho": 1000})
        assert invalido.status_code == 422

    async def test_bloquear_e_desbloquear(
        self, cliente_pf: AsyncClient, admin_logado: AdminTeste, db: AsyncSession
    ) -> None:
        api = admin_logado.cliente
        cliente_id = (await api.get(URL_CLIENTES)).json()["itens"][0]["id"]

        detalhe = (await api.get(f"{URL_CLIENTES}/{cliente_id}")).json()
        assert detalhe["eh_bloqueado"] is False
        assert detalhe["enderecos"] == []

        curto = await api.post(f"{URL_CLIENTES}/{cliente_id}/bloquear", json={"motivo": "x"})
        assert curto.status_code == 422

        bloqueado = await api.post(
            f"{URL_CLIENTES}/{cliente_id}/bloquear", json={"motivo": "Suspeita de fraude"}
        )
        assert bloqueado.json()["eh_bloqueado"] is True
        de_novo = await api.post(
            f"{URL_CLIENTES}/{cliente_id}/bloquear", json={"motivo": "Suspeita de fraude"}
        )
        assert de_novo.json()["erro"]["codigo"] == "JA_BLOQUEADO"

        # RN-CLI-06: sessão do cliente encerrada e novo login recusado.
        assert (await cliente_pf.get("/api/v1/minha-conta")).status_code == 401
        login = await cliente_pf.post(
            "/api/v1/auth/entrar", json={"email": "maria@exemplo.com.br", "senha": SENHA_PADRAO}
        )
        assert login.json()["erro"]["codigo"] == "CONTA_BLOQUEADA"

        filtro = (await api.get(URL_CLIENTES, params={"situacao": "bloqueados"})).json()
        assert filtro["total"] == 1

        desbloqueado = await api.post(f"{URL_CLIENTES}/{cliente_id}/desbloquear")
        assert desbloqueado.json()["eh_bloqueado"] is False
        nao_bloqueado = await api.post(f"{URL_CLIENTES}/{cliente_id}/desbloquear")
        assert nao_bloqueado.json()["erro"]["codigo"] == "NAO_BLOQUEADO"

        acoes = set(await db.scalars(select(LogAuditoria.acao)))
        assert {"CLIENTE_BLOQUEADO", "CLIENTE_DESBLOQUEADO"} <= acoes

    async def test_cliente_inexistente_ou_admin(self, admin_logado: AdminTeste) -> None:
        api = admin_logado.cliente
        assert (await api.get(f"{URL_CLIENTES}/999")).status_code == 404
        # O próprio administrador não é tratado como "cliente".
        sessao = (await api.get("/api/v1/auth/sessao")).json()
        assert (await api.get(f"{URL_CLIENTES}/{sessao['usuario']['id']}")).status_code == 404


class TestAuditoria:
    async def test_consulta_com_filtros_e_dados_mascarados(
        self, cliente: AsyncClient, admin_logado: AdminTeste
    ) -> None:
        await cliente.post("/api/v1/auth/cadastro", json=dados_pf())
        api = admin_logado.cliente

        acoes = (await api.get("/api/v1/admin/auditoria/acoes")).json()
        assert {"ADMIN_CRIADO", "LOGIN_SUCESSO", "CLIENTE_CADASTRADO"} <= set(acoes)

        cadastros = (
            await api.get("/api/v1/admin/auditoria", params={"acao": "CLIENTE_CADASTRADO"})
        ).json()
        assert cadastros["total"] == 1
        registro = cadastros["itens"][0]
        # Doc 05 §4: dados pessoais nunca aparecem completos na auditoria.
        assert registro["dados_depois"]["email"] == "ma***@exemplo.com.br"
        assert registro["dados_depois"]["cpf"] == "***.982.247-**"
        assert registro["id_correlacao"]

        por_usuario = (
            await api.get(
                "/api/v1/admin/auditoria",
                params={"usuario_id": registro["usuario_id"], "desde": "2000-01-01T00:00:00Z"},
            )
        ).json()
        assert por_usuario["total"] >= 1
        futuro = (
            await api.get("/api/v1/admin/auditoria", params={"ate": "2000-01-01T00:00:00Z"})
        ).json()
        assert futuro["total"] == 0
