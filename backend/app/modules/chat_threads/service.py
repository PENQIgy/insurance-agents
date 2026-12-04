from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession
from .sehemas import ChatMessageResponse,ChatHistoryResponse
from .excpitions import ChatThreadException
from .models import ChatThread
from .repository import ChatThreadRepository
class ChatThreadService:
    def __init__(self,session:AsyncSession,agent:CompiledStateGraph):
        self.session = session
        self.repository = ChatThreadRepository(session)
        self.agent = agent
    async def add(self,user_id: int,title:str):
        async with  self.session.begin():
            chat_thread = ChatThread(user_id=user_id,title=title)
            self.session.add(chat_thread)
            return chat_thread

    async def remove(self, user_id: int, id: str):
        async with self.session.begin():
            # 1. 查询会话，校验会话是否属于当前用户
            chat_thread = await self.repository.required_owner(user_id, id)
            if not chat_thread:
                raise ChatThreadException()
            await self.agent.checkpointer.adelete_thread(id)
            # 3. 删除会话
            await self.repository.delete(chat_thread)



    async def list_by_user_id(self,user_id:int):
        return await self.repository.list_by_user_id(user_id)

    async def rename(self,user_id:int,id:str,title:str):
       async with self.session.begin():
           chat_thread=await self.repository.required_owner(user_id=user_id,id=id)
           if not chat_thread:
            raise ChatThreadException()
           chat_thread.title = title
           await self.session.flush()
           await self.session.refresh(chat_thread)
           return chat_thread


    async def get_chat_history(self,user_id:int,thread_id:str):
        """检察thread_id是否属于id"""
        chat_thread = await self.repository.required_owner(user_id=user_id, id=thread_id)
        if not chat_thread:
            raise ChatThreadException()
        config={"configurable":{"thread_id":thread_id}}
        state_snapshot=await self.agent.aget_state(config=config)
        messages=[]
        values=state_snapshot.values
        if not values:
            return ChatHistoryResponse(thread_id=thread_id, messages=[])
        for message in state_snapshot.values['messages']:
            if isinstance(message,HumanMessage):
                role="user"
            elif isinstance(message,AIMessage):
                role="assistant"
            else:
                continue
            if message.text:
                messages.append(ChatMessageResponse(role=role,content=message.text))
        return ChatHistoryResponse(thread_id=thread_id,messages=messages)
