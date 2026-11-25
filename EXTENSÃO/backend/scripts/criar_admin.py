"""Cria o ÚNICO administrador do sistema (RN-ADM-01).

Uso (dentro da pasta backend):
    python -m uv run python -m scripts.criar_admin --nome "Seu Nome" --email voce@empresa.com.br

A senha é pedida no terminal (não aparece na tela). Ao final são exibidos:
  - a CHAVE do 2FA: cadastre no Google Authenticator / Microsoft Authenticator
    ("inserir chave de configuração" → tipo "baseada em tempo");
  - 8 CÓDIGOS DE RECUPERAÇÃO: guarde em local seguro; cada um vale uma única vez.
Essas informações NÃO são exibidas novamente.

Automação (somente testes): a senha pode vir da variável ELICIBELTS_ADMIN_SENHA e o resultado
pode ser gravado em JSON com --arquivo-saida.
"""

import argparse
import asyncio
import getpass
import json
import os
import sys
from pathlib import Path

from app.modelos import Base  # noqa: F401 — registra todas as tabelas
from app.modulos.autenticacao import servico
from app.modulos.autenticacao.totp import uri_provisionamento
from app.nucleo.banco import obter_fabrica_sessoes, obter_motor
from app.nucleo.erros import ErroAplicacao


def _ler_senha() -> str:
    if senha := os.environ.get("ELICIBELTS_ADMIN_SENHA"):
        return senha
    senha = getpass.getpass("Senha do administrador (mín. 10 caracteres, letras e números): ")
    if senha != getpass.getpass("Repita a senha: "):
        sys.exit("As senhas não conferem.")
    return senha


async def _criar(nome: str, email: str, senha: str) -> servico.AdministradorCriado | None:
    try:
        async with obter_fabrica_sessoes()() as db:
            return await servico.criar_administrador(db, nome=nome, email=email, senha=senha)
    except ErroAplicacao as erro:
        detalhes = "; ".join(d["mensagem"] for d in (erro.detalhes or []))
        print(f"ERRO: {erro.mensagem} {detalhes}".strip(), file=sys.stderr)
        return None
    finally:
        await obter_motor().dispose()


def _executar(nome: str, email: str, senha: str, arquivo_saida: Path | None) -> int:
    criado = asyncio.run(_criar(nome, email, senha))
    if criado is None:
        return 1

    if arquivo_saida:
        arquivo_saida.parent.mkdir(parents=True, exist_ok=True)
        arquivo_saida.write_text(
            json.dumps(
                {
                    "email": criado.usuario.email,
                    "segredo_totp": criado.segredo_totp,
                    "codigos_recuperacao": criado.codigos_recuperacao,
                }
            ),
            encoding="utf-8",
        )

    linhas = [
        "",
        "Administrador criado com sucesso!",
        "",
        "1) Abra o aplicativo autenticador no celular e adicione uma conta pela CHAVE:",
        f"   Conta: Elicibelts ({criado.usuario.email})",
        f"   Chave: {criado.segredo_totp}",
        f"   (ou use a URI: {uri_provisionamento(criado.segredo_totp, criado.usuario.email)})",
        "",
        "2) Guarde os CÓDIGOS DE RECUPERAÇÃO (cada um funciona uma vez, se perder o celular):",
        *[f"   {codigo}" for codigo in criado.codigos_recuperacao],
        "",
        "ATENÇÃO: estas informações não serão exibidas novamente.",
    ]
    print("\n".join(linhas))
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Cria o administrador do Elicibelts.")
    parser.add_argument("--nome", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--arquivo-saida", type=Path, help="(testes) grava segredo em JSON")
    argumentos = parser.parse_args()
    sys.exit(_executar(argumentos.nome, argumentos.email, _ler_senha(), argumentos.arquivo_saida))


if __name__ == "__main__":
    main()
