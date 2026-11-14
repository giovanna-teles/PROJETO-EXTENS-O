"""Exporta as fotos dos produtos do banco LOCAL para backend/demo_imagens (uso unico, no PC).

Uso (dentro da pasta backend):
    python -m uv run python -m scripts.exportar_fotos_demo

Gera backend/demo_imagens/ com as fotos e o fotos_demo.json (SKU do produto -> foto).
O banco em si NAO e copiado.
"""

import json
import shutil
import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
BANCO = RAIZ / "dados" / "elicibelts.db"
PASTA_FOTOS = RAIZ / "dados" / "imagens" / "produtos"
DESTINO = RAIZ / "backend" / "demo_imagens"


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(BANCO)
    try:
        linhas = conexao.execute(
            "SELECT p.sku, i.arquivo, i.texto_alternativo, i.ordem, i.eh_principal "
            "FROM imagens_produto i JOIN produtos p ON p.id = i.produto_id "
            "ORDER BY p.sku, i.ordem, i.id"
        ).fetchall()
    finally:
        conexao.close()

    fotos: list[dict[str, object]] = []
    for sku, arquivo, texto, ordem, principal in linhas:
        origem = PASTA_FOTOS / str(arquivo)
        if not origem.is_file():
            print(f"AVISO: arquivo ausente, ignorado: {arquivo}")
            continue
        shutil.copy2(origem, DESTINO / str(arquivo))
        fotos.append(
            {
                "sku": sku,
                "arquivo": arquivo,
                "texto_alternativo": texto,
                "ordem": ordem,
                "eh_principal": bool(principal),
            }
        )

    (DESTINO / "fotos_demo.json").write_text(
        json.dumps(fotos, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"{len(fotos)} fotos exportadas para {DESTINO}")


if __name__ == "__main__":
    main()
