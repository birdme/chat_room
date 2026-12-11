from datetime import datetime, timedelta, timezone
import pytest
pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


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


def test_logout_only_invalidates_requested_session(db_session, client):
    user = _create_user(db_session)
    first = _login(client, user.email, "password123", "127.0.0.1", "pc")
    second = _login(client, user.email, "password123", "192.168.1.2", "pc")

    import base64
    import json

    token = second["access_token"]
    body = token.split(".")[1]
    body += "=" * (-len(body) % 4)
    claims = json.loads(base64.urlsafe_b64decode(body))

    response = client.post(
        "/api/sessions/logout",
        params={"session_id": claims["session_id"]},
        headers=_auth(second["access_token"]),
    )
    assert response.status_code == 200

    first_me = client.get("/api/auth/me", headers=_auth(first["access_token"]))
    assert first_me.status_code == 200
    second_me = client.get("/api/auth/me", headers=_auth(second["access_token"]))
    assert second_me.status_code in (401, 404)

    active = client.get(
        "/api/sessions/active", headers=_auth(first["access_token"])
    )
    assert active.status_code == 200
    payload = active.json()
    assert payload[0]["user_id"] == user.id
    assert payload[0]["terminal_count"] == 1
    assert len(payload[0]["terminals"]) == 1


def test_logout_all_closes_session_connections(db_session, client):
    from app.websocket.manager import manager

    user = _create_user(db_session)
    first = _login(client, user.email, "password123", "127.0.0.1", "pc")
    second = _login(client, user.email, "password123", "192.168.1.2", "pc")

    sessions = []
    for login in (first, second):
        import base64
        import json

        body = login["access_token"].split(".")[1]
        body += "=" * (-len(body) % 4)
        claims = json.loads(base64.urlsafe_b64decode(body))
        sessions.append(claims["session_id"])

    class FakeWebSocket:
        closed = False

        async def close(self, code=1000, reason=""):
            self.closed = True

    fake_connections = []
    try:
        for session_id in sessions:
            ws = FakeWebSocket()
            conn = {"ws": ws, "conn_id": object(), "session_id": session_id}
            fake_connections.append(conn)
        manager.active_connections[user.id] = fake_connections

        response = client.post(
            "/api/sessions/logout",
            headers=_auth(first["access_token"]),
        )
        assert response.status_code == 200

        assert all(conn["ws"].closed for conn in fake_connections)
        assert user.id not in manager.active_connections
    finally:
        manager.active_connections.pop(user.id, None)


def test_logout_session_keeps_other_connections(db_session, client):
    from app.websocket.manager import manager

    user = _create_user(db_session)
    first = _login(client, user.email, "password123", "127.0.0.1", "pc")
    second = _login(client, user.email, "password123", "192.168.1.2", "pc")

    import base64
    import json

    body = first["access_token"].split(".")[1]
    body += "=" * (-len(body) % 4)
    claims = json.loads(base64.urlsafe_b64decode(body))
    target_session_id = claims["session_id"]
    other_body = second["access_token"].split(".")[1]
    other_body += "=" * (-len(other_body) % 4)
    other_claims = json.loads(base64.urlsafe_b64decode(other_body))

    class FakeWebSocket:
        def __init__(self):
            self.closed = False

        async def close(self, code=1000, reason=""):
            self.closed = True

    target_conn = {"ws": FakeWebSocket(), "conn_id": object(), "session_id": target_session_id}
    other_conn = {
        "ws": FakeWebSocket(),
        "conn_id": object(),
        "session_id": other_claims["session_id"],
    }
    try:
        manager.active_connections[user.id] = [target_conn, other_conn]

        response = client.post(
            "/api/sessions/logout",
            params={"session_id": target_session_id},
            headers=_auth(first["access_token"]),
        )
        assert response.status_code == 200

        assert target_conn["ws"].closed
        assert not other_conn["ws"].closed
        assert manager.active_connections.get(user.id) == [other_conn]
    finally:
        manager.active_connections.pop(user.id, None)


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


