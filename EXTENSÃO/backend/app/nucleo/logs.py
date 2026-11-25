"""Logs estruturados (JSON) com ID de correlação (RNF-07).

Regra (doc 05 §4): nunca registrar senha, token ou dados pessoais sem máscara.
"""

import logging
import sys

import structlog


def configurar_logs(nivel: str = "INFO", formato_json: bool = True) -> None:
    """Configura o structlog. Em desenvolvimento usa saída colorida legível."""
    processadores: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,  # inclui id_correlacao da requisição
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    renderizador: structlog.types.Processor = (
        structlog.processors.JSONRenderer()
        if formato_json
        else structlog.dev.ConsoleRenderer(colors=True)
    )
    structlog.configure(
        processors=[*processadores, renderizador],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelNamesMapping().get(nivel.upper(), logging.INFO)
        ),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )


def obter_logger(nome: str) -> structlog.stdlib.BoundLogger:
    """Retorna um logger nomeado."""
    logger: structlog.stdlib.BoundLogger = structlog.get_logger(nome)
    return logger
