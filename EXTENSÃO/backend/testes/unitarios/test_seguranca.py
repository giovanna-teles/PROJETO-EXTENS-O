"""Senhas, 2FA, criptografia, limitador e tradução de erros."""

import pyotp
import pytest

from app.modulos.autenticacao import senhas, totp
from app.nucleo import criptografia
from app.nucleo.config import Configuracoes
from app.nucleo.erros import MuitasRequisicoesErro, traduzir_erro_validacao
from app.nucleo.limitador import LimitadorTaxa


class TestPoliticaSenha:
    def test_senha_forte_aceita(self) -> None:
        assert senhas.validar_politica("CorreiaForte2026", email="maria@x.com") == []

    @pytest.mark.parametrize(
        ("senha", "trecho"),
        [
            ("curta1", "pelo menos 10"),
            ("somenteletras", "letras e números"),
            ("1234567890123", "letras e números"),
            ("senha12345", "muito comum"),
            ("a1" * 70, "no máximo"),
            ("mariasilva2026", "e-mail"),
        ],
    )
    def test_senhas_recusadas(self, senha: str, trecho: str) -> None:
        problemas = senhas.validar_politica(senha, email="mariasilva@x.com")
        assert any(trecho in p for p in problemas), problemas


@pytest.mark.usefixtures("config_teste")
class TestHashSenha:
    async def test_hash_e_verificacao(self) -> None:
        hash_ = await senhas.gerar_hash("CorreiaForte2026")
        assert hash_.startswith("$argon2id$")
        assert await senhas.verificar_senha(hash_, "CorreiaForte2026")
        assert not await senhas.verificar_senha(hash_, "OutraSenha2026")

    async def test_hash_invalido_nao_quebra(self) -> None:
        assert not await senhas.verificar_senha("nao-e-um-hash", "x")
        assert senhas.precisa_rehash("nao-e-um-hash")

    async def test_verificacao_ficticia(self) -> None:
        await senhas.verificar_senha_ficticia("qualquer")


class TestTotp:
    def test_codigo_atual_valido_e_nao_reutilizavel(self) -> None:
        segredo = totp.gerar_segredo()
        codigo = pyotp.TOTP(segredo).now()
        contador = totp.verificar_codigo(segredo, codigo, None)
        assert contador is not None
        # Reuso do mesmo código é recusado (proteção contra replay).
        assert totp.verificar_codigo(segredo, codigo, contador) is None

    def test_tolerancia_de_relogio(self) -> None:
        segredo = totp.gerar_segredo()
        instante = 1_800_000_000
        codigo_anterior = pyotp.TOTP(segredo).at(instante - 30)
        assert totp.verificar_codigo(segredo, codigo_anterior, None, agora=instante) is not None
        codigo_antigo = pyotp.TOTP(segredo).at(instante - 120)
        assert totp.verificar_codigo(segredo, codigo_antigo, None, agora=instante) is None

    @pytest.mark.parametrize("codigo", ["", "12345", "abcdef", "1234567"])
    def test_formato_invalido(self, codigo: str) -> None:
        assert totp.verificar_codigo(totp.gerar_segredo(), codigo, None) is None

    def test_codigos_recuperacao(self) -> None:
        codigos = totp.gerar_codigos_recuperacao()
        assert len(codigos) == 8
        assert len(set(codigos)) == 8
        assert all(len(c) == 9 and c[4] == "-" for c in codigos)
        assert totp.hash_codigo_recuperacao(codigos[0].lower().replace("-", "")) == (
            totp.hash_codigo_recuperacao(codigos[0])
        )

    def test_uri(self) -> None:
        uri = totp.uri_provisionamento("JBSWY3DPEHPK3PXP", "admin@x.com")
        assert uri.startswith("otpauth://totp/Elicibelts:admin%40x.com")


class TestCriptografia:
    def test_cifrar_e_decifrar_com_chave_gerada(self, config_teste: Configuracoes) -> None:
        cifrado = criptografia.cifrar("segredo")
        assert cifrado != "segredo"
        assert criptografia.decifrar(cifrado) == "segredo"
        assert config_teste.caminho_chave_local.is_file()
        # Uma nova "inicialização" reaproveita a mesma chave do arquivo.
        criptografia.limpar_cache()
        assert criptografia.decifrar(cifrado) == "segredo"


class TestLimitador:
    def test_bloqueia_apos_limite(self) -> None:
        limitador = LimitadorTaxa()
        for _ in range(3):
            limitador.registrar("chave", 3)
        with pytest.raises(MuitasRequisicoesErro) as erro:
            limitador.registrar("chave", 3)
        assert erro.value.cabecalhos is not None
        assert int(erro.value.cabecalhos["Retry-After"]) > 0
        limitador.registrar("outra-chave", 3)  # chaves independentes

    def test_janela_expira(self, monkeypatch: pytest.MonkeyPatch) -> None:
        relogio = iter([100.0, 100.5, 161.0])
        monkeypatch.setattr("app.nucleo.limitador.time.monotonic", lambda: next(relogio))
        limitador = LimitadorTaxa()
        limitador.registrar("c", 1)  # t=100
        with pytest.raises(MuitasRequisicoesErro):
            limitador.registrar("c", 1)  # t=100.5: ainda dentro da janela de 60 s
        limitador.registrar("c", 1)  # t=161: janela expirou, volta a permitir

    def test_remove_chaves_expiradas_quando_cresce(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("app.nucleo.limitador._MAXIMO_CHAVES", 2)
        relogio = iter([0.0, 100.0, 200.0, 300.0])
        monkeypatch.setattr("app.nucleo.limitador.time.monotonic", lambda: next(relogio))
        limitador = LimitadorTaxa()
        for i in range(4):
            limitador.registrar(f"c{i}", 5)  # cada chave fica "velha" antes da próxima
        assert len(limitador._eventos) <= 2


class TestTraducaoErros:
    @pytest.mark.parametrize(
        ("erro", "esperado"),
        [
            ({"type": "missing"}, "Campo obrigatório."),
            ({"type": "string_too_short", "ctx": {"min_length": 3}}, "pelo menos 3"),
            ({"type": "string_too_long", "ctx": {"max_length": 9}}, "no máximo 9"),
            ({"type": "greater_than_equal", "ctx": {"ge": 1}}, "no mínimo 1"),
            ({"type": "less_than_equal", "ctx": {"le": 100}}, "no máximo 100"),
            ({"type": "value_error", "msg": "value is not a valid email address"}, "E-mail"),
            ({"type": "value_error", "msg": "Value error, Algo"}, "Algo"),
            ({"type": "desconhecido", "msg": "original"}, "original"),
        ],
    )
    def test_traducoes(self, erro: dict[str, object], esperado: str) -> None:
        assert esperado in traduzir_erro_validacao(erro)
