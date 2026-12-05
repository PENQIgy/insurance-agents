from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.models import ParentChunk


class ParentChunkRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_by_ids(self, ids: list[str]) -> list[ParentChunk]:
        """按 parent_id 批量查询父块"""
        result = await self.session.execute(
            select(ParentChunk).where(
                ParentChunk.id.in_([UUID(pid) for pid in ids])
            )
        )
        return list(result.scalars().all())

    async def delete_by_product_id(self, product_id: int) -> None:
        await self.session.execute(
            delete(ParentChunk).where(
                ParentChunk.product_id == product_id
            )
        )

    def add_all(self, parent_chunks: list[ParentChunk]) -> None:
        self.session.add_all(parent_chunks)
