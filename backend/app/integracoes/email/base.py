from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class MensagemEmail:
    destinatario: str
    assunto: str
    texto: str
    html: str


class EnviadorEmail(Protocol):
    async def enviar(self, mensagem: MensagemEmail) -> None: ...
