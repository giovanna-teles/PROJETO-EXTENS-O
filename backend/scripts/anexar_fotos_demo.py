"""Anexa as fotos de demonstracao (backend/demo_imagens) aos produtos pelo SKU.

Roda no start do servidor (ver Dockerfile), depois do popular_dados_demo. E idempotente:
fotos ja anexadas e produtos inexistentes sao ignorados.

Uso (dentro da pasta backend):
    python -m uv run python -m scripts.anexar_fotos_demo
"""

import asyncio
import json
import shutil
from pathlib import Path

from sqlalchemy import select

from app.modelos import Base  # noqa: F401 â€” registra todas as tabelas
from app.modulos.catalogo.modelos import ImagemProduto, Produto
from app.nucleo.banco import obter_fabrica_sessoes, obter_motor
from app.nucleo.config import obter_configuracoes

ORIGEM = Path(__file__).resolve().parents[1] / "demo_imagens"


async def anexar() -> int:
    arquivo_json = ORIGEM / "fotos_demo.json"
    if not arquivo_json.is_file():
        print("Sem fotos de demonstracao para anexar.")
        return 0

    fotos = json.loads(arquivo_json.read_text(encoding="utf-8"))
    destino = obter_configuracoes().pasta_imagens / "produtos"
    destino.mkdir(parents=True, exist_ok=True)

    anexadas = 0
    try:
        async with obter_fabrica_sessoes()() as db:
            linhas = (await db.execute(select(Produto.sku, Produto.id))).all()
            produtos = dict(linhas)
            existentes = set((await db.scalars(select(ImagemProduto.arquivo))).all())

            for foto in fotos:
                produto_id = produtos.get(foto["sku"])
                arquivo = foto["arquivo"]
                origem = ORIGEM / arquivo
                if produto_id is None or arquivo in existentes or not origem.is_file():
                    continue
                shutil.copy2(origem, destino / arquivo)
                db.add(
                    ImagemProduto(
                        produto_id=produto_id,
                        arquivo=arquivo,
                        texto_alternativo=foto["texto_alternativo"],
                        ordem=foto["ordem"],
                        eh_principal=foto["eh_principal"],
                    )
                )
                anexadas += 1
            await db.commit()
    finally:
        await obter_motor().dispose()
    return anexadas


def main() -> None:
    total = asyncio.run(anexar())
    print(f"{total} fotos anexadas aos produtos.")


if __name__ == "__main__":
    main()
