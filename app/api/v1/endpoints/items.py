from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.item_schemas import ItemCreate, ItemResponse, ItemUpdate
from app.services.item_service import ItemService
from database.db import get_db


router = APIRouter(prefix="/items", tags=["Items"])


def get_item_service(db: AsyncSession = Depends(get_db)) -> ItemService:
    return ItemService(db)


@router.get("", response_model=list[ItemResponse])
async def list_items(
    current_user: User = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service),
):
    return await item_service.list_items(current_user)


@router.post("", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item(
    data: ItemCreate,
    current_user: User = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service),
):
    return await item_service.create_item(data, current_user)


@router.get("/{item_id}", response_model=ItemResponse)
async def get_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service),
):
    return await item_service.get_item(item_id, current_user)


@router.patch("/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: int,
    data: ItemUpdate,
    current_user: User = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service),
):
    return await item_service.update_item(item_id, data, current_user)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service),
):
    await item_service.delete_item(item_id, current_user)
