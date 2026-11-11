"""Chave de acesso da NF-e (44 posições — Manual de Orientação do Contribuinte, leiaute 4.00).

cUF(2) AAMM(4) CNPJ(14) mod(2) série(3) número(9) tpEmis(1) código(8) DV(1)

O CNPJ pode ser alfanumérico (IN RFB 2.229/2024): o cálculo do DV usa (código ASCII − 48),
que mantém o resultado idêntico para chaves só com números.
"""

import re

# Código IBGE da UF (posição cUF da chave)
CODIGOS_UF = {
    "RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17",
    "MA": "21", "PI": "22", "CE": "23", "RN": "24", "PB": "25", "PE": "26", "AL": "27",
    "SE": "28", "BA": "29", "MG": "31", "ES": "32", "RJ": "33", "SP": "35", "PR": "41",
    "SC": "42", "RS": "43", "MS": "50", "MT": "51", "GO": "52", "DF": "53",
}  # fmt: skip
_FORMATO = re.compile(r"^\d{6}[A-Z0-9]{12}\d{2}55\d{13}\d{8}\d$")


def digito_verificador(chave_sem_dv: str) -> int:
    """Módulo 11 com pesos 2..9 aplicados da direita para a esquerda."""
    soma = 0
    peso = 2
    for caractere in reversed(chave_sem_dv):
        soma += (ord(caractere) - 48) * peso
        peso = 2 if peso == 9 else peso + 1  # noqa: PLR2004 — pesos do leiaute
    resto = soma % 11
    return 0 if resto < 2 else 11 - resto  # noqa: PLR2004


def montar_chave(
    *, uf: str, ano_mes: str, cnpj: str, serie: int, numero: int, codigo: int, tipo_emissao: int = 1
) -> str:
    base = (
        f"{CODIGOS_UF[uf]}{ano_mes}{cnpj:0>14}55{serie:03d}{numero:09d}{tipo_emissao}{codigo:08d}"
    )
    return base + str(digito_verificador(base))


def chave_valida(chave: str) -> bool:
    if not _FORMATO.match(chave):
        return False
    return digito_verificador(chave[:43]) == int(chave[43])
