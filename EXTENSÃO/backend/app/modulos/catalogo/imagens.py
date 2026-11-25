"""Processamento seguro de imagens enviadas pelo administrador (doc 05 — upload malicioso).

- Confere o tipo REAL do arquivo (conteúdo), não a extensão nem o tipo declarado.
- Limita tamanho do arquivo e da imagem (evita "bomba de descompressão").
- Regrava a imagem em WebP: descarta qualquer conteúdo escondido e reduz o peso (RNF-01).
- Nome aleatório: o usuário não escolhe o nome nem o caminho do arquivo.
"""

import uuid
from io import BytesIO
from pathlib import Path

import anyio
from PIL import Image, ImageOps, UnidentifiedImageError

from app.nucleo.erros import DadosInvalidosErro

FORMATOS_ACEITOS = frozenset({"JPEG", "PNG", "WEBP"})
LADO_MAXIMO_PX = 1600
PIXELS_MAXIMOS = 40_000_000
QUALIDADE_WEBP = 85


def _erro(mensagem: str) -> DadosInvalidosErro:
    return DadosInvalidosErro(mensagem, detalhes=[{"campo": "arquivo", "mensagem": mensagem}])


def converter_para_webp(conteudo: bytes) -> bytes:
    Image.MAX_IMAGE_PIXELS = PIXELS_MAXIMOS
    try:
        with Image.open(BytesIO(conteudo)) as original:
            if original.format not in FORMATOS_ACEITOS:
                raise _erro("Formato não aceito. Envie JPG, PNG ou WebP.")
            original.load()
            imagem: Image.Image = ImageOps.exif_transpose(original)  # respeita a rotação da câmera
            if imagem.mode not in ("RGB", "RGBA"):
                imagem = imagem.convert("RGBA" if "A" in imagem.getbands() else "RGB")
            imagem.thumbnail((LADO_MAXIMO_PX, LADO_MAXIMO_PX))
            saida = BytesIO()
            imagem.save(saida, format="WEBP", quality=QUALIDADE_WEBP, method=4)
            return saida.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as erro:
        raise _erro("Arquivo de imagem inválido ou corrompido.") from erro


async def salvar_imagem(conteudo: bytes, pasta: Path) -> str:
    """Converte e grava a imagem; retorna o nome do arquivo gerado."""
    webp = await anyio.to_thread.run_sync(converter_para_webp, conteudo)
    nome = f"{uuid.uuid4().hex}.webp"
    destino = anyio.Path(pasta)
    await destino.mkdir(parents=True, exist_ok=True)
    await (destino / nome).write_bytes(webp)
    return nome


async def remover_arquivo(pasta: Path, nome: str) -> None:
    arquivo = anyio.Path(pasta) / Path(nome).name  # .name impede caminhos como "../"
    if await arquivo.exists():
        await arquivo.unlink()
