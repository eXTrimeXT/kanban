from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..database.zup_connection import get_zup_db
from .schemas import PositionListResponse, PositionRead
from .services import PositionService

router = APIRouter()


def get_position_service(db: AsyncSession = Depends(get_zup_db)) -> PositionService:
    return PositionService(db)


@router.get("/", response_model=PositionListResponse)
async def list_positions(
    skip: int = 0,
    limit: int = 100,
    only_active: Optional[bool] = None,
    service: PositionService = Depends(get_position_service),
):
    items, total = await service.get_paginated(
        skip=skip, limit=limit, only_active=only_active
    )
    return PositionListResponse(items=items, total=total)


@router.get("/{guid}", response_model=PositionRead)
async def get_position(
    guid: str,
    service: PositionService = Depends(get_position_service),
):
    return PositionRead.model_validate(
        await service.get_position_by_guid_or_404(guid)
    )


@router.get("/search/", response_model=list[PositionRead])
async def search_positions(
    q: str,
    service: PositionService = Depends(get_position_service),
):
    rows = await service.search_by_name(q)
    return [PositionRead.model_validate(r) for r in rows]