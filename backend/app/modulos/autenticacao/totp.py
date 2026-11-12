"""Autenticação em dois fatores (TOTP — RFC 6238) do administrador (RF-ADM-01).

Compatível com Google Authenticator, Microsoft Authenticator, Authy etc.
Proteção contra reutilização: um código aceito não vale de novo (guardamos o último contador).
"""

import hashlib
import hmac
import secrets
import time

import pyotp

EMISSOR = "Elicibelts"
JANELA_TOLERANCIA = 1  # aceita o código anterior/seguinte (relógio do celular adiantado/atrasado)
QUANTIDADE_CODIGOS_RECUPERACAO = 8
DIGITOS_CODIGO = 6


def gerar_segredo() -> str:
    return pyotp.random_base32()


def uri_provisionamento(segredo: str, email: str) -> str:
    """URI para cadastrar no aplicativo autenticador (pode virar QR Code)."""
    return pyotp.TOTP(segredo).provisioning_uri(name=email, issuer_name=EMISSOR)


def verificar_codigo(
    segredo: str, codigo: str, ultimo_contador: int | None, agora: float | None = None
) -> int | None:
    """Valida o código de 6 dígitos. Retorna o contador usado (para impedir reuso) ou None."""
    codigo = codigo.replace(" ", "").strip()
    if len(codigo) != DIGITOS_CODIGO or not codigo.isdigit():
        return None
    totp = pyotp.TOTP(segredo)
    instante = time.time() if agora is None else agora
    contador_atual = int(instante // totp.interval)
    for deslocamento in range(-JANELA_TOLERANCIA, JANELA_TOLERANCIA + 1):
        contador = contador_atual + deslocamento
        if hmac.compare_digest(totp.generate_otp(contador), codigo):
            if ultimo_contador is not None and contador <= ultimo_contador:
                return None  # código já utilizado
            return contador
    return None


def codigo_atual_para_teste(segredo: str, ultimo_contador: int | None) -> tuple[str, int]:
    """Código válido agora (gerador do ambiente de teste) e segundos até expirar.

    Se o código do período atual já foi usado, devolve o do próximo período (a janela de
    tolerância aceita) — assim o botão funciona mesmo em logins seguidos.
    """
    gerador = pyotp.TOTP(segredo)
    agora = time.time()
    contador = int(agora // gerador.interval)
    if ultimo_contador is not None and contador <= ultimo_contador:
        contador = ultimo_contador + 1
    restante = max(1, int((contador + 1) * gerador.interval - agora))
    return gerador.generate_otp(contador), restante


def gerar_codigos_recuperacao() -> list[str]:
    """Códigos de uso único para quando o celular não estiver disponível (ex.: A1B2-C3D4)."""
    codigos = []
    for _ in range(QUANTIDADE_CODIGOS_RECUPERACAO):
        bruto = secrets.token_hex(4).upper()
        codigos.append(f"{bruto[:4]}-{bruto[4:]}")
    return codigos


def hash_codigo_recuperacao(codigo: str) -> str:
    normalizado = codigo.replace("-", "").replace(" ", "").upper()
    return hashlib.sha256(normalizado.encode()).hexdigest()
