"""WebSocket 认证、路由薄层与会话校验测试。"""
import asyncio
import json
from datetime import timedelta

import pytest
from fastapi import WebSocketDisconnect
from jose import jwt

from app.api import ws
from app.core.config import settings
from app.core.security import create_access_token
from app.crud.private_chat import create_private_chat
from app.crud.room import add_member_to_room, create_room
from app.utils.time import utc_now


class FakeClient:
    host = "127.0.0.1"


class FakeWebSocket:
    def __init__(self, incoming=None, error=None):
        self.incoming = list(incoming or [])
        self.error = error
        self.sent = []
        self.close_args = []
        self.accepted = False
        self.client = FakeClient()

    async def accept(self):
        self.accepted = True

    async def send_text(self, text):
        self.sent.append(text)

    async def close(self, code=1000, reason=""):
        self.close_args.append((code, reason))

    async def receive_text(self):
        if self.incoming:
            value = self.incoming.pop(0)
            if isinstance(value, Exception):
                raise value
            return value
        if self.error is not None:
            raise self.error
        raise WebSocketDisconnect()


class FakeManager:
    def __init__(self):
        self.connections = []
        self.disconnects = []
        self.old_room = None
        self.session_has = False

    async def connect(self, websocket, **kwargs):
        websocket.accepted = True
        self.connections.append({"websocket": websocket, **kwargs})

    def disconnect(self, user_id, **kwargs):
        self.disconnects.append((user_id, kwargs))

    def has_session_connection(self, user_id, session_id):
        return self.session_has

    def get_room_connections(self, room_id):
        return 3

    def get_user_room(self, user_id):
        return self.old_room


@pytest.fixture
def ws_manager(monkeypatch):
    manager = FakeManager()
    monkeypatch.setattr(ws, "manager", manager)
    return manager


def _token(user, **extra):
    return create_access_token({"sub": str(user.id), **extra})


async def _validate(*args):
    result = ws._validate_ws_session(*args)
    await asyncio.sleep(0)
    return result


class TestTokenAndSessionValidation:
    def test_verify_token(self, user_factory):
        user = user_factory("Alice")
        assert asyncio.run(ws.verify_token("")) is None
        assert asyncio.run(ws.verify_token("bad-token")) is None
        assert asyncio.run(ws.verify_token(_token(user)))["sub"] == str(user.id)

    def test_validate_session_rejects_mismatched_token(self, db_session, user_factory):
        alice = user_factory("Alice")
        websocket = FakeWebSocket()

        result = asyncio.run(_validate(
            db_session, websocket, "missing", {"sub": str(alice.id + 99)}, alice.id
        ))
        assert result is False
        assert websocket.close_args[-1][0] == 4001

    def test_validate_session_missing_inactive_expired(
        self, db_session, user_factory
    ):
        from app.crud.login_session import create_login_session

        alice = user_factory("Alice")
        websocket = FakeWebSocket()
        payload = {"sub": str(alice.id)}

        assert asyncio.run(_validate(
            db_session, websocket, "missing", payload, alice.id
        )) is False

        session = create_login_session(
            db_session, alice.id, alice.username, alice.nickname, "127.0.0.1", "pc"
        )
        session.is_active = False
        db_session.commit()
        assert asyncio.run(_validate(
            db_session, websocket, session.session_id, payload, alice.id
        )) is False

        session.is_active = True
        session.expires_at = utc_now() - timedelta(seconds=1)
        db_session.commit()
        assert asyncio.run(_validate(
            db_session, websocket, session.session_id, payload, alice.id
        )) is False

    def test_validate_session_update_failure_and_success(
        self, db_session, user_factory, monkeypatch
    ):
        from app.crud.login_session import create_login_session

        alice = user_factory("Alice")
        websocket = FakeWebSocket()
        payload = {"sub": str(alice.id)}
        session = create_login_session(
            db_session, alice.id, alice.username, alice.nickname, "127.0.0.1", "pc"
        )

        monkeypatch.setattr(ws, "update_session_active", lambda *a, **k: False)
        assert asyncio.run(_validate(
            db_session, websocket, session.session_id, payload, alice.id
        )) is False

        monkeypatch.setattr(ws, "update_session_active", lambda *a, **k: True)
        assert asyncio.run(_validate(
            db_session, websocket, session.session_id, payload, alice.id
        )) is True

    def test_token_user_id_invalid(self):
        websocket = FakeWebSocket()
        assert asyncio.run(_validate(
            None, websocket, "s", {"sub": "abc"}, 1
        )) is False


