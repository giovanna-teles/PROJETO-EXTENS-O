"""Datas no horário de Brasília (prazos do CDC contam em dias corridos no calendário local).

O Brasil não tem horário de verão desde 2019, então UTC−3 fixo é exato — e dispensa a base
de fusos (tzdata), que não vem instalada no Windows.
"""

from datetime import date, datetime, timedelta, timezone

from app.nucleo.banco import agora_utc

FUSO_BRASILIA = timezone(timedelta(hours=-3), "BRT")


def data_local(momento: datetime) -> date:
    return momento.astimezone(FUSO_BRASILIA).date()


def hoje_local() -> date:
    return data_local(agora_utc())
