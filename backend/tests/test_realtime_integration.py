import base64
import json
import time
from datetime import timedelta

import pytest


def _decode_session_id(token: str) -> str:
    body = token.split(".")[1]
    body += "=" * (-len(body) % 4)
    claims = json.loads(base64.urlsafe_b64decode(body))
    return claims["session_id"]


def _create_user(db, email="alice@example.com"):
    from app.core.security import hash_password
    from app.models.user import User

    user = User(
        username=email,
        email=email,
        nickname=email.split("@")[0],
        password_hash=hash_password("password123"),
        is_active=True,
        role="user",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _login(client, user, ip):
    response = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "password123"},
        headers={"X-Forwarded-For": ip, "User-Agent": "pc"},
    )
    assert response.status_code == 200
    payload = response.json()
    return payload["access_token"], _decode_session_id(payload["access_token"])


def _notifications(client, token):
    return client.websocket_connect(f"/ws/notifications?token={token}")


def _query_session(db, session_id):
    from app.models.login_session import LoginSession

    db.expire_all()
    return db.query(LoginSession).filter_by(session_id=session_id).one()


def _wait_until(predicate, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return predicate()


def test_1_heartbeat_is_isolated_by_connection_and_session(db_session, client):
    """通知通道心跳只保住当前连接/当前终端会话，不能让 B 终端误在线。"""
    from app.crud.login_session import sync_sessions_with_connections
    from app.websocket.manager import manager

    user = _create_user(db_session)
    token_a, session_id_a = _login(client, user, "127.0.0.1")
    token_b, session_id_b = _login(client, user, "192.168.1.20")

    with _notifications(client, token_a) as ws_a:
        welcome_a = json.loads(ws_a.receive_text())
        assert welcome_a["type"] == "connected"
        with _notifications(client, token_b) as ws_b:
            welcome_b = json.loads(ws_b.receive_text())
            assert welcome_b["type"] == "connected"
            conn_a = next(
                conn
                for conn in manager.active_connections[user.id]
                if conn["session_id"] == session_id_a
            )
            conn_b = next(
                conn
                for conn in manager.active_connections[user.id]
                if conn["session_id"] == session_id_b
            )
            # 欢迎消息必须逐连接发送，不能让两条连接共用同一个 conn_id。
            assert welcome_a["conn_id"] == conn_a["conn_id"]
            assert welcome_b["conn_id"] == conn_b["conn_id"]
            assert welcome_a["conn_id"] != welcome_b["conn_id"]
            conn_a["last_pong"] = 0.0
            conn_b["last_pong"] = 0.0

            # A 发送合法心跳后，只更新 A 连接的 pong 时间。
            ws_a.send_text(json.dumps({"type": "ping"}))
            assert json.loads(ws_a.receive_text())["type"] == "pong"

            assert conn_a["last_pong"] > 0.0
            assert conn_b["last_pong"] == 0.0

            # B 的心跳已超时，真实心跳检查只应清理 B，A 仍在线。
            client.portal.call(manager._check_heartbeats_once)
            assert manager.has_session_connection(user.id, session_id_a)
            assert not manager.has_session_connection(user.id, session_id_b)

            # 心跳超时关闭的是服务端连接；前端随后会走 onclose 进入宽限期，
            # 这里显式读取服务端关闭帧并等待 handler finally 写入断开时间。
            ws_b.close()
            with pytest.raises(Exception):
                ws_b.receive_text()

            assert _wait_until(
                lambda: _query_session(
                    db_session, session_id_b
                ).last_disconnected_at
                is not None
            )

            # 会话级在线同步必须剔除 B；A 的真实心跳不能作为 B 的在线证据。
            online = manager.get_online_session_ids()
            assert online == {session_id_a}
            assert sync_sessions_with_connections(db_session, online) == 0


def test_2_grace_starts_from_real_last_disconnected_at(db_session, client):
    """老会话刚真实断开时，宽限期不能错误引用很旧的 created_at。"""
    from app.crud.login_session import sync_sessions_with_connections
    from app.utils.time import utc_now

    user = _create_user(db_session)
    token, session_id = _login(client, user, "127.0.0.1")

    with _notifications(client, token) as ws:
        pass

    assert _wait_until(
        lambda: _query_session(db_session, session_id).last_disconnected_at
        is not None
    )
    row = _query_session(db_session, session_id)
    old_created_at = utc_now() - timedelta(hours=8)
    row.created_at = old_created_at
    db_session.commit()
    disconnected_at = _query_session(db_session, session_id).last_disconnected_at
    assert disconnected_at is not None
    assert disconnected_at > old_created_at

    assert sync_sessions_with_connections(db_session, set()) == 0
    assert _query_session(db_session, session_id).is_active is True

    row = _query_session(db_session, session_id)
    row.last_disconnected_at = utc_now() - timedelta(seconds=181)
    db_session.commit()
    assert sync_sessions_with_connections(db_session, set()) == 1
    assert _query_session(db_session, session_id).is_active is False


def test_3_session_sync_is_session_granular_in_real_ws(db_session, client):
    """A 终端真实在线时，B 终端不能因同一 user_id 而保持活跃。"""
    from app.crud.login_session import sync_sessions_with_connections
    from app.utils.time import utc_now

    user = _create_user(db_session)
    token_a, session_id_a = _login(client, user, "127.0.0.1")
    token_b, session_id_b = _login(client, user, "192.168.1.20")

    row_b = _query_session(db_session, session_id_b)
    row_b.last_disconnected_at = utc_now() - timedelta(seconds=181)
    db_session.commit()

    with _notifications(client, token_a):
        from app.websocket.manager import manager

        assert manager.has_session_connection(user.id, session_id_a)
        online = manager.get_online_session_ids()

    assert online == {session_id_a}
    assert sync_sessions_with_connections(db_session, online) == 1
    assert _query_session(db_session, session_id_a).is_active is True
    assert _query_session(db_session, session_id_b).is_active is False

def test_4_logout_closes_real_websocket_for_target_session(db_session, client):
    """单终端登出必须关闭该终端真实 WS，并保留另一终端真实 WS。"""
    from app.websocket.manager import manager

    user = _create_user(db_session)
    token_a, session_id_a = _login(client, user, "127.0.0.1")
    token_b, session_id_b = _login(client, user, "192.168.1.20")

    with _notifications(client, token_a) as ws_a:
        assert json.loads(ws_a.receive_text())["type"] == "connected"
        with _notifications(client, token_b) as ws_b:
            response = client.post(
                "/api/sessions/logout",
                params={"session_id": session_id_a},
                headers={"Authorization": f"Bearer {token_a}"},
            )
            assert response.status_code == 200

            ws_a.close()
            with pytest.raises(Exception):
                ws_a.receive_text()

            assert manager.has_session_connection(user.id, session_id_b)
            assert manager.get_online_session_ids() == {session_id_b}

    assert not manager.has_session_connection(user.id, session_id_a)


def test_5_expired_session_rejects_real_websocket(db_session, client):
    """数据库会话过期后，即使 JWT 本身未过期也拒绝建立 WS。"""
    from app.core.security import create_access_token
    from app.crud.login_session import create_login_session

    user = _create_user(db_session)
    session = create_login_session(
        db_session, user.id, user.username, user.nickname, "127.0.0.1", "pc"
    )
    from app.utils.time import utc_now

    session.expires_at = utc_now() - timedelta(seconds=1)
    db_session.commit()
    token = create_access_token(
        {"sub": str(user.id), "session_id": session.session_id},
        expires_delta=timedelta(hours=1),
    )

    with pytest.raises(Exception):
        with _notifications(client, token):
            pass


def test_6_close_all_cleans_real_connections_and_handler_finally(db_session, client):
    """close_all 等待真实连接 handler 完成断开清理。"""
    from app.websocket.manager import manager

    user = _create_user(db_session)
    token, session_id = _login(client, user, "127.0.0.1")

    with _notifications(client, token) as ws:
        assert json.loads(ws.receive_text())["type"] == "connected"
        assert manager.has_session_connection(user.id, session_id)

        client.portal.call(manager.close_all)
        with pytest.raises(Exception):
            ws.receive_text()

    assert user.id not in manager.active_connections
    assert _query_session(db_session, session_id).last_disconnected_at is not None


def test_7_reconnect_within_grace_restores_session(db_session, client):
    """宽限期内使用同一 token 重连必须恢复会话并清除断开时间。"""
    from app.crud.login_session import sync_sessions_with_connections

    user = _create_user(db_session)
    token, session_id = _login(client, user, "127.0.0.1")

    with _notifications(client, token):
        pass

    assert _wait_until(
        lambda: _query_session(db_session, session_id).last_disconnected_at
        is not None
    )
    disconnected_at = _query_session(db_session, session_id).last_disconnected_at
    assert disconnected_at is not None

    with _notifications(client, token):
        row = _query_session(db_session, session_id)
        assert row.is_active is True
        assert row.last_disconnected_at is None
        assert sync_sessions_with_connections(db_session, {session_id}) == 0

