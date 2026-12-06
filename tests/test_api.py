import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.repo import get_repo


@pytest.fixture()
def client():
    # 必须用 with：lifespan 只有在上下文管理器里才会触发
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_new_conversation_writes_two_messages(client):
    r = client.post("/chat", json={"message": "你好"})
    assert r.status_code == 200
    body = r.json()
    assert body["conversation_id"]
    assert body["message_count"] == 2

    rows = client.get(f"/conversations/{body['conversation_id']}/messages").json()
    assert [m["role"] for m in rows] == ["user", "assistant"]


def test_continue_conversation_does_not_create_new_one(client):
    cid = client.post("/chat", json={"message": "第一轮"}).json()["conversation_id"]

    r = client.post("/chat", json={"message": "第二轮", "conversation_id": cid})
    assert r.status_code == 200
    assert r.json()["message_count"] == 4

    # 续写不能新建会话：这是 Day4 "一次对话建两条会话" 那个 bug 的回归保护
    convs = client.get("/conversations").json()["conversations"]
    assert len(convs) == 1
    assert convs[0]["id"] == cid


def test_nonexistent_conversation_returns_404(client):
    r = client.get("/conversations/does-not-exist-123/messages")
    assert r.status_code == 404


def test_empty_message_rejected_without_side_effect(client):
    before = len(client.get("/conversations").json()["conversations"])
    r = client.post("/chat", json={"message": "   "})
    assert r.status_code == 400
    after = len(client.get("/conversations").json()["conversations"])
    assert after == before


def test_save_turn_is_atomic(tmp_path):
    """写 assistant 失败时必须零残留——raw 和 orm 都得过。"""
    repo = get_repo()
    before = len(repo.list_conversations())

    with pytest.raises(Exception):
        repo.save_turn(None, "标题", "用户消息", object())  # 故意让第二条写失败

    assert len(repo.list_conversations()) == before, "回滚失败：留下了孤儿会话"
