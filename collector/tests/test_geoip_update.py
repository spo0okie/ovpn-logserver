"""Проверки обновления DB-IP без доступа к сети."""

import gzip
import io
import time

import pytest

from collector import geoip_update as updater


def test_install_and_skip(mocker, tmp_path):
    """Проверяем содержимое перед публикацией и пропускаем повторную загрузку."""
    path = tmp_path / "city.mmdb"
    path.write_bytes(b"old")
    download = mocker.patch.object(updater, "urlopen", return_value=io.BytesIO(gzip.compress(b"new")))

    def check(file):
        """До замены хук должен видеть прежний файл."""
        if file != path:
            assert path.read_bytes() == b"old"
        return "2000-01" if file.read_bytes() == b"old" else time.strftime("%Y-%m", time.gmtime())

    mocker.patch.object(updater, "release", side_effect=check)
    updater.update(path)
    updater.update(path)
    assert path.read_bytes() == b"new"
    download.assert_called_once()
    # Запрос должен идентифицировать приложение вместо стандартного Python-urllib.
    request = download.call_args.args[0]
    assert request.get_header("User-agent").startswith("OpenVPN-LogServer/")


@pytest.mark.parametrize("data", [b"invalid", gzip.compress(b"bad mmdb"), gzip.compress(b"x")[:-3]])
def test_invalid_download(mocker, tmp_path, data):
    """Обрыв загрузки, ошибка gzip и повреждение MMDB не затирают старый файл."""
    path = tmp_path / "city.mmdb"
    path.write_bytes(b"old")
    mocker.patch.object(updater, "urlopen", return_value=io.BytesIO(data))
    with pytest.raises((OSError, EOFError, updater.maxminddb.InvalidDatabaseError)):
        updater.update(path)
    assert path.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [path]


def test_wrong_product(mocker, tmp_path):
    """Файл с другой структурой нельзя публиковать как City Lite."""
    db = mocker.patch.object(updater.maxminddb, "open_database").return_value.__enter__.return_value
    db.metadata.return_value.database_type = "DBIP-ASN-Lite"
    with pytest.raises(ValueError, match="тип MMDB"):
        updater.release(tmp_path / "other.mmdb")
