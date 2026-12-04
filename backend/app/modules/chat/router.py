from typing import Annotated

from fastapi import APIRouter,Request
from fastapi.params import Depends, Header
from fastapi.sse import EventSourceResponse
from sqlalchemy.ext.asyncio import AsyncSession

from .schemas import ChatRequest
from .service import ChatService
from ...infra.database import get_session

router = APIRouter(prefix="/api/v1/chat",tags=["ai聊天对话接口"])
"""定义get_service"""
def get_chat_service(http_request:Request,session:AsyncSession=Depends(get_session)):
    agent = http_request.app.state.agent
    return ChatService(agent,session)


@router.post("", response_class=EventSourceResponse)
async def chat(request:ChatRequest,user_id:Annotated[int,Header(alias="x-user-id")],service:ChatService=Depends(get_chat_service)):
    async for sse in service.chat_stream(user_id,request):
        yield sse
