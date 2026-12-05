from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.dictionary.lookup import lookup_word
from app.schemas.dictionary import LookupOut

router = APIRouter(prefix="/dictionary", tags=["dictionary"])


@router.get("/lookup", response_model=LookupOut, dependencies=[Depends(get_current_user)])
async def lookup(
    q: str = Query(..., min_length=1, max_length=100),
    db: AsyncSession = Depends(get_db),
) -> LookupOut:
    return await lookup_word(db, q)
