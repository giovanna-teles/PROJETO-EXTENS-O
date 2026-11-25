"""Mascaramento de dados pessoais para logs e auditoria (LGPD — doc 05 §4).

Nunca registrar e-mail, CPF/CNPJ ou telefone completos, nem senhas e tokens.
"""

from typing import Any

from app.compartilhado.validadores import normalizar_cnpj, somente_digitos

CAMPOS_PROIBIDOS = frozenset(
    {"senha", "senha_hash", "nova_senha", "token", "token_hash", "totp_segredo_cifrado"}
)
CAMPOS_REMOVIDOS = frozenset({"codigos_recuperacao"})
_MASCARA = "***"
_DIGITOS_CPF = 11
_TAMANHO_CNPJ = 14
_DIGITOS_VISIVEIS_TELEFONE = 4


def mascarar_email(email: str) -> str:
    local, arroba, dominio = email.partition("@")
    if not arroba:
        return _MASCARA
    return f"{local[:2]}{_MASCARA}@{dominio}"


def mascarar_cpf(cpf: str) -> str:
    d = somente_digitos(cpf)
    return f"***.{d[3:6]}.{d[6:9]}-**" if len(d) == _DIGITOS_CPF else _MASCARA


def mascarar_cnpj(cnpj: str) -> str:
    c = normalizar_cnpj(cnpj)
    return f"**.{c[2:5]}.{c[5:8]}/****-**" if len(c) == _TAMANHO_CNPJ else _MASCARA


def mascarar_telefone(telefone: str) -> str:
    d = somente_digitos(telefone)
    if len(d) <= _DIGITOS_VISIVEIS_TELEFONE:
        return _MASCARA
    return f"{_MASCARA}{d[-_DIGITOS_VISIVEIS_TELEFONE:]}"


_MASCARADORES = {
    "email": mascarar_email,
    "cpf": mascarar_cpf,
    "cnpj": mascarar_cnpj,
    "telefone": mascarar_telefone,
}


def mascarar_dados(dados: dict[str, Any]) -> dict[str, Any]:
    """Retorna uma cópia do dicionário com dados pessoais mascarados e segredos ocultados."""
    resultado: dict[str, Any] = {}
    for chave, valor in dados.items():
        if chave in CAMPOS_REMOVIDOS:
            continue
        if chave in CAMPOS_PROIBIDOS:
            resultado[chave] = _MASCARA
        elif isinstance(valor, dict):
            resultado[chave] = mascarar_dados(valor)
        elif isinstance(valor, str) and chave in _MASCARADORES:
            resultado[chave] = _MASCARADORES[chave](valor)
        else:
            resultado[chave] = valor
    return resultado
