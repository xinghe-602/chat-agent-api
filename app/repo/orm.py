from sqlmodel import SQLModel,Field,Session,create_engine,select,func
from sqlalchemy import Index
from typing import Optional
from datetime import datetime,timezone
import uuid
from app.repo.raw import DB_PATH
class Conversation(SQLModel,table=True):
    __tablename__ = "conversations"
    id:str = Field(primary_key=True)
    title:str = ""
    created_at:str =""

class Message(SQLModel,table=True):
    __tablename__ = "messages"
    __table_args__ = (Index("idx_messages_conv","conversation_id","id"),)
    id:Optional[int] = Field(default=None,primary_key=True)
    conversation_id:str = ""
    role:str = ""
    content:str = ""
    created_at:str =""

engine = create_engine(f'sqlite:///{DB_PATH.as_posix()}',connect_args={'check_same_thread':False},)

def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    SQLModel.metadata.create_all(engine)


def save_turn(cid,title,user_msg,assistant_reply):
    is_new = not cid
    if is_new:
        cid = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    with Session(engine) as session:
        try:
            if is_new:
                session.add(Conversation(id = cid,title=title,created_at=now))
            session.add(Message(conversation_id=cid,role = "user",content=user_msg,created_at=now))
            session.add(Message(conversation_id=cid,role = "assistant",content=assistant_reply,created_at=now))
            session.commit()
        except Exception:
            session.rollback()
            raise
    return cid

def list_messages(cid):
    with Session(engine) as session:
        statement = (select(Message).where(Message.conversation_id ==cid).order_by(Message.id.asc()))
        return [m.model_dump() for m in session.exec(statement).all()]

def count_messages(cid):
    with Session(engine) as session:
        statement = select(func.count(Message.id)).where(Message.conversation_id == cid)
        return session.exec(statement).one()

def list_conversations():
    with Session(engine) as session:
        statement = select(Conversation).order_by(Conversation.created_at.desc())
        return [{"id":c.id,"title":c.title,"created_at":c.created_at} for c in session.exec(statement).all()]