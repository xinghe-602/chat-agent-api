import sqlite3
import uuid
from  contextlib import contextmanager
from datetime import datetime,timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent.parent / 'data' / "chat.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH,check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn

@contextmanager
def session():
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with session() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                title TEXT,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages (conversation_id,id)"
        )

def insert_conversation(conn,cid,title):
    conn.execute(
        "INSERT INTO conversations(id,title,created_at) VALUES (?,?,?)",(cid,title,datetime.now(timezone.utc).isoformat()),
    )


def save_turn(cid,title,user_msg,assistant_reply):
    now = datetime.now(timezone.utc).isoformat()
    with session() as conn:
        if not cid:
            cid = str(uuid.uuid4())
            insert_conversation(conn,cid,title)
        conn.execute(
            "INSERT INTO messages(conversation_id,role,content,created_at) VALUES (?,?,?,?)",(cid,"user",user_msg,now),
        )
        conn.execute(
            "INSERT INTO messages(conversation_id,role,content,created_at) VALUES (?,?,?,?)",(cid,"assistant",assistant_reply,now),
        )
    return cid

def list_messages(cid):
    with session() as conn:
        rows = conn.execute("SELECT * FROM messages WHERE conversation_id = ? ORDER BY id ASC ",(cid,))
        return [dict(r) for r in rows]

def count_messages(cid):
    with session() as conn:
        return conn.execute(
            "SELECT count(*) FROM messages WHERE conversation_id=?",(cid,)
        ).fetchone()[0]

def list_conversations():
    with session() as conn:
        rows = conn.execute(
            "SELECT id,title,created_at FROM conversations ORDER BY created_at DESC "
        )
        return [dict(r) for r in rows]