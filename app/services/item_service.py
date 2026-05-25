from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.item import Item
from app.models.user import User
from app.schemas.item_schemas import ItemCreate, ItemUpdate


class ItemService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_items(self, user: User) -> list[Item]:
        result = await self.db.execute(
            select(Item).where(Item.owner_id == user.id).order_by(Item.created_at.desc())
        )
        return list(result.scalars().all())

    async def create_item(self, data: ItemCreate, user: User) -> Item:
        item = Item(**data.model_dump(), owner_id=user.id)
        self.db.add(item)
        await self.db.commit()
        await self.db.refresh(item)
        return item

    async def get_item(self, item_id: int, user: User) -> Item:
        result = await self.db.execute(
            select(Item).where(Item.id == item_id, Item.owner_id == user.id)
        )
        item = result.scalar_one_or_none()
        if item is None:
            raise NotFoundError("Item was not found")

        return item

    async def update_item(self, item_id: int, data: ItemUpdate, user: User) -> Item:
        item = await self.get_item(item_id, user)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(item, field, value)

        self.db.add(item)
        await self.db.commit()
        await self.db.refresh(item)
        return item

    async def delete_item(self, item_id: int, user: User) -> None:
        item = await self.get_item(item_id, user)
        await self.db.delete(item)
        await self.db.commit()
