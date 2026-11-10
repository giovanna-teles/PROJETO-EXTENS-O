"""Cadastro, confirmação de e-mail, login, 2FA, sessões e senhas (RF-CLI-01..04, RF-ADM-01)."""

from datetime import timedelta

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modulos.auditoria.modelos import LogAuditoria
from app.modulos.autenticacao import servico
from app.modulos.autenticacao.dependencias import COOKIE_CSRF, COOKIE_SESSAO
from app.modulos.autenticacao.modelos import Sessao
from app.modulos.usuarios.modelos import Consentimento, Usuario
from app.nucleo.banco import agora_utc
from app.nucleo.config import Configuracoes
from app.nucleo.erros import ConflitoErro
from testes.conftest import (
    CNPJ_ALFANUMERICO_VALIDO,
    SENHA_PADRAO,
    AdminTeste,
    ativar_csrf,
    dados_pf,
    dados_pj,
    extrair_token,
    ler_emails,
)

URL_CADASTRO = "/api/v1/auth/cadastro"
URL_ENTRAR = "/api/v1/auth/entrar"


class TestCadastro:
    async def test_cadastro_pf_completo(
        self, cliente: AsyncClient, db: AsyncSession, config_teste: Configuracoes
    ) -> None:
        resposta = await cliente.post(URL_CADASTRO, json=dados_pf(email="Maria@Exemplo.com.br"))
        assert resposta.status_code == 201
        usuario = resposta.json()["usuario"]
        assert usuario["email"] == "maria@exemplo.com.br"  # e-mail normalizado
        assert usuario["perfil"] == "CLIENTE"
        assert usuario["email_confirmado"] is False
        # Sessão iniciada automaticamente, com cookie httpOnly.
        assert COOKIE_SESSAO in resposta.cookies
        assert "httponly" in resposta.headers["set-cookie"].lower()
        assert "samesite=strict" in resposta.headers["set-cookie"].lower()

        registro = await db.scalar(select(Usuario))
        assert registro is not None
        assert registro.cpf == "52998224725"
        assert registro.telefone == "+5511987654321"
        assert registro.senha_hash.startswith("$argon2id$")
        assert SENHA_PADRAO not in registro.senha_hash

        # RF-CLI-02: aceite dos termos e da política registrado com versão.
        consentimentos = list(await db.scalars(select(Consentimento)))
        assert {c.documento for c in consentimentos} == {"TERMOS", "PRIVACIDADE"}

        # RF-CLI-03: e-mail de confirmação enviado.
        emails = ler_emails(config_teste, "maria@exemplo.com.br")
        assert len(emails) == 1
        assert "http://loja.teste/confirmar-email?token=" in emails[0]["texto"]

    async def test_cadastro_pj_com_cnpj_alfanumerico(
        self, cliente: AsyncClient, db: AsyncSession
    ) -> None:
        resposta = await cliente.post(
            URL_CADASTRO, json=dados_pj(cnpj="12.abc.345/01de-35", inscricao_estadual="110.042")
        )
        assert resposta.status_code == 201, resposta.text
        registro = await db.scalar(select(Usuario))
        assert registro is not None
        assert registro.cnpj == CNPJ_ALFANUMERICO_VALIDO
        assert registro.inscricao_estadual == "110042"
        assert registro.cpf is None

    @pytest.mark.parametrize(
        ("alteracao", "campo"),
        [
            ({"cpf": "111.111.111-11"}, "cpf"),
            ({"email": "nao-e-email"}, "email"),
            ({"telefone": "123"}, "telefone"),
            ({"nome": "Jo"}, "nome"),
            ({"aceite_termos": False}, "aceite_termos"),
            ({"data_nascimento": "2999-01-01"}, "data_nascimento"),
        ],
    )
    async def test_validacoes_pf(
        self, cliente: AsyncClient, alteracao: dict[str, object], campo: str
    ) -> None:
        resposta = await cliente.post(URL_CADASTRO, json=dados_pf(**alteracao))
        assert resposta.status_code == 422
        campos = [d["campo"].split(".")[-1] for d in resposta.json()["erro"]["detalhes"]]
        assert campo in campos

    async def test_pj_exige_campos_de_empresa(self, cliente: AsyncClient) -> None:
        dados = dados_pj()
        del dados["razao_social"]
        resposta = await cliente.post(URL_CADASTRO, json=dados)
        assert resposta.status_code == 422
        detalhes = resposta.json()["erro"]["detalhes"]
        assert any(d["campo"].endswith("razao_social") for d in detalhes)
        assert detalhes[0]["mensagem"] == "Campo obrigatório."

    async def test_campo_desconhecido_recusado(self, cliente: AsyncClient) -> None:
        resposta = await cliente.post(URL_CADASTRO, json=dados_pf(perfil="ADMIN"))
        assert resposta.status_code == 422  # ninguém vira admin pelo cadastro (RN-ADM-01)

    async def test_senha_fraca(self, cliente: AsyncClient) -> None:
        resposta = await cliente.post(URL_CADASTRO, json=dados_pf(senha="senha12345"))
        assert resposta.status_code == 422
        detalhes = resposta.json()["erro"]["detalhes"]
        assert detalhes[0]["campo"] == "senha"
        assert "comum" in detalhes[0]["mensagem"]

    @pytest.mark.parametrize(
        ("alteracao", "codigo"),
        [
            ({"cpf": "111.444.777-35"}, "EMAIL_JA_CADASTRADO"),
            ({"email": "outro@exemplo.com.br"}, "CPF_JA_CADASTRADO"),
        ],
    )
    async def test_duplicidades(
        self, cliente: AsyncClient, alteracao: dict[str, str], codigo: str
    ) -> None:
        assert (await cliente.post(URL_CADASTRO, json=dados_pf())).status_code == 201
        resposta = await cliente.post(URL_CADASTRO, json=dados_pf(**alteracao))
        assert resposta.status_code == 409
        assert resposta.json()["erro"]["codigo"] == codigo

    async def test_cnpj_duplicado(self, cliente: AsyncClient) -> None:
        assert (await cliente.post(URL_CADASTRO, json=dados_pj())).status_code == 201
        resposta = await cliente.post(URL_CADASTRO, json=dados_pj(email="outro@empresa.com"))
        assert resposta.json()["erro"]["codigo"] == "CNPJ_JA_CADASTRADO"

    async def test_limite_de_cadastros_por_ip(self, cliente: AsyncClient) -> None:
        cpfs = ["52998224725", "11144477735", "39053344705", "12345678909", "98765432100"]
        for i, cpf in enumerate(cpfs):
            dados = dados_pf(email=f"c{i}@x.com.br", cpf=cpf)
            assert (await cliente.post(URL_CADASTRO, json=dados)).status_code == 201
        resposta = await cliente.post(URL_CADASTRO, json=dados_pf(email="c9@x.com.br"))
        assert resposta.status_code == 429
        assert "retry-after" in resposta.headers


