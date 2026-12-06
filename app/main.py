import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI,Depends,HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app import schemas
from app.agent import SimpleAgent
from app.repo import get_repo

load_dotenv()

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app:FastAPI):
    repo = get_repo()
    repo.init_db()
    app.state.agent = SimpleAgent()
    print(f"Agent 启动成功，当前模式：{app.state.agent.mode}")
    yield
    app.state.agent = None

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_agent():
    agent = getattr(app.state,"agent",None)
    if agent is None:
        raise HTTPException(status_code=503,detail="服务正在启动中，请稍后重试")
    return agent

@app.get("/health",response_model=schemas.HealthResponse)
def health():
    return {"status":"ok","mode":"llm" if os.getenv("AGENT_LLM_API_KEY") else "local"}

@app.post("/chat",response_model=schemas.ChatResponse)
def chat(req:schemas.ChatRequest,agent=Depends(get_agent)):
    if not req.message.strip():
        raise HTTPException(status_code=400,detail="Message cannot be empty")

    try:
        reply = agent.reply(req.message)
    except Exception as e:
        logger.error(f"Agent 内部异常:{e}",exc_info=True)
        raise HTTPException(status_code=502,detail="上游服务暂不可用，请稍后重试")

    repo = get_repo()
    cid = repo.save_turn(
        cid=req.conversation_id,
        title=req.message[:20],
        user_msg=req.message,
        assistant_reply=reply,
    )

    return schemas.ChatResponse(
        reply=reply,
        mode=agent.mode,
        conversation_id=cid,
        message_count=repo.count_messages(cid),
    )

@app.get("/conversations")
def get_conversations():
    return {"conversations":get_repo().list_conversations()}

@app.get("/conversations/{cid}/messages",response_model=list[schemas.MessageOut])
def get_conversation_messages(cid:str):
    messages = get_repo().list_messages(cid)
    if not messages:
        raise HTTPException(status_code=404,detail="Conversation not found")
    return messages