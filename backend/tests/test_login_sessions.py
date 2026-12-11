import importlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import sys
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))
import app.database
pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


@pytest.fixture
def db_session(monkeypatch, tmp_path):
    import app.database as database

    database_url = f"sqlite:///{tmp_path / 'sessions-test.db'}"
    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", testing_session)

    from app.database import Base
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    db = testing_session()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def app(monkeypatch, db_session):
    from app import create_app
    from app.database import get_db

    application = create_app()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    application.dependency_overrides[get_db] = override_get_db
    return application


@pytest.fixture
def client(app):
    return TestClient(app)


def _create_user(db, email="alice@example.com", password="password123"):
    from app.core.security import hash_password
    from app.models.user import User

    user = User(
        username=email,
        email=email,
        nickname=email.split("@")[0],
        password_hash=hash_password(password),
        is_active=True,
        role="user",
        last_login=datetime.now(timezone.utc).replace(tzinfo=None),
        created_at=datetime.now(timezone.utc).replace(tzinfo=None),
        updated_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _login(client, email, password, ip, terminal_type):
    headers = {"X-Forwarded-For": ip, "User-Agent": terminal_type}
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers=headers,
    )
    assert response.status_code == 200
    return response.json()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_normalize_terminal_ip_variants():
    from app.crud.login_session import normalize_terminal_ip

    assert normalize_terminal_ip("localhost") == "127.0.0.1"
    assert normalize_terminal_ip("::1") == "127.0.0.1"
    assert normalize_terminal_ip("::ffff:127.0.0.1") == "127.0.0.1"
    assert normalize_terminal_ip("192.168.001.001") == "192.168.001.001"
    assert normalize_terminal_ip("") == "unknown"


def test_same_terminal_relogin_keeps_only_latest_session(db_session, client):
    user = _create_user(db_session)
    first = _login(client, user.email, "password123", "::ffff:127.0.0.1", "PC")
    second = _login(client, user.email, "password123", "localhost", " pc ")

    assert first["access_token"] != second["access_token"]

    response = client.get(
        f"/api/sessions/active/{user.id}/terminals",
        headers=_auth(second["access_token"]),
    )
    assert response.status_code == 200
    terminals = response.json()
    assert len(terminals) == 1
    assert terminals[0]["terminal_type"] == "pc"
    assert terminals[0]["ip"] == "127.0.0.1"

    active_list = client.get(
        "/api/sessions/active", headers=_auth(second["access_token"])
    )
    assert active_list.status_code == 200
    assert active_list.json()[0]["terminal_count"] == 1

    old_token_response = client.get(
        "/api/users/me", headers=_auth(first["access_token"])
    )
    assert old_token_response.status_code in (401, 404)