class TestConfirmacaoEmail:
    async def test_confirma_com_token_de_uso_unico(
        self, cliente_pf: AsyncClient, config_teste: Configuracoes
    ) -> None:
        token = extrair_token(ler_emails(config_teste, "maria@exemplo.com.br")[0])
        resposta = await cliente_pf.post("/api/v1/auth/confirmar-email", json={"token": token})
        assert resposta.status_code == 200
        sessao = (await cliente_pf.get("/api/v1/auth/sessao")).json()
        assert sessao["usuario"]["email_confirmado"] is True

        reuso = await cliente_pf.post("/api/v1/auth/confirmar-email", json={"token": token})
        assert reuso.status_code == 422
        assert reuso.json()["erro"]["codigo"] == "TOKEN_INVALIDO"

    async def test_token_inexistente(self, cliente: AsyncClient) -> None:
        resposta = await cliente.post("/api/v1/auth/confirmar-email", json={"token": "x" * 43})
        assert resposta.json()["erro"]["codigo"] == "TOKEN_INVALIDO"

    async def test_reenviar_confirmacao(
        self, cliente_pf: AsyncClient, config_teste: Configuracoes
    ) -> None:
        resposta = await cliente_pf.post("/api/v1/auth/reenviar-confirmacao")
        assert resposta.status_code == 200
        assert len(ler_emails(config_teste, "maria@exemplo.com.br")) == 2

        token = extrair_token(ler_emails(config_teste, "maria@exemplo.com.br")[-1])
        await cliente_pf.post("/api/v1/auth/confirmar-email", json={"token": token})
        de_novo = await cliente_pf.post("/api/v1/auth/reenviar-confirmacao")
        assert de_novo.json()["erro"]["codigo"] == "EMAIL_JA_CONFIRMADO"


