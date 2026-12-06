from pydantic import BaseModel

class ChatRequest(BaseModel):
    message:str
    conversation_id:str | None = None

class ChatResponse(BaseModel):
    reply:str
    mode:str
    conversation_id:str
    message_count:int

class MessageOut(BaseModel):
    id:int
    role:str
    content:str
    created_at:str

class HealthResponse(BaseModel):
    status:str
    mode:str

