"""Geração de tokens aleatórios e seu hash (sessões, CSRF, links de e-mail)."""

import hashlib
import secrets

BYTES_TOKEN = 32  # 256 bits


def gerar_token() -> str:
    return secrets.token_urlsafe(BYTES_TOKEN)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