class TestLogin:
    async def test_login_e_logout(self, cliente: AsyncClient, novo_cliente: object) -> None:
        await cliente.post(URL_CADASTRO, json=dados_pf())
        async with novo_cliente() as outro:  # type: ignore[operator]
            resposta = await outro.post(
                URL_ENTRAR, json={"email": "MARIA@exemplo.com.br", "senha": SENHA_PADRAO}
            )
            assert resposta.status_code == 200
            assert resposta.json()["usuario"]["nome"] == "Maria da Silva"
            ativar_csrf(outro)

            sair = await outro.post("/api/v1/auth/sair")
            assert sair.status_code == 200
            sessao = (await outro.get("/api/v1/auth/sessao")).json()
            assert sessao["usuario"] is None

    async def test_mensagem_generica_para_email_inexistente_e_senha_errada(
        self, cliente: AsyncClient
    ) -> None:
        await cliente.post(URL_CADASTRO, json=dados_pf())
        r1 = await cliente.post(URL_ENTRAR, json={"email": "nao@existe.com", "senha": "x"})
        r2 = await cliente.post(
            URL_ENTRAR, json={"email": "maria@exemplo.com.br", "senha": "Errada12345"}
        )
        assert r1.status_code == r2.status_code == 401
        assert r1.json()["erro"]["mensagem"] == r2.json()["erro"]["mensagem"]

    async def test_bloqueio_progressivo_apos_10_falhas(
        self, cliente: AsyncClient, db: AsyncSession, config_teste: Configuracoes
    ) -> None:
        config_teste.limite_tentativas_por_minuto = 100  # isola o bloqueio por conta
        await cliente.post(URL_CADASTRO, json=dados_pf())
        for _ in range(10):
            await cliente.post(
                URL_ENTRAR, json={"email": "maria@exemplo.com.br", "senha": "Errada12345"}
            )
        resposta = await cliente.post(
            URL_ENTRAR, json={"email": "maria@exemplo.com.br", "senha": SENHA_PADRAO}
        )
        assert resposta.status_code == 401
        assert resposta.json()["erro"]["codigo"] == "CONTA_BLOQUEADA_TEMPORARIAMENTE"
        acoes = set(await db.scalars(select(LogAuditoria.acao)))
        assert "CONTA_BLOQUEADA_POR_TENTATIVAS" in acoes

        # Passado o bloqueio, a senha certa volta a funcionar e zera o contador.
        usuario = await db.scalar(select(Usuario))
        assert usuario is not None
        usuario.bloqueado_ate = agora_utc() - timedelta(seconds=1)
        await db.commit()
        ok = await cliente.post(
            URL_ENTRAR, json={"email": "maria@exemplo.com.br", "senha": SENHA_PADRAO}
        )
        assert ok.status_code == 200
        await db.refresh(usuario)
        assert usuario.tentativas_login_falhas == 0

    async def test_limite_de_tentativas_por_minuto(self, cliente: AsyncClient) -> None:
        for _ in range(5):
            await cliente.post(URL_ENTRAR, json={"email": "a@b.com", "senha": "x"})
        resposta = await cliente.post(URL_ENTRAR, json={"email": "a@b.com", "senha": "x"})
        assert resposta.status_code == 429

    async def test_sessao_expirada_e_recusada(
        self, cliente_pf: AsyncClient, db: AsyncSession
    ) -> None:
        sessao = await db.scalar(select(Sessao))
        assert sessao is not None
        sessao.expira_em = agora_utc() - timedelta(seconds=1)
        await db.commit()
        resposta = await cliente_pf.get("/api/v1/minha-conta")
        assert resposta.status_code == 401

    async def test_sessao_renovada_por_atividade(
        self, cliente_pf: AsyncClient, db: AsyncSession
    ) -> None:
        sessao = await db.scalar(select(Sessao))
        assert sessao is not None
        quase_vencendo = agora_utc() + timedelta(minutes=5)
        sessao.expira_em = quase_vencendo
        await db.commit()
        assert (await cliente_pf.get("/api/v1/minha-conta")).status_code == 200
        await db.refresh(sessao)
        assert sessao.expira_em > quase_vencendo + timedelta(hours=1)

    async def test_token_de_sessao_invalido(self, cliente: AsyncClient) -> None:
        cliente.cookies.set(COOKIE_SESSAO, "token-falso")
        assert (await cliente.get("/api/v1/minha-conta")).status_code == 401


