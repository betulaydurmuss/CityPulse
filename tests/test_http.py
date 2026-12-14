import pytest

from pipeline import http


def test_rejects_hosts_outside_the_allow_list() -> None:
    with pytest.raises(http.HostNotAllowedError):
        http.get("https://example.org/data.csv")


def test_rejects_lookalike_hosts() -> None:
    with pytest.raises(http.HostNotAllowedError):
        http.get("https://api.open-meteo.com.attacker.example/v1/forecast")


def test_cache_key_depends_on_payload() -> None:
    url = "https://nip.tuik.gov.tr/Home/GetInformation"
    first = http._cache_path("POST", url, {"value": "ANKARA"})
    second = http._cache_path("POST", url, {"value": "İZMİR"})
    assert first != second
