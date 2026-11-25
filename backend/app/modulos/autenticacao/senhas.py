"""Hash e política de senhas (RN-CLI-05, doc 05 §2).

- Argon2id (vencedor da Password Hashing Competition, recomendado pela OWASP).
- O cálculo é pesado de propósito: roda numa thread para não travar o servidor.
"""

from functools import lru_cache

import anyio
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.nucleo.config import obter_configuracoes

TAMANHO_MINIMO = 10
TAMANHO_MAXIMO = 128
TAMANHO_MINIMO_PARTE_EMAIL = 4  # só compara com o e-mail se a parte antes do @ for significativa

# Senhas comuns que atendem ao formato mínimo, mas são fáceis de adivinhar.
SENHAS_COMUNS = frozenset(
    {
        "1234567890a",
        "a1234567890",
        "abc1234567",
        "abcd123456",
        "abcdef1234",
        "admin12345",
        "admin123456",
        "brasil1234",
        "brasil2025",
        "brasil2026",
        "elicibelts1",
        "elicibelts123",
        "mudar12345",
        "password123",
        "password1234",
        "qwerty12345",
        "qwerty123456",
        "senha12345",
        "senha123456",
        "senhaforte1",
        "teste12345",
        "q1w2e3r4t5",
        "1q2w3e4r5t",
        "1qaz2wsx3edc",
    }
)


@lru_cache
def _hasher() -> PasswordHasher:
    config = obter_configuracoes()
    return PasswordHasher(
        time_cost=config.argon2_tempo,
        memory_cost=config.argon2_memoria_kib,
        parallelism=config.argon2_paralelismo,
    )


@lru_cache
def _hash_ficticio() -> str:
    return _hasher().hash("senha-ficticia-para-tempo-constante-1")


def limpar_cache() -> None:
    _hasher.cache_clear()
    _hash_ficticio.cache_clear()


def validar_politica(senha: str, *, email: str | None = None) -> list[str]:
    """Retorna a lista de problemas da senha (vazia = senha aceita)."""
    problemas: list[str] = []
    if len(senha) < TAMANHO_MINIMO:
        problemas.append(f"A senha deve ter pelo menos {TAMANHO_MINIMO} caracteres.")
    if len(senha) > TAMANHO_MAXIMO:
        problemas.append(f"A senha deve ter no máximo {TAMANHO_MAXIMO} caracteres.")
    if not any(c.isalpha() for c in senha) or not any(c.isdigit() for c in senha):
        problemas.append("A senha deve conter letras e números.")
    if senha.lower() in SENHAS_COMUNS:
        problemas.append("Esta senha é muito comum. Escolha outra.")
    usuario_email = email.split("@", maxsplit=1)[0].lower() if email else ""
    if len(usuario_email) >= TAMANHO_MINIMO_PARTE_EMAIL and usuario_email in senha.lower():
        problemas.append("A senha não pode conter seu e-mail.")
    return problemas


async def gerar_hash(senha: str) -> str:
    return await anyio.to_thread.run_sync(_hasher().hash, senha)


async def verificar_senha(senha_hash: str, senha: str) -> bool:
    def _verificar() -> bool:
        try:
            return _hasher().verify(senha_hash, senha)
        except (VerificationError, InvalidHashError):
            return False

    return await anyio.to_thread.run_sync(_verificar)


async def verificar_senha_ficticia(senha: str) -> None:
    """Gasta o mesmo tempo de uma verificação real quando o e-mail não existe.

    Evita que um atacante descubra quais e-mails estão cadastrados medindo o tempo de resposta.
    """
    await verificar_senha(_hash_ficticio(), senha)


def precisa_rehash(senha_hash: str) -> bool:
    """True quando os parâmetros do Argon2 mudaram — a senha é re-hasheada no próximo login."""
    try:
        return _hasher().check_needs_rehash(senha_hash)
    except InvalidHashError:
        return True