class TestCsrf:
    async def test_escrita_sem_cabecalho_csrf_e_recusada(self, cliente_pf: AsyncClient) -> None:
        del cliente_pf.headers["X-CSRF-Token"]
        resposta = await cliente_pf.patch("/api/v1/minha-conta", json={"nome": "Outro Nome"})
        assert resposta.status_code == 403
        assert resposta.json()["erro"]["codigo"] == "CSRF_INVALIDO"

    async def test_csrf_divergente_e_recusado(self, cliente_pf: AsyncClient) -> None:
        cliente_pf.headers["X-CSRF-Token"] = "valor-diferente"
        resposta = await cliente_pf.patch("/api/v1/minha-conta", json={"nome": "Outro Nome"})
        assert resposta.status_code == 403

    async def test_leitura_nao_exige_csrf(self, cliente_pf: AsyncClient) -> None:
        del cliente_pf.headers["X-CSRF-Token"]
        assert (await cliente_pf.get("/api/v1/minha-conta")).status_code == 200
        assert cliente_pf.cookies.get(COOKIE_CSRF)


class TestSenhas:
    async def test_redefinicao_completa(
        self, cliente_pf: AsyncClient, novo_cliente: object, config_teste: Configuracoes
    ) -> None:
        async with novo_cliente() as anonimo:  # type: ignore[operator]
            resposta = await anonimo.post(
                "/api/v1/auth/esqueci-senha", json={"email": "maria@exemplo.com.br"}
            )
            assert resposta.status_code == 202
            email = ler_emails(config_teste, "maria@exemplo.com.br")[-1]
            assert "redefinir-senha?token=" in email["texto"]

            redefinir = await anonimo.post(
                "/api/v1/auth/redefinir-senha",
                json={"token": extrair_token(email), "nova_senha": "NovaCorreia2027"},
            )
            assert redefinir.status_code == 200

            login = await anonimo.post(
                URL_ENTRAR, json={"email": "maria@exemplo.com.br", "senha": "NovaCorreia2027"}
            )
            assert login.status_code == 200

        # Sessões antigas foram encerradas.
        assert (await cliente_pf.get("/api/v1/minha-conta")).status_code == 401

    async def test_esqueci_senha_nao_revela_cadastro(
        self, cliente: AsyncClient, config_teste: Configuracoes
    ) -> None:
        resposta = await cliente.post("/api/v1/auth/esqueci-senha", json={"email": "ninguem@x.com"})
        assert resposta.status_code == 202
        assert ler_emails(config_teste, "ninguem@x.com") == []

    async def test_redefinicao_com_senha_fraca_nao_consome_token(
        self, cliente_pf: AsyncClient, config_teste: Configuracoes
    ) -> None:
        await cliente_pf.post("/api/v1/auth/esqueci-senha", json={"email": "maria@exemplo.com.br"})
        token = extrair_token(ler_emails(config_teste, "maria@exemplo.com.br")[-1])
        fraca = await cliente_pf.post(
            "/api/v1/auth/redefinir-senha", json={"token": token, "nova_senha": "fraca"}
        )
        assert fraca.status_code == 422
        forte = await cliente_pf.post(
            "/api/v1/auth/redefinir-senha", json={"token": token, "nova_senha": "OutraForte2027"}
        )
        assert forte.status_code == 200

    async def test_trocar_senha(self, cliente_pf: AsyncClient) -> None:
        errada = await cliente_pf.post(
            "/api/v1/auth/trocar-senha",
            json={"senha_atual": "Errada12345", "nova_senha": "NovaCorreia2027"},
        )
        assert errada.json()["erro"]["detalhes"][0]["campo"] == "senha_atual"

        igual = await cliente_pf.post(
            "/api/v1/auth/trocar-senha",
            json={"senha_atual": SENHA_PADRAO, "nova_senha": SENHA_PADRAO},
        )
        assert igual.status_code == 422

        ok = await cliente_pf.post(
            "/api/v1/auth/trocar-senha",
            json={"senha_atual": SENHA_PADRAO, "nova_senha": "NovaCorreia2027"},
        )
        assert ok.status_code == 200
        # A sessão atual continua válida.
        assert (await cliente_pf.get("/api/v1/minha-conta")).status_code == 200


