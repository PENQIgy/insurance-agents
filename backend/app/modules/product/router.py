from decimal import Decimal

from fastapi import APIRouter, Depends,Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.chat_threads.router import get_service
from app.modules.product.schemas import ProductResponse
from app.modules.product.service import ProductService
from app.modules.product.models import Product

router = APIRouter(prefix="/api/v1/products",tags=["产品管理相关接口"])
@router.get("",response_model=list[ProductResponse])
async def list_products(
    category:str |None=None,
    session:AsyncSession = Depends(get_session)
    ) -> list[ProductResponse]:
    service=ProductService(session)
    return await service.list_products(category)

@router.get("/candidates",response_model=list[ProductResponse])
async def find_candidates(
    premium_min: Decimal|None=None,
    limit_per_category:int=5,
    categories:list[str]=Query(min_length=1),
    service:ProductService=Depends(get_service)
    ) -> list[Product]:
    return await service.find_candidates(premium_min=premium_min,limit_per_category=limit_per_category,categories=categories)

