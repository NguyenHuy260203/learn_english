from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.catalog.service import build_catalog, list_section_items
from app.schemas.catalog import CatalogOut, SectionItemsOut

router = APIRouter(
    prefix="/catalog", tags=["catalog"], dependencies=[Depends(get_current_user)]
)


@router.get("", response_model=CatalogOut)
async def get_catalog(
    user=Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> CatalogOut:
    return await build_catalog(db, user, datetime.now(timezone.utc))


@router.get("/sections/{section_id}/items", response_model=SectionItemsOut)
async def section_items(
    section_id: UUID,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SectionItemsOut:
    return await list_section_items(db, user, section_id)
