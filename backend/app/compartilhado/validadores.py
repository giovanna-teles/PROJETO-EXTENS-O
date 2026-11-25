"""Validadores de documentos e dados brasileiros (RN-CLI-02, RN-CLI-03).

Cada validador também NORMALIZA o valor (ex.: remove pontuação), para que o banco
guarde sempre o mesmo formato.
"""

import re
from datetime import date
from typing import Annotated

from pydantic import AfterValidator, StringConstraints
from pydantic_core import PydanticCustomError

from app.nucleo.banco import agora_utc

# fmt: off
UFS = frozenset((
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
    "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
))
# fmt: on
_PESOS_CNPJ = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_FORMATO_CNPJ = re.compile(r"^[A-Z0-9]{12}\d{2}$")
IDADE_MAXIMA_ANOS = 120


def somente_digitos(valor: str) -> str:
    return re.sub(r"\D", "", valor)


def validar_cpf(cpf: str) -> bool:
    """Valida os dígitos verificadores do CPF (módulo 11)."""
    digitos = somente_digitos(cpf)
    if len(digitos) != 11 or digitos == digitos[0] * 11:
        return False
    for posicao in (9, 10):
        soma = sum(int(digitos[i]) * (posicao + 1 - i) for i in range(posicao))
        if (soma * 10 % 11) % 10 != int(digitos[posicao]):
            return False
    return True


def normalizar_cnpj(cnpj: str) -> str:
    return re.sub(r"[.\-/\s]", "", cnpj).upper()


def validar_cnpj(cnpj: str) -> bool:
    """Valida CNPJ numérico e o novo CNPJ ALFANUMÉRICO (IN RFB 2.229/2024, vigente desde 07/2026).

    No formato alfanumérico as 12 primeiras posições aceitam letras e números; cada caractere
    vale (código ASCII - 48), o que mantém o cálculo idêntico para CNPJs só com números.
    """
    valor = normalizar_cnpj(cnpj)
    if not _FORMATO_CNPJ.match(valor) or valor == valor[0] * 14:
        return False
    valores = [ord(caractere) - 48 for caractere in valor]
    for tamanho in (12, 13):
        pesos = _PESOS_CNPJ if tamanho == 12 else (6, *_PESOS_CNPJ)
        resto = sum(v * p for v, p in zip(valores[:tamanho], pesos, strict=True)) % 11
        digito = 0 if resto < 2 else 11 - resto
        if digito != valores[tamanho]:
            return False
    return True


def _erro(mensagem: str) -> PydanticCustomError:
    return PydanticCustomError("valor_invalido", mensagem)


def _cpf(valor: str) -> str:
    if not validar_cpf(valor):
        raise _erro("CPF inválido.")
    return somente_digitos(valor)


def _cnpj(valor: str) -> str:
    if not validar_cnpj(valor):
        raise _erro("CNPJ inválido.")
    return normalizar_cnpj(valor)


def _cep(valor: str) -> str:
    digitos = somente_digitos(valor)
    if len(digitos) != 8:
        raise _erro("CEP deve ter 8 dígitos.")
    return digitos


def _telefone(valor: str) -> str:
    """Aceita DDD + número (10 ou 11 dígitos) e grava no padrão E.164 (+55...)."""
    digitos = somente_digitos(valor)
    if digitos.startswith("55") and len(digitos) in (12, 13):
        digitos = digitos[2:]
    if len(digitos) not in (10, 11) or not 11 <= int(digitos[:2]) <= 99:
        raise _erro("Telefone inválido. Informe DDD + número.")
    if len(digitos) == 11 and digitos[2] != "9":
        raise _erro("Celular deve começar com 9 após o DDD.")
    return f"+55{digitos}"


def _uf(valor: str) -> str:
    uf = valor.strip().upper()
    if uf not in UFS:
        raise _erro("UF inválida.")
    return uf


def _inscricao_estadual(valor: str) -> str:
    texto = valor.strip().upper()
    if texto == "ISENTO":
        return texto
    digitos = somente_digitos(texto)
    if not 2 <= len(digitos) <= 14:
        raise _erro("Inscrição estadual inválida. Informe o número ou ISENTO.")
    return digitos


def _data_nascimento(valor: date) -> date:
    hoje = agora_utc().date()
    if valor >= hoje:
        raise _erro("Data de nascimento deve estar no passado.")
    if hoje.year - valor.year > IDADE_MAXIMA_ANOS:
        raise _erro("Data de nascimento inválida.")
    return valor


_EMAIL_PIX = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
_CHAVE_ALEATORIA = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
TAMANHO_MAXIMO_CHAVE_PIX = 77


def normalizar_chave_pix(valor: str) -> str | None:  # noqa: PLR0911 — um retorno por tipo
    """Os 5 tipos de chave Pix do Banco Central: CPF, CNPJ, e-mail, celular (+55) ou aleatória.

    Devolve a chave normalizada ou None se não for uma chave válida.
    """
    texto = valor.strip()
    if not texto or len(texto) > TAMANHO_MAXIMO_CHAVE_PIX:
        return None
    if "@" in texto:
        return texto.lower() if _EMAIL_PIX.match(texto) else None
    if _CHAVE_ALEATORIA.match(texto.lower()):
        return texto.lower()
    if texto.startswith("+"):
        digitos = somente_digitos(texto)
        celular = digitos.startswith("55") and len(digitos) == 13 and digitos[4] == "9"
        return f"+{digitos}" if celular else None
    if validar_cpf(texto):
        return somente_digitos(texto)
    if validar_cnpj(texto):
        return normalizar_cnpj(texto)
    return None


def _chave_pix(valor: str) -> str:
    chave = normalizar_chave_pix(valor)
    if chave is None:
        raise _erro(
            "Chave Pix inválida. Use CPF, CNPJ, e-mail, celular com +55 ou a chave aleatória."
        )
    return chave


Cpf = Annotated[str, AfterValidator(_cpf)]
ChavePix = Annotated[str, AfterValidator(_chave_pix)]
Cnpj = Annotated[str, AfterValidator(_cnpj)]
Cep = Annotated[str, AfterValidator(_cep)]
Telefone = Annotated[str, AfterValidator(_telefone)]
Uf = Annotated[str, AfterValidator(_uf)]
InscricaoEstadual = Annotated[str, AfterValidator(_inscricao_estadual)]
DataNascimento = Annotated[date, AfterValidator(_data_nascimento)]

# Textos com limites de tamanho (espaços nas pontas são removidos).
NomeCompleto = Annotated[str, StringConstraints(min_length=3, max_length=150)]
TextoCurto = Annotated[str, StringConstraints(min_length=1, max_length=100)]
TextoMedio = Annotated[str, StringConstraints(min_length=2, max_length=200)]
