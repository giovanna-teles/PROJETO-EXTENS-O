"""Utilitários de texto."""

import re
import unicodedata


def gerar_slug(texto: str, tamanho_maximo: int = 180) -> str:
    """'Correia em V — Perfil A 32' -> 'correia-em-v-perfil-a-32' (URL amigável, sem acentos)."""
    sem_acentos = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", sem_acentos.lower()).strip("-")
    return slug[:tamanho_maximo].rstrip("-") or "item"
