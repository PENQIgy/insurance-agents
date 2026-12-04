from   pydantic import BaseModel,Field
from uuid import UUID

class ChatRequest(BaseModel):
    thread_id :UUID
    message:str=Field(min_length=1)