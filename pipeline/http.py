"""HTTP access for the fetch scripts.

Every outbound request goes through ``get`` or ``post`` here, which refuse any
host outside a fixed allow-list, retry politely and keep a copy of each
response on disk so a rerun does not hit the source again.
"""

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from pipeline.config import CACHE

log = logging.getLogger(__name__)

USER_AGENT = "CityPulse/0.1 (data mining course project)"

ALLOWED_HOSTS = frozenset(
    {
        "air-quality-api.open-meteo.com",
        "archive-api.open-meteo.com",
        "api.open-meteo.com",
        "download.geofabrik.de",
        "data.ibb.gov.tr",
        "nip.tuik.gov.tr",
        "www.geoboundaries.org",
        "github.com",
        "media.githubusercontent.com",
        "raw.githubusercontent.com",
        "tr.wikipedia.org",
        "en.wikipedia.org",
        "query.wikidata.org",
        "sim.csb.gov.tr",
    }
)


class HostNotAllowedError(ValueError):
    pass


def _check_host(url: str) -> None:
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.scheme != "https" or host not in ALLOWED_HOSTS:
        raise HostNotAllowedError(f"refusing request to {url!r}: not https on the allow-list")


def _check_redirect(response: requests.Response, *args: Any, **kwargs: Any) -> None:
    """Hold every redirect hop to the same allow-list as the first URL."""
    if response.is_redirect:
        _check_host(requests.compat.urljoin(response.url, response.headers["location"]))


def _session() -> requests.Session:
    retry = Retry(
        total=5,
        backoff_factor=2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET", "POST"),
        respect_retry_after_header=True,
    )
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    session.hooks["response"].append(_check_redirect)
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


_SESSION = _session()


def _cache_path(method: str, url: str, payload: dict[str, Any] | None) -> Path:
    key = json.dumps([method, url, payload], sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(key.encode()).hexdigest()
    host = urlsplit(url).hostname or "unknown"
    return CACHE / host / digest[:2] / digest


def _request(
    method: str,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    data: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    use_cache: bool = True,
    timeout: float = 120,
    pause: float = 0.0,
) -> bytes:
    full_url = f"{url}?{urlencode(params, doseq=True)}" if params else url
    _check_host(full_url)
    path = _cache_path(method, full_url, data)
    if use_cache and path.exists():
        return path.read_bytes()

    response = _SESSION.request(method, full_url, data=data, headers=headers, timeout=timeout)
    response.raise_for_status()
    body = response.content
    if use_cache:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    if pause:
        time.sleep(pause)
    return body


def get(url: str, *, params: dict[str, Any] | None = None, **kwargs: Any) -> bytes:
    return _request("GET", url, params=params, **kwargs)


def post(url: str, *, data: dict[str, Any] | None = None, **kwargs: Any) -> bytes:
    return _request("POST", url, data=data, **kwargs)


def get_json(url: str, *, params: dict[str, Any] | None = None, **kwargs: Any) -> Any:
    return json.loads(get(url, params=params, **kwargs))


def download(url: str, target: Path, *, chunk_size: int = 1 << 20, attempts: int = 6) -> Path:
    """Stream a large file to ``target``; skipped when the file already exists.

    A dropped connection resumes from the bytes already on disk when the
    server honours range requests, and starts over when it does not.
    """
    _check_host(url)
    if target.exists():
        log.info("already downloaded: %s", target.name)
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")

    for attempt in range(1, attempts + 1):
        offset = partial.stat().st_size if partial.exists() else 0
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        try:
            with _SESSION.get(url, stream=True, timeout=600, headers=headers) as response:
                response.raise_for_status()
                resumed = response.status_code == 206
                with partial.open("ab" if resumed else "wb") as handle:
                    for chunk in response.iter_content(chunk_size):
                        handle.write(chunk)
            partial.replace(target)
            return target
        except (requests.ConnectionError, requests.exceptions.ChunkedEncodingError) as error:
            log.warning("download of %s broke (attempt %d): %s", target.name, attempt, error)
            time.sleep(5 * attempt)
    raise RuntimeError(f"could not download {url} after {attempts} attempts")
