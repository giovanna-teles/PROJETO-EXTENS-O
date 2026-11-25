"""Gerador mínimo de PDF de texto (A4, Helvetica) — sem dependências externas.

Usado nos documentos SIMULADOS (DANFE e etiqueta de desenvolvimento). Os relatórios da
Etapa 9 poderão usar uma biblioteca completa; aqui basta texto simples e legível.
"""

LINHAS_POR_PAGINA = 60
_ALTURA_PAGINA = 842
_MARGEM = 50
_ENTRELINHA = 12


def _texto_pdf(texto: str) -> str:
    # Fonte padrão do PDF usa WinAnsi (cp1252): acentos do português funcionam.
    seguro = texto.encode("cp1252", errors="replace").decode("latin-1")
    return seguro.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _conteudo_pagina(titulo: str, linhas: list[str]) -> bytes:
    y = _ALTURA_PAGINA - _MARGEM
    partes = ["BT", "/F2 14 Tf", f"{_MARGEM} {y} Td", f"({_texto_pdf(titulo)}) Tj", "ET"]
    y -= 2 * _ENTRELINHA
    for linha in linhas:
        partes += ["BT", "/F1 9 Tf", f"{_MARGEM} {y} Td", f"({_texto_pdf(linha)}) Tj", "ET"]
        y -= _ENTRELINHA
    return "\n".join(partes).encode("latin-1")


def gerar_pdf_texto(titulo: str, linhas: list[str]) -> bytes:
    paginas = [
        linhas[i : i + LINHAS_POR_PAGINA] for i in range(0, max(len(linhas), 1), LINHAS_POR_PAGINA)
    ] or [[]]
    objetos: list[bytes] = []

    def novo(conteudo: bytes) -> int:
        objetos.append(conteudo)
        return len(objetos)

    catalogo = novo(b"")  # preenchido depois
    raiz_paginas = novo(b"")
    fonte = novo(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )
    negrito = novo(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
    )
    ids_paginas = []
    for numero, trecho in enumerate(paginas, start=1):
        sufixo = f" ({numero}/{len(paginas)})" if len(paginas) > 1 else ""
        fluxo = _conteudo_pagina(titulo + sufixo, trecho)
        id_fluxo = novo(b"<< /Length %d >>\nstream\n" % len(fluxo) + fluxo + b"\nendstream")
        ids_paginas.append(
            novo(
                (
                    f"<< /Type /Page /Parent {raiz_paginas} 0 R"
                    f" /MediaBox [0 0 595 {_ALTURA_PAGINA}]"
                    f" /Resources << /Font << /F1 {fonte} 0 R /F2 {negrito} 0 R >> >>"
                    f" /Contents {id_fluxo} 0 R >>"
                ).encode()
            )
        )
    kids = " ".join(f"{i} 0 R" for i in ids_paginas)
    objetos[raiz_paginas - 1] = (
        f"<< /Type /Pages /Kids [{kids}] /Count {len(ids_paginas)} >>".encode()
    )
    objetos[catalogo - 1] = f"<< /Type /Catalog /Pages {raiz_paginas} 0 R >>".encode()

    saida = bytearray(b"%PDF-1.4\n")
    posicoes = []
    for indice, conteudo in enumerate(objetos, start=1):
        posicoes.append(len(saida))
        saida += f"{indice} 0 obj\n".encode() + conteudo + b"\nendobj\n"
    inicio_xref = len(saida)
    saida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    for posicao in posicoes:
        saida += f"{posicao:010d} 00000 n \n".encode()
    saida += (
        f"trailer\n<< /Size {len(objetos) + 1} /Root {catalogo} 0 R >>\n"
        f"startxref\n{inicio_xref}\n%%EOF\n"
    ).encode()
    return bytes(saida)
