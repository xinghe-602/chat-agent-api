# chat-agent-api

带对话持久化的 FastAPI Agent 服务。SQLite 数据层提供 **raw SQL** 与 **SQLModel** 两套实现，通过环境变量切换，二者共用同一份物理 schema。

Agent 当前为本地关键词匹配，不依赖外部模型；`AGENT_LLM_API_KEY` 存在时进入 LLM 占位模式，真实模型接入留到下一阶段。

## 技术栈

| 层 | 选型 |
|---|---|
| Web | FastAPI + Uvicorn |
| 数据 | SQLite（`sqlite3` 直写 / `SQLModel`） |
| 校验 | Pydantic v2 |
| 配置 | python-dotenv |
| 测试 | pytest + FastAPI TestClient |

已实现：对话写入、会话列表、按会话查历史、健康检查、双后端切换、事务原子性、测试隔离。
未实现：鉴权、流式输出、删除会话（因此暂无消息级联清理）、真实 LLM 调用。

关于级联：SQLite 默认 `PRAGMA foreign_keys=OFF`，两版建表均未声明外键约束。若后续补充删除接口，必须显式级联删除 `messages`，不能依赖数据库约束兜底。

## 快速开始

```bash
python -m venv venv
venv\Scripts\Activate.ps1        # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # macOS/Linux: cp .env.example .env
uvicorn app.main:app --reload
```

打开 <http://127.0.0.1:8000/docs> 查看交互式文档。数据库文件会在首次启动时自动创建于 `data/chat.db`。

切换数据层实现：

```bash
# Windows PowerShell
$env:DB_BACKEND = "orm"

# macOS / Linux
export DB_BACKEND=orm
```

默认 `raw`。

## API 契约

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| POST | `/chat` | 发一条消息，返回回复并落库 |
| GET | `/conversations` | 会话列表，按创建时间倒序 |
| GET | `/conversations/{cid}/messages` | 指定会话的全部消息，按写入顺序 |

**POST /chat**

```json
// 请求：conversation_id 省略或为 null 时新建会话
{ "message": "高等数学", "conversation_id": null }
```

```json
// 响应
{
  "reply": "高等数学是研究数量、结构、变化以及空间模型等概念的一门学科。",
  "mode": "local",
  "conversation_id": "6f1c3a52-...",
  "message_count": 2
}
```

`message_count` 是**该会话累计消息总数**，每轮对话 +2（用户一条 + 助手一条），不是轮数。

**GET /conversations**

```json
{ "conversations": [ { "id": "6f1c3a52-...", "title": "高等数学", "created_at": "2026-12-06T07:17:51.006312+00:00" } ] }
```

**GET /conversations/{cid}/messages**

返回裸数组，按 `id` 升序：

```json
[ { "id": 1, "role": "user", "content": "高等数学", "created_at": "..." },
  { "id": 2, "role": "assistant", "content": "...", "created_at": "..." } ]
```

`role` 取值固定为 `user` / `assistant`。

**错误码**

| 状态码 | 触发条件 |
|---|---|
| 400 | `message` 为空白字符串；校验发生在建会话之前，不会留下空会话 |
| 404 | 会话不存在或没有任何消息 |
| 422 | 请求体字段缺失或类型错误（FastAPI 自动） |
| 502 | Agent 内部异常 |
| 503 | 服务尚未完成启动（lifespan 未就绪） |

## 目录结构

```
w5-day7-fromscratch/
├── app/
│   ├── main.py          # 路由、lifespan、依赖注入、错误码映射
│   ├── agent.py         # 本地知识库 Agent，不依赖 Web 框架
│   ├── schemas.py       # Pydantic 请求/响应模型
│   ├── db_init.py       # 手动建库入口：python -m app.db_init
│   └── repo/
│       ├── __init__.py  # get_repo()：按 DB_BACKEND 返回实现模块
│       ├── raw.py       # sqlite3 手写 SQL
│       └── orm.py       # SQLModel 实现
├── tests/
│   ├── conftest.py      # 每个用例一个临时库，不触碰 data/chat.db
│   └── test_api.py
├── data/                # 运行时生成，已 gitignore
├── requirements.txt
├── pytest.ini
├── .env.example
└── .gitignore
```

两套实现必须导出同名同签名的函数，`main.py` 只依赖 `get_repo()` 的返回值：

```python
init_db()
save_turn(cid, title, user_msg, assistant_reply) -> cid
list_messages(cid) -> list[dict]
count_messages(cid) -> int
list_conversations() -> list[dict]
```

## 设计与取舍

**1. 事务边界收敛在 `save_turn`。**
一轮对话要写三条记录（一条会话 + 两条消息），它们在同一个事务里完成。可复用的写函数自己不提交，只由外层 `session()` 上下文管理器统一 commit / rollback。这样做的好处是：Agent 抛异常时数据库零残留，不会出现“有会话没有消息”的孤儿记录。

**2. raw 与 orm 的取舍。**
`raw.py` 直接拼 SQL，行为透明、调试直观，但换成 PostgreSQL 需要改动建表语句、占位符、自增主键、时间格式等约六处结构性代码。`orm.py` 用模型描述 schema，换库只改连接串，代价是必须显式声明 `__tablename__`（否则默认用类名小写）、必须用 `__table_args__` 声明索引（`create_all` 不会替你补索引）、并注意 `Session` 退出时不自动 commit。

两版的时间字段都以 `datetime.now(timezone.utc).isoformat()` 存为 TEXT 字符串，而不是 SQLAlchemy 的 `DateTime` 类型——后者在 SQLite 下会写成 `2026-12-06 07:17:51`（空格分隔、无时区），与 raw 的 `2026-12-06T07:17:51+00:00` 混存，字符串排序会错乱。

**3. 路由全部使用同步 `def`。**
Agent 的 `reply()` 是阻塞实现（关键词匹配，未来接 LLM 也是同步 HTTP）。`def` 路由会被 FastAPI 放进线程池执行，不会占住事件循环；若写成 `async def` 再调用阻塞函数，单个请求就会卡住整个 worker。

**4. Agent 与 Web 层解耦。**
`app/agent.py` 不 import 任何 Web 框架，`main.py` 通过 `app.state` 注入。替换 Agent 实现不需要动路由。

## 测试

```bash
python -m pytest -q                      # raw 后端
$env:DB_BACKEND = "orm"; python -m pytest -q   # orm 后端
```

6 个用例覆盖：健康检查、新建会话写入两条消息、续写不重复建会话、不存在的会话返回 404、空消息被拒且无副作用、`save_turn` 写入失败时整体回滚。

`conftest.py` 用 `tmp_path` 为每个用例创建独立库文件，并替换模块级 `DB_PATH` 与 `engine`，测试不会污染 `data/chat.db`。

注意用 `python -m pytest` 而不是裸 `pytest`：后者不会把项目根加入 `sys.path`，`conftest.py` 里的 `import app` 会失败。`pytest.ini` 里的 `pythonpath = .` 已兜住这一层。