class TestAdministrador2FA:
    async def test_login_admin_exige_codigo(
        self, cliente: AsyncClient, admin_logado: AdminTeste
    ) -> None:
        etapa1 = await cliente.post(
            URL_ENTRAR, json={"email": admin_logado.email, "senha": SENHA_PADRAO}
        )
        assert etapa1.status_code == 200
        assert etapa1.json() == {"requer_2fa": True, "usuario": None}
        assert COOKIE_SESSAO not in etapa1.cookies

        errado = await cliente.post(
            URL_ENTRAR,
            json={"email": admin_logado.email, "senha": SENHA_PADRAO, "codigo_2fa": "000000"},
        )
        assert errado.json()["erro"]["codigo"] == "CODIGO_2FA_INVALIDO"

    async def test_codigo_de_recuperacao_uso_unico(
        self, cliente: AsyncClient, admin_logado: AdminTeste
    ) -> None:
        dados = {
            "email": admin_logado.email,
            "senha": SENHA_PADRAO,
            "codigo_2fa": admin_logado.codigos[0].lower(),
        }
        assert (await cliente.post(URL_ENTRAR, json=dados)).status_code == 200
        reuso = await cliente.post(URL_ENTRAR, json=dados)
        assert reuso.json()["erro"]["codigo"] == "CODIGO_2FA_INVALIDO"

    async def test_codigo_totp_nao_pode_ser_reutilizado(
        self, cliente: AsyncClient, admin_logado: AdminTeste
    ) -> None:
        # O fixture já usou o código atual; reutilizá-lo deve falhar.
        codigo = pyotp.TOTP(admin_logado.segredo).now()
        resposta = await cliente.post(
            URL_ENTRAR,
            json={"email": admin_logado.email, "senha": SENHA_PADRAO, "codigo_2fa": codigo},
        )
        assert resposta.status_code == 401

    async def test_apenas_um_administrador(
        self, db: AsyncSession, admin_logado: AdminTeste
    ) -> None:
        with pytest.raises(ConflitoErro, match="apenas um"):
            await servico.criar_administrador(
                db, nome="Outro", email="outro@x.com", senha=SENHA_PADRAO
            )
