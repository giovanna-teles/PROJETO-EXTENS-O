"""Validadores de documentos (RN-CLI-02/03) e mascaramento LGPD."""

from datetime import date, timedelta

import pytest
from pydantic import TypeAdapter, ValidationError

from app.compartilhado import validadores as v
from app.compartilhado.mascaramento import (
    mascarar_cnpj,
    mascarar_cpf,
    mascarar_dados,
    mascarar_email,
    mascarar_telefone,
)


class TestCpf:
    @pytest.mark.parametrize("cpf", ["529.982.247-25", "52998224725", "111.444.777-35"])
    def test_validos(self, cpf: str) -> None:
        assert v.validar_cpf(cpf)

    @pytest.mark.parametrize(
        "cpf", ["529.982.247-24", "11111111111", "123", "", "5299822472a", "529982247255"]
    )
    def test_invalidos(self, cpf: str) -> None:
        assert not v.validar_cpf(cpf)

    def test_normaliza_para_digitos(self) -> None:
        assert TypeAdapter(v.Cpf).validate_python("529.982.247-25") == "52998224725"


class TestCnpj:
    @pytest.mark.parametrize("cnpj", ["11.222.333/0001-81", "11222333000181"])
    def test_numerico_valido(self, cnpj: str) -> None:
        assert v.validar_cnpj(cnpj)

    def test_alfanumerico_valido(self) -> None:
        """Novo formato da Receita Federal (vigente desde julho/2026)."""
        assert v.validar_cnpj("12.ABC.345/01DE-35")
        assert v.validar_cnpj("12abc34501de35")  # minúsculas são normalizadas

    @pytest.mark.parametrize(
        "cnpj",
        ["11.222.333/0001-82", "00000000000000", "12ABC34501DE36", "12ABC34501DEAB", "123"],
    )
    def test_invalidos(self, cnpj: str) -> None:
        assert not v.validar_cnpj(cnpj)

    def test_normaliza_maiusculo_sem_pontuacao(self) -> None:
        assert TypeAdapter(v.Cnpj).validate_python("12.abc.345/01de-35") == "12ABC34501DE35"


class TestOutros:
    @pytest.mark.parametrize(
        ("entrada", "saida"),
        [
            ("(11) 98765-4321", "+5511987654321"),
            ("1133334444", "+551133334444"),
            ("+55 11 98765-4321", "+5511987654321"),
        ],
    )
    def test_telefone_normalizado(self, entrada: str, saida: str) -> None:
        assert TypeAdapter(v.Telefone).validate_python(entrada) == saida

    @pytest.mark.parametrize("telefone", ["123", "(00) 98765-4321", "11 88765-4321"])
    def test_telefone_invalido(self, telefone: str) -> None:
        with pytest.raises(ValidationError):
            TypeAdapter(v.Telefone).validate_python(telefone)

    def test_cep(self) -> None:
        assert TypeAdapter(v.Cep).validate_python("01310-100") == "01310100"
        with pytest.raises(ValidationError, match="8 dígitos"):
            TypeAdapter(v.Cep).validate_python("0131")

    def test_uf(self) -> None:
        assert TypeAdapter(v.Uf).validate_python(" sp ") == "SP"
        with pytest.raises(ValidationError):
            TypeAdapter(v.Uf).validate_python("XX")

    @pytest.mark.parametrize(
        ("entrada", "saida"), [("isento", "ISENTO"), ("110.042.490.114", "110042490114")]
    )
    def test_inscricao_estadual(self, entrada: str, saida: str) -> None:
        assert TypeAdapter(v.InscricaoEstadual).validate_python(entrada) == saida

    def test_inscricao_estadual_invalida(self) -> None:
        with pytest.raises(ValidationError):
            TypeAdapter(v.InscricaoEstadual).validate_python("1")

    def test_data_nascimento(self) -> None:
        adaptador = TypeAdapter(v.DataNascimento)
        assert adaptador.validate_python("1990-01-01") == date(1990, 1, 1)
        with pytest.raises(ValidationError, match="passado"):
            adaptador.validate_python((date.today() + timedelta(days=1)).isoformat())
        with pytest.raises(ValidationError):
            adaptador.validate_python("1800-01-01")


class TestMascaramento:
    def test_email(self) -> None:
        assert mascarar_email("giovanna@empresa.com") == "gi***@empresa.com"
        assert mascarar_email("invalido") == "***"

    def test_documentos_e_telefone(self) -> None:
        assert mascarar_cpf("52998224725") == "***.982.247-**"
        assert mascarar_cnpj("11222333000181") == "**.222.333/****-**"
        assert mascarar_telefone("+5511987654321") == "***4321"
        assert mascarar_cpf("1") == "***"

    def test_dados_aninhados_e_segredos(self) -> None:
        resultado = mascarar_dados(
            {
                "email": "maria@x.com",
                "senha": "segredo",
                "codigos_recuperacao": ["a"],
                "outro": {"cpf": "52998224725"},
                "valor": 10,
            }
        )
        assert resultado == {
            "email": "ma***@x.com",
            "senha": "***",
            "outro": {"cpf": "***.982.247-**"},
            "valor": 10,
        }
