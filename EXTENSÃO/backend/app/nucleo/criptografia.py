"""Criptografia simétrica (Fernet: AES-128-CBC + HMAC-SHA256) para dados sensíveis em repouso.

Uso: segredo do 2FA do administrador e, no futuro, credenciais de integrações (doc 05 §3).
"""

from functools import lru_cache

from cryptography.fernet import Fernet

from app.nucleo.config import obter_configuracoes
from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)


@lru_cache
def _obter_fernet() -> Fernet:
    config = obter_configuracoes()
    chave = config.chave_criptografia
    if not chave:
        caminho = config.caminho_chave_local
        if caminho.is_file():
            chave = caminho.read_text(encoding="utf-8").strip()
        else:
            chave = Fernet.generate_key().decode()
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text(chave, encoding="utf-8")
            logger.warning("chave_criptografia_gerada", caminho=str(caminho))
        if config.eh_producao:
            logger.warning("chave_criptografia_em_arquivo_local_em_producao")
    return Fernet(chave.encode())


def cifrar(texto: str) -> str:
    return _obter_fernet().encrypt(texto.encode()).decode()


def decifrar(texto_cifrado: str) -> str:
    return _obter_fernet().decrypt(texto_cifrado.encode()).decode()


def limpar_cache() -> None:
    _obter_fernet.cache_clear()
