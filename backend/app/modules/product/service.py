from decimal import Decimal

from app.modules.product.models import Product
from app.modules.product.repository import ProductRepository
from sqlalchemy.ext.asyncio import AsyncSession


class ProductService:

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = ProductRepository(session)

    async def list_products(self, category: str | None = None) -> list[Product]:
        return await self.repository.query_by_category(category)

    async def find_candidates(
        self,
        categories: list[str] | None,
        premium_min: Decimal | None,
        limit_per_category: int,
    ) -> list[Product]:
        # 委托给仓储层执行真正的查询，避免递归调用自身导致 RecursionError
        return await self.repository.find_candidates(
            categories=categories or [],
            premium_min=premium_min,
            limit_per_category=limit_per_category,
        )