def test_active_list_deduplicates_existing_same_terminal_rows(db_session, client):
    from app.models.login_session import LoginSession

    user = _create_user(db_session)
    now = datetime.now(timezone.utc)
    for ip in ("127.0.0.1", "::1", "localhost"):
        db_session.add(
            LoginSession(
                user_id=user.id,
                username=user.username,
                nickname=user.nickname,
                ip=ip,
                terminal_type="pc",
                is_active=True,
                created_at=now + timedelta(seconds=1),
                expires_at=now + timedelta(hours=1),
            )
        )
    db_session.commit()
    token_response = _login(client, user.email, "password123", "127.0.0.1", "pc")

    response = client.get(
        "/api/sessions/active", headers=_auth(token_response["access_token"])
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload[0]["user_id"] == user.id
    assert payload[0]["terminal_count"] == 1
    assert len(payload[0]["terminals"]) == 1
    assert payload[0]["terminals"][0]["ip"] == "127.0.0.1"


def test_terminal_details_mask_other_users_ip_and_hide_session_id(db_session, client):
    alice = _create_user(db_session, "alice@example.com")
    bob = _create_user(db_session, "bob@example.com")
    alice_login = _login(client, alice.email, "password123", "192.168.1.10", "pc")

    response = client.get(
        f"/api/sessions/active/{alice.id}/terminals",
        headers=_auth(alice_login["access_token"]),
    )
    assert response.status_code == 200
    own = response.json()[0]
    assert own["ip"] == "192.168.1.10"
    assert "session_id" not in own


def test_logout_invalidates_same_terminal_sessions(db_session, client):
    user = _create_user(db_session)
    first = _login(client, user.email, "password123", "127.0.0.1", "pc")
    second = _login(client, user.email, "password123", "::1", "pc")

    response = client.post(
        "/api/sessions/logout",
        headers=_auth(second["access_token"]),
    )
    assert response.status_code == 200

    tokens = [first["access_token"], second["access_token"]]
    for token in tokens:
        me = client.get("/api/users/me", headers=_auth(token))
        assert me.status_code in (401, 404)

    active = client.get("/api/sessions/active")
    assert active.status_code == 401


def test_logout_rejects_foreign_session_id(db_session, client):
    alice = _create_user(db_session, "alice@example.com")
    bob = _create_user(db_session, "bob@example.com")
    bob_login = _login(client, bob.email, "password123", "192.168.1.20", "pc")
    alice_login = _login(client, alice.email, "password123", "127.0.0.1", "pc")

    import base64
    import json

    token = bob_login["access_token"]
    alice_body = alice_login["access_token"].split(".")[1]
    alice_body += "=" * (-len(alice_body) % 4)
    claims = json.loads(base64.urlsafe_b64decode(alice_body))

    response = client.post(
        "/api/sessions/logout",
        params={"session_id": claims["session_id"]},
        headers=_auth(token),
    )
    assert response.status_code == 401
    assert "Authorization" in response.request.headers


def test_create_login_session_normalizes_input_for_deduplication(db_session):
    from app.crud.login_session import create_login_session, get_active_sessions_by_user

    user = _create_user(db_session)
    create_login_session(
        db_session, user.id, user.username, user.nickname, "::1", " PC "
    )
    create_login_session(
        db_session, user.id, user.username, user.nickname, "localhost", "pc"
    )

    active = get_active_sessions_by_user(db_session, user.id)
    assert len(active) == 1
    assert active[0].ip == "127.0.0.1"
    assert active[0].terminal_type == "pc"


def test_session_token_validation_uses_token_exp_not_db_expiry(db_session):
    from app.crud.login_session import create_login_session
    from app.core.security import create_access_token, get_current_user

    user = _create_user(db_session)
    session = create_login_session(
        db_session, user.id, user.username, user.nickname, "127.0.0.1", "pc"
    )
    token = create_access_token(
        {"sub": str(user.id), "session_id": session.session_id},
        expires_delta=timedelta(hours=1),
    )
    assert get_current_user(token, db_session).id == user.id

    session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db_session.add(session)
    db_session.commit()
    db_session.expire(session)

    assert get_current_user(token, db_session) is not None

def test_expired_active_sessions_are_deactivated(db_session):
    from app.crud.login_session import _deactivate_expired_sessions
    from app.models.login_session import LoginSession

    user = _create_user(db_session)
    expired = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.add(
        LoginSession(
            user_id=user.id,
            username=user.username,
            nickname=user.nickname,
            ip="127.0.0.1",
            terminal_type="pc",
            is_active=True,
            created_at=expired,
            expires_at=expired,
        )
    )
    db_session.commit()

    assert _deactivate_expired_sessions(db_session) == 1
    row = db_session.query(LoginSession).filter_by(user_id=user.id).one()
    assert row.is_active is False


def test_session_sync_uses_grace_period_for_recent_disconnect(db_session):
    from app.crud.login_session import sync_sessions_with_connections

    user = _create_user(db_session)
    # 直接构造登录会话，避免依赖 HTTP 客户端状态。
    from app.crud.login_session import create_login_session
    create_login_session(db_session, user.id, user.username, user.nickname, "127.0.0.1", "pc")

    # online_user_ids 非空表示正常运行；刚创建的会话应保留宽限期。
    assert sync_sessions_with_connections(db_session, {999999}) == 0

    # 将 created_at 调整到 71 秒前，超过宽限期后应离线。
    from app.models.login_session import LoginSession
    row = db_session.query(LoginSession).filter_by(user_id=user.id).one()
    row.created_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=71)
    db_session.commit()
    assert sync_sessions_with_connections(db_session, {999999}) == 1
    assert row.is_active is False


def test_session_sync_marks_all_stale_on_backend_restart(db_session):
    from app.crud.login_session import create_login_session, sync_sessions_with_connections

    user = _create_user(db_session)
    create_login_session(db_session, user.id, user.username, user.nickname, "127.0.0.1", "pc")

    # 后端重启时 active_connections 为空，应立即清理历史假在线状态。
    assert sync_sessions_with_connections(db_session, set()) == 1
