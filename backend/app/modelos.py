"""Registro central de modelos (tabelas).

O Alembic importa este arquivo para enxergar todas as tabelas. Cada novo módulo de negócio
deve importar aqui o seu `modelos.py`.
"""

from app.modulos.sistema.modelos import Sequencia
from app.nucleo.banco import Base

__all__ = ["Base", "Sequencia"]
