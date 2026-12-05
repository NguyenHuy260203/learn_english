import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.api.ratelimit import auth_rate_limit
from app.api.session import clear_session, set_session
from app.models.user import User
from app.schemas.auth import LoginIn, RegisterIn, UserOut
from app.security import hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

_INVALID = "Invalid email or password"
# Verified against when the email is unknown, so timing matches a wrong password.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(auth_rate_limit)],
)
async def register(
    body: RegisterIn, request: Request, db: AsyncSession = Depends(get_db)
) -> User:
    email = body.email.lower()
    existing = await db.execute(select(User.id).where(User.email == email))
    if existing.first() is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        id=uuid.uuid4(),
        email=email,
        password_hash=hash_password(body.password),
        pace="standard",
        onboarded=False,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    set_session(request, user.id)
    return user


@router.post("/login", response_model=UserOut, dependencies=[Depends(auth_rate_limit)])
async def login(
    body: LoginIn, request: Request, db: AsyncSession = Depends(get_db)
) -> User:
    res = await db.execute(select(User).where(User.email == body.email.lower()))
    user = res.scalar_one_or_none()
    ph = user.password_hash if user else _DUMMY_HASH
    ok = verify_password(body.password, ph)
    if user is None or not ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _INVALID)
    set_session(request, user.id)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request) -> Response:
    clear_session(request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