class TestNotificationConnection:
    def test_auth_rejections(self, db_session, user_factory):
        user = user_factory("Alice")
        cases = [
            ("bad-token", 4001, "无效的 Token"),
            (create_access_token({"foo": "bar"}), 4001, "Token 中缺少用户信息"),
            (create_access_token({"sub": "abc"}), 4001, "Token 中用户信息格式错误"),
            (create_access_token({"sub": "999999"}), 4001, "用户不存在"),
        ]
        for token, code, reason in cases:
            websocket = FakeWebSocket()
            asyncio.run(ws._handle_notification_connection(websocket, db_session, token))
            assert websocket.close_args[-1] == (code, reason)

    def test_valid_connection_loop_and_disconnect(
        self, db_session, user_factory, ws_manager, monkeypatch
    ):
        from app.crud.login_session import create_login_session

        user = user_factory("Alice")
        session = create_login_session(
            db_session, user.id, user.username, user.nickname, "127.0.0.1", "pc"
        )
        token = _token(user, session_id=session.session_id)
        websocket = FakeWebSocket(incoming=["{}"])
        handled = []
        last_seen = []

        async def handle_message(raw, user_id, scope, db):
            handled.append((raw, user_id, scope))

        monkeypatch.setattr(ws, "handle_message", handle_message)
        monkeypatch.setattr(ws, "update_session_last_seen", lambda db, sid: last_seen.append(sid))

        asyncio.run(ws._handle_notification_connection(websocket, db_session, token))
        welcome = json.loads(websocket.sent[0])
        assert welcome["type"] == "connected"
        assert welcome["channel"] == "notifications"
        assert welcome["conn_id"] == id(websocket)
        assert handled[0][0] == "{}"
        assert last_seen == [session.session_id]
        assert ws_manager.disconnects

    def test_last_seen_failure_is_logged(
        self, db_session, user_factory, ws_manager, monkeypatch
    ):
        user = user_factory("Alice")
        token = _token(user)
        websocket = FakeWebSocket(incoming=["{}"])
        monkeypatch.setattr(ws, "update_session_last_seen", lambda *a: None)

        asyncio.run(ws._handle_notification_connection(websocket, db_session, token))
        assert ws_manager.connections

    def test_session_validation_exception_and_invalid(
        self, db_session, user_factory, ws_manager, monkeypatch
    ):
        user = user_factory("Alice")
        token = _token(user, session_id="sid")
        monkeypatch.setattr(ws, "_validate_ws_session", lambda *a: False)
        websocket = FakeWebSocket()
        asyncio.run(ws._handle_notification_connection(websocket, db_session, token))
        assert ws_manager.connections == []

        def boom(*args):
            raise RuntimeError("boom")

        websocket = FakeWebSocket()
        monkeypatch.setattr(ws, "_validate_ws_session", boom)
        asyncio.run(ws._handle_notification_connection(websocket, db_session, token))
        assert websocket.close_args[-1][0] == 4001

    def test_generic_error_and_offline_hook(
        self, db_session, user_factory, ws_manager, monkeypatch
    ):
        user = user_factory("Alice")
        token = _token(user)
        websocket = FakeWebSocket(error=RuntimeError("boom"))
        monkeypatch.setattr(ws, "_set_session_offline_if_no_ws", lambda *a: None)
        asyncio.run(ws._handle_notification_connection(websocket, db_session, token))
        assert ws_manager.disconnects


