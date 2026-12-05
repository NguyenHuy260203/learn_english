from fastapi import APIRouter, FastAPI
from starlette.middleware.sessions import SessionMiddleware

from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.config import settings


def create_app() -> FastAPI:
    app = FastAPI(title="IELTS Phrase Trainer")
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.SECRET_KEY,
        https_only=settings.SESSION_HTTPS_ONLY,
        same_site="lax",
    )

    api = APIRouter(prefix="/api")

    @api.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    api.include_router(auth_router)
    api.include_router(users_router)

    app.include_router(api)
    return app


app = create_app()
