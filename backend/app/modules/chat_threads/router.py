from typing import Annotated
from .sehemas import *
from app.modules.chat_threads.sehemas import ChatThreadRespnse
from .service import *
from app.infra.database import get_session
from fastapi import Request,Depends,Header,APIRouter
router = APIRouter(prefix="/api/v1/chat-threads",tags=["会话管理接口"])

def get_service(request:Request,session:AsyncSession = Depends(get_session)):
    agent=request.app.state.agent
    return ChatThreadService(session,agent)
@router.post("",response_model=ChatThreadRespnse)
async def create_chat_thread(
        request:ChatThreadCreate,
        user_id:Annotated[int,Header(alias="x-user-id")],
        service:ChatThreadService = Depends(get_service)
):
    return await service.add(user_id,request.title)

@router.get("",response_model=list[ChatThreadRespnse])
async def list_by_user_id(
        user_id:Annotated[int,Header(alias="x-user-id")],
        service:ChatThreadService = Depends(get_service)
):
    return await service.list_by_user_id(user_id)


@router.delete("/{thread_id}", status_code=204)
async def remove(
    thread_id: str,
    user_id: Annotated[int, Header(alias="x-user-id")],
    service: ChatThreadService = Depends(get_service),
):
    """删除会话"""
    await service.remove(user_id, thread_id)


"""重命名"""
@router.patch("/{thread_id}",response_model=ChatThreadRespnse)
async def rename(
        thread_id: str,
        request:ChatThreadCreate,
        user_id:Annotated[int,Header(alias="x-user-id")],
        service:ChatThreadService = Depends(get_service)
):
    return await service.rename(user_id, thread_id, request.title)

"""查询会话历史记录"""
@router.get("/{thread_id}/messages",response_model=ChatHistoryResponse)
async def get_chat_history(
        thread_id: str,
        user_id:Annotated[int,Header(alias="x-user-id")],
        service:ChatThreadService = Depends(get_service)
):
    return await service.get_chat_history(user_id,thread_id)