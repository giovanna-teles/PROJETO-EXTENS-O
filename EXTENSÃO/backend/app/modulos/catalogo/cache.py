"""Cache em memória das leituras públicas mais acessadas (vitrine, filtros, listagens, produto).

Reduz consultas ao banco com muitos visitantes simultâneos (RNF-01). É limpo a cada alteração
no catálogo ou no estoque; com vários processos, o tempo de vida (TTL) limita a defasagem.
A disponibilidade exibida pode ficar defasada por alguns segundos — sem risco de venda sem
estoque, pois ela é revalidada no checkout e, de forma atômica, no pedido (RN-EST-06).
"""

import threading
import time
from typing import Any

TTL_PADRAO_SEGUNDOS = 30.0
MAXIMO_ENTRADAS = 5_000


class CacheTTL:
    def __init__(
        self, ttl_segundos: float = TTL_PADRAO_SEGUNDOS, maximo_entradas: int = MAXIMO_ENTRADAS
    ) -> None:
        self.ttl = ttl_segundos
        self.maximo_entradas = maximo_entradas
        self._dados: dict[str, tuple[float, Any]] = {}
        self._trava = threading.Lock()

    def obter(self, chave: str) -> Any | None:
        with self._trava:
            item = self._dados.get(chave)
            if item is None or time.monotonic() - item[0] > self.ttl:
                self._dados.pop(chave, None)
                return None
            return item[1]

    def guardar(self, chave: str, valor: Any) -> None:
        with self._trava:
            if len(self._dados) >= self.maximo_entradas:
                self._dados.clear()  # proteção de memória: combinações demais de filtros
            self._dados[chave] = (time.monotonic(), valor)

    def limpar(self) -> None:
        with self._trava:
            self._dados.clear()


cache_catalogo = CacheTTL()
