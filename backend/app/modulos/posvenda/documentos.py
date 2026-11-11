"""Arquivos privados do pós-venda (XML/DANFE, etiquetas, comprovantes de estorno).

Ficam em `pasta_documentos` (fora da pasta pública) com nome aleatório; só saem por rotas
autenticadas, que conferem o dono do pedido.
"""

import uuid
from pathlib import Path

import anyio

from app.nucleo.config import obter_configuracoes


async def guardar(conteudo: bytes, extensao: str) -> str:
    nome = f"{uuid.uuid4().hex}{extensao}"
    pasta = anyio.Path(obter_configuracoes().pasta_documentos)
    await pasta.mkdir(parents=True, exist_ok=True)
    await (pasta / nome).write_bytes(conteudo)
    return nome


def caminho(nome: str | None) -> Path | None:
    if not nome:
        return None
    arquivo = obter_configuracoes().pasta_documentos / Path(nome).name  # sem "../"
    return arquivo if arquivo.is_file() else None
