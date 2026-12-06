import pytest
from sqlmodel import create_engine

import app.repo.orm as orm_module
import app.repo.raw as raw_module


@pytest.fixture(autouse=True)
def isolate_db(tmp_path, monkeypatch):
    """每个用例一个全新的库文件，绝不碰 data/chat.db。"""
    db = tmp_path / "test.db"

    # raw：DB_PATH 是模块常量，函数调用时才读它，换属性即可
    monkeypatch.setattr(raw_module, "DB_PATH", db)

    # orm：engine 在 import 那一刻就用旧 DB_PATH 建好了，
    # 改 DB_PATH 无效，必须换一个新的 engine 对象
    new_engine = create_engine(
        f"sqlite:///{db.as_posix()}", connect_args={"check_same_thread": False}
    )
    monkeypatch.setattr(orm_module, "engine", new_engine)

    from app.repo import get_repo

    get_repo().init_db()

    yield db

    new_engine.dispose()