from decimal import Decimal
from typing import Literal

from langchain.tools import tool

from app.infra.database import AsyncSessionFactory
from app.modules.product.models import Product
from app.modules.product.service import ProductService

# 支持的险种分类（与工具参数 categories 保持一致）
ProductCategory = Literal["medical", "critical_illness", "life", "accident"]
# 用户没有指定险种时，默认查询全部四个险种的候选产品
DEFAULT_CATEGORIES: list[ProductCategory] = ["medical", "critical_illness", "life", "accident"]


def _product_to_dict(product: Product) -> dict:
    """把 ORM 产品对象转成干净、可 JSON 序列化的字典，避免依赖 SQLAlchemy 内部状态。"""
    return {
        "id": product.id,
        "name": product.name,
        "clause_name": product.clause_name,
        "category": product.category,
        "insurer": product.insurer,
        "image_url": product.image_url,
        "description": product.description,
        "min_premium": float(product.min_premium) if product.min_premium is not None else None,
        "max_premium": float(product.max_premium) if product.max_premium is not None else None,
        "target_group": product.target_group,
        "highlights": product.highlights or [],
        "status": product.status,
    }


@tool
async def query_candidate_products(
    categories: list[ProductCategory] | None = None,
    premium_min: Decimal | None = None,
    limit_per_category: int = 5,
):
    """
    根据险种和保费条件查询可用于推荐的候选保险产品。当用户咨询具体保险产品或需要保险产品推荐时使用。

    Args:
        categories: 产品分类列表，可选值为 medical、critical_illness、life、accident；不传时默认查询全部四个险种。
        premium_min: 最低保费上限，可选参数，只返回最低保费小于该值的产品。
        limit_per_category: 每个险种最多返回的产品数量，可选参数，默认5。
    """
    async with AsyncSessionFactory() as session:
        # 1. 初始化 Service
        service = ProductService(session)
        # 2. 调用 Service，得到候选产品
        products: list[Product] = await service.find_candidates(
            categories=categories or DEFAULT_CATEGORIES,
            premium_min=premium_min,
            limit_per_category=limit_per_category,
        )
        # 3. 返回给 AI 干净可序列化的 JSON 数据
        return [_product_to_dict(product) for product in products]


@tool
async def query_product_clause(
        query: str,
        k: int,
        product_id: int,
) -> str:
    """查询指定保险产品的条款内容。

    Args:
        query: 需要从保险条款中查询的问题。
        product_id: 保险产品ID。
    """
    from app.rag import retriever

    chunks = await retriever.retrieve(query, k, product_id)
    if not chunks:
        return "没有查询到相关保险条款。"

    return "\n\n".join(
        f"章节：{' > '.join(chunk.section_path)}\n"
        f"内容：{chunk.content}"
        for chunk in chunks
    )