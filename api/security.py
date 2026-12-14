"""Rate limiting and response headers.

The API runs behind the web container's nginx, which replaces any
X-Forwarded-For the visitor sent with the address it saw; uvicorn is started
with ``--proxy-headers`` so the limiter keys on that address, not on nginx's.
The API port is not published outside the Docker network, so nothing else can
set the header.
"""

from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from slowapi import Limiter
from slowapi.util import get_remote_address

DEFAULT_LIMIT = "120/minute"

limiter = Limiter(key_func=get_remote_address, default_limits=[DEFAULT_LIMIT])

API_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
    "Cross-Origin-Resource-Policy": "same-site",
}
# Swagger UI loads its script and styles from jsDelivr.
DOCS_CSP = (
    "default-src 'none'; script-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
    "style-src 'self' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; "
    "connect-src 'self'; frame-ancestors 'none'"
)
DOCS_PATHS = ("/api/docs", "/api/docs/oauth2-redirect")
CACHEABLE_SECONDS = 300


async def security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    for name, value in API_HEADERS.items():
        response.headers.setdefault(name, value)
    if request.url.path in DOCS_PATHS:
        response.headers["Content-Security-Policy"] = DOCS_CSP
    if request.method == "GET" and response.status_code == 200:
        # The data changes once a day at most.
        response.headers.setdefault("Cache-Control", f"public, max-age={CACHEABLE_SECONDS}")
    else:
        response.headers.setdefault("Cache-Control", "no-store")
    return response
