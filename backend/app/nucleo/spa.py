"""Serve o front-end React (build do Vite) pela própria API — mesma origem (ADR-05).

Rotas que não começam com /api devolvem o index.html, para que o React Router
resolva a navegação no navegador (ex.: /catalogo, /admin/pedidos).
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.nucleo.logs import obter_logger

logger = obter_logger(__name__)

PREFIXO_API = "api"


def montar_spa(app: FastAPI, pasta_dist: Path) -> None:
    """Registra os arquivos estáticos e o fallback para o index.html."""
    indice = pasta_dist / "index.html"
    if not indice.is_file():
        logger.warning("frontend_nao_compilado", pasta=str(pasta_dist))
        return

    pasta_resolvida = pasta_dist.resolve()
    pasta_assets = pasta_dist / "assets"
    if pasta_assets.is_dir():
        # Arquivos com hash no nome: podem ficar em cache "para sempre" no navegador.
        app.mount("/assets", StaticFiles(directory=pasta_assets), name="assets")

    @app.get("/{caminho:path}", include_in_schema=False)
    async def servir_spa(caminho: str) -> FileResponse:
        if caminho == PREFIXO_API or caminho.startswith(f"{PREFIXO_API}/"):
            raise HTTPException(status_code=404)

        # Arquivos da raiz do build (favicon, robots.txt...). Bloqueia "../" (path traversal).
        candidato = (pasta_dist / caminho).resolve()
        if caminho and candidato.is_file() and candidato.is_relative_to(pasta_resolvida):
            return FileResponse(candidato)

        return FileResponse(indice, headers={"Cache-Control": "no-cache"})
