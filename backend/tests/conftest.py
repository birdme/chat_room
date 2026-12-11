import sys
import itertools
from pathlib import Path

import pytest
import time
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import app.database as database
from app.database import Base
import app.models  # noqa: F401


@pytest.fixture(autouse=True)
def isolate_message_storage(monkeypatch, tmp_path):
    """把聊天记录和上传目录重定向到临时目录，避免测试污染真实数据。"""
    from app.core.config import settings
    import app.services.chat_record_service as chat_record_service
    import app.services.cleanup_service as cleanup_service
    import app.utils.file_utils as file_utils

    messages_dir = tmp_path / "messages"
    uploads_dir = tmp_path / "uploads"
    messages_dir.mkdir()
    uploads_dir.mkdir()

    monkeypatch.setattr(file_utils, "MESSAGES_DIR", str(messages_dir))
    monkeypatch.setattr(chat_record_service, "MESSAGES_DIR", str(messages_dir))
    monkeypatch.setattr(cleanup_service, "MESSAGES_DIR", str(messages_dir))
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(uploads_dir))

    return {"messages": messages_dir, "uploads": uploads_dir}


@pytest.fixture
def db_session(monkeypatch, tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'chat-test.db'}",
        connect_args={"check_same_thread": False, "timeout": 10},
    )
    testing_session = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", testing_session)

    Base.metadata.create_all(bind=engine)
    db = testing_session()
    try:
        yield db
    finally:
        try:
            db.rollback()
        except Exception:
            db.close()
        else:
            db.close()
            Base.metadata.drop_all(bind=engine)


@pytest.fixture
def app(monkeypatch, db_session):
    from app import create_app
    from app.database import get_db, init_db, SessionLocal

    import app as app_package

    # create_app 的 lifespan 会通过闭包引用 app.__init__ 中导入的 init_db。
    # 测试中将其指向当前临时引擎，避免 TestClient 初始化真实数据库。
    monkeypatch.setattr(
        app_package,
        "init_db",
        init_db,
    )
    application = create_app()

    def override_get_db():
        # 生产环境中每个 HTTP 请求 / WebSocket 连接使用独立 Session。
        # 测试也按此语义隔离，避免 WS 断开回调与测试线程并发使用
        # 同一个 Session 导致 SQLAlchemy 状态冲突。
        request_db = SessionLocal()
        try:
            yield request_db
        finally:
            request_db.close()

    application.dependency_overrides[get_db] = override_get_db
    return application


@pytest.fixture
def clean_websocket_manager():
    from app.websocket.manager import manager

    active_connections = manager.active_connections
    room_connections = manager.room_connections
    private_connections = manager.private_connections
    notification_connections = manager.notification_connections
    heartbeat_task = manager._heartbeat_task
    manager._heartbeat_task = None
    try:
        yield manager
    finally:
        manager.active_connections = active_connections
        manager.room_connections = room_connections
        manager.private_connections = private_connections
        manager.notification_connections = notification_connections
        manager._heartbeat_task = heartbeat_task


@pytest.fixture
def client(app, clean_websocket_manager):
    with TestClient(app) as test_client:
        yield test_client
        time.sleep(0)


@pytest.fixture
def user_factory(db_session):
    """直接建用户并返回 ORM 对象，避免测试受登录速率限制影响。"""
    from app.core.security import hash_password
    from app.models.user import User

    counter = itertools.count(1)

    def create(nickname=None, is_active=True, password="password123"):
        index = next(counter)
        email = f"{nickname or 'user'}{index}@example.com"
        user = User(
            username=email,
            email=email,
            nickname=nickname or f"用户{index}",
            password_hash=hash_password(password),
            is_active=is_active,
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
        return user

    return create


@pytest.fixture
def auth_headers():
    """为已建用户签发可直接使用的 Bearer token。"""
    from app.core.security import create_access_token

    def make(user):
        token = create_access_token({"sub": str(user.id)})
        return {"Authorization": f"Bearer {token}"}

    return make


@pytest.fixture
def fast_client(app, clean_websocket_manager):
    """禁用 lifespan 的轻量客户端，供不依赖启动清理逻辑的 WS 测试使用。"""
    with TestClient(app, raise_server_exceptions=True) as test_client:
        yield test_client
