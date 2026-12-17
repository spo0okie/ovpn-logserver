"""Локальная геолокация DB-IP City Lite для client-connect (I3)."""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)
DATABASE = Path("/var/lib/openvpn-geoip/dbip-city-lite.mmdb")


def resolve_geoip(ip: str) -> dict:
    """Возвращает страну и город для журнала, при сбое оставляет их пустыми."""
    try:
        # Даже отсутствие пакета при обновлении не должно сорвать запись сессии.
        import maxminddb

        with maxminddb.open_database(DATABASE) as reader:
            record = reader.get(ip) or {}
        # Сохраняем язык исторических записей для группировки в статистике.
        result = {}
        for key in ("country", "city"):
            name = record.get(key, {}).get("names", {}).get("en")
            # Повреждённое поле не должно сорвать INSERT в VARCHAR(100).
            result[key] = name if isinstance(name, str) and 0 < len(name) <= 100 else None
        return result
    except Exception as exc:
        # Никаких сетевых запросов, повторных попыток или операций с MySQL.
        logger.warning("Не удалось прочитать GeoIP из %s: %s", DATABASE, exc)
        return {"country": None, "city": None}
