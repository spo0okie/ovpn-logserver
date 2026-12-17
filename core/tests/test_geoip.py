"""Проверки локальной геолокации без внешних сервисов."""

import sys

import pytest

from core import geoip


@pytest.mark.parametrize("ip", ["1.2.3.4", "2001:db8::1"])
def test_lookup(mocker, ip):
    """I3.1–I3.3: для журнала достаточно английских названий из MMDB."""
    opened = mocker.patch("maxminddb.open_database")
    reader = opened.return_value.__enter__.return_value
    reader.get.return_value = {
        "country": {"names": {"en": "Russia", "ru": "Россия"}},
        "city": {"names": {"en": "Chelyabinsk"}},
    }
    assert geoip.resolve_geoip(ip) == {"country": "Russia", "city": "Chelyabinsk"}
    opened.assert_called_once_with(geoip.DATABASE)
    reader.get.assert_called_once_with(ip)
    # Отсутствие города не должно стирать известную страну.
    reader.get.return_value.pop("city")
    assert geoip.resolve_geoip(ip) == {"country": "Russia", "city": None}
    reader.get.return_value["city"] = {"names": {"en": "x" * 101}}
    assert geoip.resolve_geoip(ip)["city"] is None
    reader.get.return_value = None
    assert geoip.resolve_geoip(ip) == {"country": None, "city": None}


def test_missing_library(monkeypatch):
    """I3.4: хук продолжает работать при неполном обновлении зависимостей."""
    monkeypatch.setitem(sys.modules, "maxminddb", None)
    assert geoip.resolve_geoip("8.8.8.8") == {"country": None, "city": None}