class TestRoomConnection:
    def test_auth_rejections(self, db_session, user_factory):
        user = user_factory("Alice")
        cases = [
            "bad-token",
            create_access_token({"foo": "bar"}),
            create_access_token({"sub": "abc"}),
            create_access_token({"sub": "999999"}),
        ]
        for token in cases:
            websocket = FakeWebSocket()
            asyncio.run(ws._handle_ws_connection(websocket, db_session, token, room_id=1))
            assert websocket.close_args[-1][0] == 4001

    def test_room_and_private_rejections(
        self, db_session, user_factory, ws_manager
    ):
        owner = user_factory("Owner")
        outsider = user_factory("Outsider")
        room = create_room(db_session, "room", "", owner.id)
        chat = create_private_chat(db_session, owner.id, outsider.id)
        created = create_private_chat(db_session, owner.id, user_factory("Third").id)

        token = _token(outsider)
        websocket = FakeWebSocket()
        asyncio.run(ws._handle_ws_connection(websocket, db_session, token, room_id=999999))
        assert websocket.close_args[-1] == (4004, "房间不存在")

        websocket = FakeWebSocket()
        asyncio.run(ws._handle_ws_connection(websocket, db_session, token, room_id=room.id))
        assert websocket.close_args[-1] == (4003, "你不是房间成员")

        websocket = FakeWebSocket()
        asyncio.run(ws._handle_ws_connection(websocket, db_session, token, private_chat_id=999999))
        assert websocket.close_args[-1] == (4004, "私聊会话不存在")

        websocket = FakeWebSocket()
        asyncio.run(ws._handle_ws_connection(websocket, db_session, token, private_chat_id=created.id))
        assert websocket.close_args[-1] == (4003, "你不是该私聊的参与者")

    def test_room_move_and_loop(
        self, db_session, user_factory, ws_manager, monkeypatch
    ):
        owner = user_factory("Owner")
        room = create_room(db_session, "room", "", owner.id)
        ws_manager.old_room = room.id + 1
        websocket = FakeWebSocket(incoming=["{}"])
        handled = []

        async def handle_message(raw, user_id, scope, db):
            handled.append(scope)

        monkeypatch.setattr(ws, "handle_message", handle_message)
        asyncio.run(ws._handle_ws_connection(
            websocket, db_session, _token(owner), room_id=room.id
        ))
        welcome = json.loads(websocket.sent[0])
        assert welcome["room_id"] == room.id
        assert welcome["online_count"] == 3
        assert handled[0]["conn_id"] == id(websocket)
        assert ws_manager.disconnects[0][1] == {"room_id": room.id + 1}

    def test_private_connect(self, db_session, user_factory, ws_manager, monkeypatch):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        chat = create_private_chat(db_session, alice.id, bob.id)
        websocket = FakeWebSocket()
        monkeypatch.setattr(ws, "handle_message", lambda *a: asyncio.sleep(0))

        asyncio.run(ws._handle_ws_connection(
            websocket, db_session, _token(alice), private_chat_id=chat.id
        ))
        welcome = json.loads(websocket.sent[0])
        assert welcome["private_chat_id"] == chat.id

    def test_session_validation_exception(
        self, db_session, user_factory, ws_manager, monkeypatch
    ):
        user = user_factory("Alice")
        websocket = FakeWebSocket()

        def boom(*args):
            raise RuntimeError("boom")

        monkeypatch.setattr(ws, "_validate_ws_session", boom)
        asyncio.run(ws._handle_ws_connection(
            websocket, db_session, _token(user, session_id="sid")
        ))
        assert websocket.close_args[-1][0] == 4001

    def test_session_validation_false_returns(
        self, db_session, user_factory, ws_manager, monkeypatch
    ):
        user = user_factory("Alice")
        websocket = FakeWebSocket()
        monkeypatch.setattr(ws, "_validate_ws_session", lambda *a: False)
        asyncio.run(ws._handle_ws_connection(
            websocket, db_session, _token(user, session_id="sid")
        ))
        assert ws_manager.connections == []

    def test_generic_receive_error(
        self, db_session, user_factory, ws_manager, monkeypatch
    ):
        user = user_factory("Alice")
        websocket = FakeWebSocket(error=RuntimeError("boom"))
        monkeypatch.setattr(ws, "_set_session_offline_if_no_ws", lambda *a: None)
        asyncio.run(ws._handle_ws_connection(websocket, db_session, _token(user)))
        assert ws_manager.disconnects


class TestSessionOfflineHelpers:
    def test_set_offline_skip_and_success(self, db_session, user_factory, ws_manager, monkeypatch):
        import app.api.ws as ws_module

        user = user_factory("Alice")
        ws_module._set_session_offline_if_no_ws(db_session, None, user.id)
        ws_module._set_session_offline_if_no_ws(db_session, "sid", user.id)

        ws_manager.session_has = False
        called = []
        monkeypatch.setattr(ws, "mark_session_disconnected",
                            lambda db, sid: called.append(sid) or True)
        ws_module._set_session_offline_if_no_ws(db_session, "sid", user.id)
        assert called == ["sid"]

        def fail(*args):
            raise RuntimeError("boom")

        monkeypatch.setattr(ws, "mark_session_disconnected", fail)
        ws_module._set_session_offline_if_no_ws(db_session, "sid", user.id)

    def test_route_wrappers(self, db_session, user_factory, monkeypatch):
        calls = []

        async def fake_connection(websocket, **kwargs):
            calls.append(("ws", kwargs))

        async def fake_notification(websocket, **kwargs):
            calls.append(("notification", kwargs))

        monkeypatch.setattr(ws, "_handle_ws_connection", fake_connection)
        monkeypatch.setattr(ws, "_handle_notification_connection", fake_notification)
        websocket = FakeWebSocket()
        asyncio.run(ws.websocket_room_endpoint(websocket, 1, "t", db_session))
        asyncio.run(ws.websocket_endpoint_legacy(websocket, 2, "t", db_session))
        asyncio.run(ws.websocket_private_endpoint(websocket, 3, "t", db_session))
        asyncio.run(ws.websocket_notifications_endpoint(websocket, "t", db_session))
        assert [c[1]["room_id"] for c in calls[:2]] == [1, 2]
        assert calls[2][1]["private_chat_id"] == 3
        assert calls[3][0] == "notification"
