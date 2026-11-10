"""Limitador de taxa em memória (janela deslizante) — proteção contra força bruta (doc 05 §2).

Observação: o contador é por processo. Com vários workers, o limite efetivo é multiplicado
pelo número de workers; por isso o bloqueio de conta por tentativas fica no banco
(`usuarios.tentativas_login_falhas`), que é compartilhado.
"""

import threading
import time
from collections import deque

from app.nucleo.erros import MuitasRequisicoesErro

_MAXIMO_CHAVES = 10_000


class LimitadorTaxa:
    def __init__(self) -> None:
        self._eventos: dict[str, deque[float]] = {}
        self._trava = threading.Lock()

    def registrar(self, chave: str, limite: int, janela_segundos: float = 60.0) -> None:
        """Registra uma tentativa; lança MuitasRequisicoesErro se o limite foi excedido."""
        agora = time.monotonic()
        with self._trava:
            fila = self._eventos.setdefault(chave, deque())
            while fila and agora - fila[0] > janela_segundos:
                fila.popleft()
            if len(fila) >= limite:
                espera = int(janela_segundos - (agora - fila[0])) + 1
                raise MuitasRequisicoesErro(
                    f"Muitas tentativas. Aguarde {espera} segundos e tente novamente.",
                    cabecalhos={"Retry-After": str(espera)},
                )
            fila.append(agora)
            if len(self._eventos) > _MAXIMO_CHAVES:
                self._remover_expirados(agora, janela_segundos)

    def _remover_expirados(self, agora: float, janela_segundos: float) -> None:
        expirados = [
            chave
            for chave, fila in self._eventos.items()
            if not fila or agora - fila[-1] > janela_segundos
        ]
        for chave in expirados:
            del self._eventos[chave]

    def limpar(self) -> None:
        with self._trava:
            self._eventos.clear()


limitador = LimitadorTaxa()
