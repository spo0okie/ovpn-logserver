"""Загрузка ежемесячной DB-IP City Lite отдельно от хуков и синхронизации."""

import gzip
import shutil
import sys
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

import maxminddb


def release(path: Path) -> str:
    """Проверяет тип базы и чтение записи, возвращает месяц выпуска в UTC."""
    with maxminddb.open_database(path) as reader:
        info = reader.metadata()
        if info.database_type != "DBIP-City-Lite":
            raise ValueError(f"Неожиданный тип MMDB: {info.database_type}")
        # Контрольный поиск локальный, конкретный город может меняться.
        if not (reader.get("8.8.8.8") or {}).get("country", {}).get("iso_code"):
            raise ValueError("Не удалось прочитать контрольную запись DB-IP")
        return time.strftime("%Y-%m", time.gmtime(info.build_epoch))


def update(path: Path) -> None:
    """Публикует проверенный файл через атомарную замену в том же каталоге."""
    month = time.strftime("%Y-%m", time.gmtime())
    if path.exists():
        try:
            if release(path) >= month:
                print("Установлен актуальный выпуск DB-IP")
                return
        except Exception as exc:
            print(f"Не удалось прочитать старую базу: {exc}", file=sys.stderr)

    url = f"https://download.db-ip.com/free/dbip-city-lite-{month}.mmdb.gz"
    # Cloudflare на download.db-ip.com отклоняет стандартный Python-urllib (403, код 1010).
    request = Request(url, headers={
        "User-Agent": "OpenVPN-LogServer/1.0 (+https://github.com/spo0okie/ovpn-logserver)",
    })
    with NamedTemporaryFile(dir=path.parent, delete=False) as output:
        tmp = Path(output.name)
    try:
        # Читаем gzip до конца для проверки CRC. Хуки пока видят старый файл.
        with urlopen(request, timeout=60) as response, gzip.GzipFile(fileobj=response) as data:
            with tmp.open("wb") as target:
                shutil.copyfileobj(data, target)
        if release(tmp) != month:
            raise ValueError(f"Ожидался выпуск DB-IP за {month}")
        tmp.chmod(0o644)
        tmp.replace(path)
        print(f"Установлена база DB-IP за {month}")
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    update(Path(sys.argv[1]))
