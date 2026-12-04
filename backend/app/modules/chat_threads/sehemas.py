from datetime import datetime
from uuid import UUID

from   pydantic import BaseModel,Field, field_validator

class ChatThreadCreate(BaseModel):
    title: str= Field(default="Title",min_length=1,max_length=100)

    @field_validator("title", mode="before")
#这是去空格逻辑
    @classmethod
    def normalize_title(cls, value: str) -> str:
        return value.strip()
class ChatThreadRespnse(BaseModel):
    title: str
    id:UUID
    created_at: datetime
    updated_at:datetime

from typing import Any, Literal

from pydantic import BaseModel


class ChatMessageResponse(BaseModel):
    """历史消息"""

    role: Literal["user", "assistant"]
    content: str


class ChatHistoryResponse(BaseModel):
    """会话历史响应"""

    thread_id: UUID
    messages: list[ChatMessageResponse]