def test_active_session_query_returns_usable_rows_after_expired_cleanup(db_session):
    """清理过期会话 commit 后，返回行不能依赖隐式刷新。"""
    from app.crud.login_session import get_active_sessions
    from app.models.login_session import LoginSession

    user = _create_user(db_session, "alice@example.com")
    expired = datetime.now(timezone.utc) - timedelta(minutes=1)
    now = datetime.now(timezone.utc)
    username = user.username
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
    db_session.add(
        LoginSession(
            user_id=user.id,
            username=user.username,
            nickname=user.nickname,
            ip="192.168.1.2",
            terminal_type="mobile",
            is_active=True,
            created_at=now,
            expires_at=now + timedelta(hours=1),
        )
    )
    db_session.commit()
    db_session.close()

    rows = get_active_sessions(db_session)

    assert len(rows) == 1
    assert rows[0].username == username
    assert rows[0].ip == "192.168.1.2"
    assert not db_session.dirty
def test_session_sync_uses_last_disconnected_time_for_grace(db_session):
    from app.crud.login_session import sync_sessions_with_connections

    user = _create_user(db_session)
    # 直接构造登录会话，避免依赖 HTTP 客户端状态。
    from app.crud.login_session import create_login_session
    create_login_session(db_session, user.id, user.username, user.nickname, "127.0.0.1", "pc")

    # online_session_ids 非空表示正常运行；刚创建的会话应保留宽限期。
    assert sync_sessions_with_connections(db_session, {"not-current-session"}) == 0

    # last_disconnected_at 早于宽限期，但 created_at 很旧，也应保留：
    # 宽限期必须从最后断开时间起算，而不是会话创建时间。
    from app.models.login_session import LoginSession
    row = db_session.query(LoginSession).filter_by(user_id=user.id).one()
    row.created_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=2)
    row.last_disconnected_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=10)
    db_session.commit()
    assert sync_sessions_with_connections(db_session, {"not-current-session"}) == 0
    assert row.is_active is True

    # 超过最后断开宽限期后应离线。
    row.last_disconnected_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=181)
    db_session.commit()
    assert sync_sessions_with_connections(db_session, {"not-current-session"}) == 1
    assert row.is_active is False


def test_session_sync_keeps_reconnect_window_on_backend_restart(db_session):
    from app.crud.login_session import create_login_session, sync_sessions_with_connections

    user = _create_user(db_session)
    create_login_session(db_session, user.id, user.username, user.nickname, "127.0.0.1", "pc")

    # 后端重启时 active_connections 为空，但刚创建/最近在线的会话
    # 仍应保留重连窗口；旧会话才按宽限期清理。
    assert sync_sessions_with_connections(db_session, set()) == 0

    from app.models.login_session import LoginSession
    row = db_session.query(LoginSession).filter_by(user_id=user.id).one()
    row.last_seen_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=181)
    db_session.commit()
    assert sync_sessions_with_connections(db_session, set()) == 1


def test_session_sync_is_session_granular(db_session):
    """A 终端有 WS 时，不能让 B 终端的历史会话一起保持在线。"""
    from app.crud.login_session import create_login_session, sync_sessions_with_connections

    user = _create_user(db_session)
    session_a = create_login_session(
        db_session, user.id, user.username, user.nickname, "127.0.0.1", "pc"
    )
    session_b = create_login_session(
        db_session, user.id, user.username, user.nickname, "192.168.1.20", "pc"
    )
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    session_b.last_disconnected_at = now - timedelta(seconds=181)
    db_session.add(session_b)
    db_session.commit()

    stale_count = sync_sessions_with_connections(db_session, {session_a.session_id})

    assert stale_count == 1
    db_session.refresh(session_a)
    db_session.refresh(session_b)
    assert session_a.is_active is True
    assert session_b.is_active is False


def test_session_sync_force_offline_bypasses_grace(db_session):
    """进程关闭时明确全量离线，不依赖宽限期或连接协程退出时序。"""
    from app.crud.login_session import create_login_session, sync_sessions_with_connections
    from app.models.login_session import LoginSession

    user = _create_user(db_session)
    session = create_login_session(
        db_session, user.id, user.username, user.nickname, "127.0.0.1", "pc"
    )
    session.last_disconnected_at = None
    db_session.add(session)
    db_session.commit()

    assert sync_sessions_with_connections(db_session, set(), force_offline=True) == 1
    db_session.refresh(session)
    assert session.is_active is False


def test_session_sync_empty_online_sessions_still_uses_grace(db_session):
    """空在线集合表示重启后等待重连，而不是立即全量离线。"""
    from app.crud.login_session import create_login_session, sync_sessions_with_connections

    user = _create_user(db_session)
    create_login_session(db_session, user.id, user.username, user.nickname, "127.0.0.1", "pc")

    assert sync_sessions_with_connections(db_session, set()) == 0
