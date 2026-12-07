"""CORS preflight support (bugfix 2026-12-06).

The SPA normally talks to the API same-origin (nginx proxies /api), but the site
can also be served from a different origin than the API (scheme/host mismatch,
e.g. page on http://english... calling https://english...). A cross-origin JSON
POST makes the browser send a preflight OPTIONS first; without CORSMiddleware
that preflight 405s ("Method Not Allowed") and the browser blocks the real
request - so register/login fail with no API-level error.

Fix: optional CORSMiddleware driven by settings.CORS_ALLOWED_ORIGINS (CSV).
Empty (default) keeps the old behaviour: same-origin only, no CORS headers,
so a prod deploy without the CORS env fails closed exactly as before.
"""

import pytest
import pytest_asyncio

PREFLIGHT_HEADERS = {
    "Origin": "https://english.capy3r4.uk",
    "Access-Control-Request-Method": "POST",
    "Access-Control-Request-Headers": "content-type",
}

CORS_ORIGINS = "https://english.capy3r4.uk, https://www.capy3r4.uk"


@pytest_asyncio.fixture
async def cors_client(db_session, monkeypatch):
    """Fresh app (new middleware stack) with CORS enabled + shared test DB session."""
    import httpx

    from app.api.deps import get_db
    from app.config import settings
    from app.main import create_app

    monkeypatch.setattr(settings, "CORS_ALLOWED_ORIGINS", CORS_ORIGINS)
    application = create_app()

    async def _override():
        yield db_session

    application.dependency_overrides[get_db] = _override
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application), base_url="http://test"
    ) as c:
        yield c


@pytest.mark.asyncio
async def test_preflight_disabled_by_default_405(client):
    """No CORS_ALLOWED_ORIGINS -> old behaviour: preflight still 405s."""
    r = await client.options("/api/auth/register", headers=PREFLIGHT_HEADERS)
    assert r.status_code == 405


@pytest.mark.asyncio
async def test_preflight_enabled_ok(cors_client):
    r = await cors_client.options("/api/auth/register", headers=PREFLIGHT_HEADERS)
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "https://english.capy3r4.uk"
    assert "POST" in r.headers["access-control-allow-methods"]
    assert "content-type" in r.headers["access-control-allow-headers"].lower()


@pytest.mark.asyncio
async def test_preflight_behind_proxy_proto_header_ok(cors_client):
    """The prod chain (nginx-proxy -> web -> api) forwards X-Forwarded-Proto;
    the 405 seen in the prod log came with exactly this request shape."""
    r = await cors_client.options(
        "/api/auth/register",
        headers={**PREFLIGHT_HEADERS, "x-forwarded-proto": "https"},
    )
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_preflight_unknown_origin_gets_no_allow_header(cors_client):
    """Unlisted origin gets no allow-origin header -> browser blocks the result."""
    r = await cors_client.options(
        "/api/auth/register",
        headers={**PREFLIGHT_HEADERS, "Origin": "https://evil.example"},
    )
    assert r.status_code in (200, 400)
    assert "access-control-allow-origin" not in r.headers


@pytest.mark.asyncio
async def test_preflight_disallowed_method_rejected(cors_client):
    r = await cors_client.options(
        "/api/auth/register",
        headers={**PREFLIGHT_HEADERS, "Access-Control-Request-Method": "TRACE"},
    )
    assert r.status_code == 400  # browser blocks; request never reaches the route


@pytest.mark.asyncio
async def test_actual_post_carries_cors_headers(cors_client, db_session):
    r = await cors_client.post(
        "/api/auth/register",
        json={"email": "cors@example.com", "password": "correct-horse-battery"},
        headers={"Origin": "https://english.capy3r4.uk"},
    )
    assert r.status_code == 201
    assert r.headers["access-control-allow-origin"] == "https://english.capy3r4.uk"


@pytest.mark.asyncio
async def test_preflight_login_ok(cors_client):
    r = await cors_client.options("/api/auth/login", headers=PREFLIGHT_HEADERS)
    assert r.status_code == 200
