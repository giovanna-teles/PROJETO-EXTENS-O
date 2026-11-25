"""Backup e restauração pelo terminal (RF-ADM-23).

python -m scripts.backup                      # gera um backup agora
python -m scripts.backup --listar             # lista os backups
python -m scripts.backup --restaurar ARQUIVO  # restaura (a loja precisa estar FECHADA)
"""

import argparse
import socket
import sys
from pathlib import Path

from app.modulos.backup import servico
from app.nucleo.config import obter_configuracoes

PORTAS_DA_LOJA = (8000, 5173)


def _loja_aberta() -> bool:
    for porta in PORTAS_DA_LOJA:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            if s.connect_ex(("127.0.0.1", porta)) == 0:
                return True
    return False


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Backup da loja Elicibelts")
    parser.add_argument("--listar", action="store_true", help="lista os backups")
    parser.add_argument("--restaurar", type=Path, help="arquivo .zip a restaurar")
    parser.add_argument("--sim", action="store_true", help="confirma a restauração sem perguntar")
    args = parser.parse_args(argumentos)
    config = obter_configuracoes()

    if args.listar:
        backups = servico.listar_backups(config)
        if not backups:
            print("Nenhum backup ainda.")
        for b in backups:
            print(
                f"{b.criado_em:%d/%m/%Y %H:%M}  {b.tamanho_bytes / 1024 / 1024:6.1f} MB  {b.nome}"
            )
        return 0

    if args.restaurar:
        arquivo = args.restaurar
        if not arquivo.is_file():
            arquivo = config.pasta_backups / arquivo.name
        if not arquivo.is_file():
            print(f"Arquivo não encontrado: {args.restaurar}")
            return 1
        if _loja_aberta():
            print(
                "A loja está aberta (portas 8000/5173). Feche as janelas da loja e tente de novo."
            )
            return 1
        if not args.sim:
            resposta = input(
                f"Restaurar {arquivo.name}? Os dados atuais serão substituídos "
                "(antes, um backup de segurança é gerado). Digite SIM para confirmar: "
            )
            if resposta.strip().upper() != "SIM":
                print("Restauração cancelada.")
                return 1
        seguranca = servico.restaurar(arquivo, config)
        print(f"Restaurado. Backup de segurança do estado anterior: {seguranca.name}")
        print("Rode as migrações antes de abrir a loja: python -m uv run alembic upgrade head")
        return 0

    info = servico.fazer_backup(config)
    removidos = servico.remover_antigos(config)
    print(f"Backup gerado: {config.pasta_backups / info.nome}")
    if removidos:
        print(f"{removidos} backup(s) com mais de {config.retencao_backups_dias} dias removido(s).")
    print("Recomendado: copie a pasta de backups para outro disco ou para a nuvem.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
