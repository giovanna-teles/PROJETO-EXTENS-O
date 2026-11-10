"""Registro central de modelos (tabelas).

O Alembic importa este arquivo para enxergar todas as tabelas. Cada novo módulo de negócio
deve importar aqui o seu `modelos.py`.
"""

from app.modulos.auditoria.modelos import LogAuditoria
from app.modulos.autenticacao.modelos import Sessao, TokenUsoUnico
from app.modulos.sistema.modelos import Sequencia
from app.modulos.usuarios.modelos import Consentimento, Endereco, Usuario
from app.nucleo.banco import Base

__all__ = [
    "Base",
    "Consentimento",
    "Endereco",
    "LogAuditoria",
    "Sequencia",
    "Sessao",
    "TokenUsoUnico",
    "Usuario",
]
