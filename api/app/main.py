import logging

from fastapi import APIRouter, FastAPI
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.api.auth import router as auth_router
from app.api.catalog import router as catalog_router
from app.api.dictionary import router as dictionary_router
from app.api.goals import router as goals_router
from app.api.review import router as review_router
from app.api.users import router as users_router
from app.config import settings
from app.dictionary.lemma import warm_lemmatizer


def create_app() -> FastAPI:
    app = FastAPI(title="IELTS Phrase Trainer")
    # CORS (optional): the SPA normally calls the API same-origin through the web
    # container's /api proxy, so no CORS is needed. But when the page origin can
    # differ from the API origin (scheme/host mismatch, e.g. http page -> https
    # API), the browser first sends a preflight OPTIONS; without this middleware
    # FastAPI 405s it and the browser blocks the actual POST (register/login fail).
    # Enabled only when CORS_ALLOWED_ORIGINS is set, so a same-origin deploy that
    # omits the variable keeps the previous strict behaviour.
    cors_origins = [
        o.strip() for o in settings.CORS_ALLOWED_ORIGINS.split(",") if o.strip()
    ]
    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Content-Type"],
        )

    # Sessions are stateless signed cookies (no server-side store): logout clears
    # only the caller's own cookie, and a captured cookie stays valid until
    # max_age expires. No server-side "log out everywhere" in v1.
    # CSRF (accepted v1 decision): relies on SameSite=Lax cookies (same-origin PWA,
    # one nginx origin); no CSRF token yet - revisit when money/goal-mutating
    # endpoints are added.
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.SECRET_KEY,
        https_only=settings.SESSION_HTTPS_ONLY,
        same_site="lax",
        max_age=settings.SESSION_MAX_AGE,
    )

    # Added last => outermost: rewrites request.client from X-Forwarded-For (only when
    # the peer is trusted) before anything else, so the auth limiter keys on the real IP.
    trusted = [h.strip() for h in settings.TRUSTED_PROXY_HOSTS.split(",") if h.strip()]
    if trusted:
        app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=trusted)

    api = APIRouter(prefix="/api")

    @api.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    api.include_router(auth_router)
    api.include_router(users_router)
    api.include_router(review_router)
    api.include_router(dictionary_router)
    api.include_router(goals_router)
    api.include_router(catalog_router)

    app.include_router(api)

    try:
        warm_lemmatizer()
    except Exception:  # never block startup on a warm-up failure
        logging.getLogger(__name__).warning("lemmatizer warm-up failed at startup", exc_info=True)
    return app


app = create_app()
