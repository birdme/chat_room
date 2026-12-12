"""API 层剩余分支与辅助函数测试。"""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.api import message as message_api
from app.api import private as private_api
from app.api import room as room_api
from app.api import sessions as sessions_api
from app.api import ws as ws_api
from app.crud import room as room_crud
from app.models.user import User


def _request(headers=None):
    return Request({"type": "http", "headers": headers or []})


class TestRoomApiBranches:
    def test_invitable_users_returns_empty_without_owned_rooms(
        self, db_session, user_factory
    ):
        user = user_factory("NoRooms")
        assert room_api.list_invitable_users(db_session, user) == []

    def test_create_room_error_mapping(self, monkeypatch, db_session, user_factory):
        user = user_factory("Alice")

        def broken(*args, **kwargs):
            raise room_api.RoomServiceError("boom", "ROOM_003")

        monkeypatch.setattr(room_api.RoomService, "create", broken)
        with pytest.raises(HTTPException) as exc:
            room_api.create_room_api(None, db_session, user)
        assert exc.value.status_code == 403

    def test_reject_and_remove_and_role_error_paths(
        self, client, user_factory, auth_headers
    ):
        owner = user_factory("Owner")
        member = user_factory("Member")
        outsider = user_factory("Outsider")
        owner_headers = auth_headers(owner)
        room = client.post(
            "/api/rooms", json={"name": "r"}, headers=owner_headers
        ).json()

        reject = client.post(
            "/api/rooms/invites/999999/reject", headers=auth_headers(outsider)
        )
        assert reject.status_code == 404

        remove_missing = client.delete(
            f"/api/rooms/{room['id']}/members/999999", headers=owner_headers
        )
        assert remove_missing.status_code in (200, 404)

        role_forbidden = client.put(
            f"/api/rooms/{room['id']}/members/{member.id}/role",
            json={"role": "admin"},
            headers=auth_headers(member),
        )
        assert role_forbidden.status_code == 403

    def test_remove_member_success(self, client, user_factory, auth_headers):
        owner = user_factory("Owner")
        member = user_factory("Member")
        owner_headers = auth_headers(owner)
        member_headers = auth_headers(member)
        room = client.post(
            "/api/rooms", json={"name": "r"}, headers=owner_headers
        ).json()
        client.post(f"/api/rooms/{room['id']}/join", headers=member_headers)
        removed = client.delete(
            f"/api/rooms/{room['id']}/members/{member.id}", headers=owner_headers
        )
        assert removed.status_code == 200


class TestMessageApiBranches:
    def test_download_missing_file_returns_404(self, monkeypatch):
        fake = SimpleNamespace(
            get_file_url=lambda *a, **k: {
                "exists": False,
                "file_path": "x",
                "original_name": "x.txt",
                "mime_type": "text/plain",
            }
        )
        monkeypatch.setattr(message_api, "FileService", fake)
        with pytest.raises(HTTPException) as exc:
            message_api.download_file(1, None, SimpleNamespace(id=1))
        assert exc.value.status_code == 404


class TestPrivateApiBranches:
    def test_non_participant_export(self, monkeypatch, db_session):
        chat = SimpleNamespace(id=1)
        monkeypatch.setattr(private_api, "get_private_chat_by_users", lambda *a: chat)
        monkeypatch.setattr(
            private_api, "is_private_chat_participant", lambda *a: False
        )
        with pytest.raises(HTTPException) as exc:
            private_api.export_private_messages(2, db_session, SimpleNamespace(id=1))
        assert exc.value.status_code == 403

    def test_export_missing_record_file(
        self, client, user_factory, auth_headers
    ):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        headers = auth_headers(alice)
        client.get(f"/api/private/{bob.id}", headers=headers)
        response = client.get(f"/api/private/{bob.id}/export", headers=headers)
        assert response.status_code == 404
        assert "暂无聊天记录" in response.json()["detail"]


class TestSessionsApiBranches:
    def test_active_list_latest_terminal_replacement(self, monkeypatch):
        old = SimpleNamespace(
            user_id=1, username="u", nickname="n", ip="1.1.1.1",
            terminal_type="pc", created_at=None,
        )
        new = SimpleNamespace(
            user_id=1, username="u", nickname="n", ip="1.1.1.1",
            terminal_type="pc", created_at=datetime(2026, 1, 1),
        )
        newer = SimpleNamespace(
            user_id=1, username="u", nickname="n", ip="1.1.1.1",
            terminal_type="pc", created_at=datetime(2026, 2, 1),
        )
        monkeypatch.setattr(
            sessions_api, "get_active_sessions", lambda db: [old, new, newer]
        )
        result = sessions_api.get_active_sessions_api(
            _request(), None, SimpleNamespace(id=1)
        )
        assert result[0]["terminal_count"] == 1
        assert result[0]["terminals"][0]["connected_at"] == "2026-02-01T00:00:00"

    def test_active_list_other_user_ip_masked(self, monkeypatch):
        row = SimpleNamespace(
            user_id=1, username="u", nickname="n", ip="8.8.8.8",
            terminal_type="pc", created_at=None,
        )
        monkeypatch.setattr(sessions_api, "get_active_sessions", lambda db: [row])
        result = sessions_api.get_active_sessions_api(
            _request(), None, SimpleNamespace(id=2)
        )
        assert result[0]["terminals"][0]["ip"] == "8.8.*.*"
        assert result[0]["terminals"][0]["connected_at"] is None

    def test_user_terminals_empty_and_latest_selection(self, monkeypatch):
        monkeypatch.setattr(sessions_api, "get_active_sessions_by_user", lambda db, uid: [])
        with pytest.raises(HTTPException) as exc:
            sessions_api.get_user_terminals_api(1, None, SimpleNamespace(id=1))
        assert exc.value.status_code == 404

        rows = [
            SimpleNamespace(user_id=1, username="u", nickname="n", ip="1.1.1.1",
                            terminal_type="pc", is_active=True, created_at=None),
            SimpleNamespace(user_id=1, username="u", nickname="n", ip="1.1.1.1",
                            terminal_type="pc", is_active=True,
                            created_at=datetime(2026, 1, 1)),
            SimpleNamespace(user_id=1, username="u", nickname="n", ip="1.1.1.1",
                            terminal_type="pc", is_active=True,
                            created_at=datetime(2026, 2, 1)),
        ]
        monkeypatch.setattr(
            sessions_api, "get_active_sessions_by_user", lambda db, uid: rows
        )
        result = sessions_api.get_user_terminals_api(1, None, SimpleNamespace(id=2))
        assert len(result) == 1
        assert result[0]["ip"] == "1.1.*.*"
        assert result[0]["connected_at"] == "2026-02-01T00:00:00"

    def test_logout_missing_token_session_id(self, client, user_factory, auth_headers):
        user = user_factory("Alice")
        response = client.post(
            "/api/sessions/logout",
            params={"session_id": "sid"},
            headers=auth_headers(user),
        )
        assert response.status_code == 401
        assert "缺少会话 ID" in response.json()["detail"]

    def test_logout_close_error_is_swallowed(
        self, client, user_factory, auth_headers
    ):
        from app.core.security import create_access_token
        from app.websocket.manager import manager

        class BadWS:
            async def close(self, code=1000, reason=""):
                raise RuntimeError("already closed")

        user = user_factory("Alice")
        token = create_access_token({"sub": str(user.id)})
        conn = {"ws": BadWS(), "conn_id": object(), "session_id": "x"}
        manager.active_connections[user.id] = [conn]
        try:
            response = client.post(
                "/api/sessions/logout",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response.status_code == 200
            assert user.id not in manager.active_connections
        finally:
            manager.active_connections.pop(user.id, None)


class TestNotificationConnectionBranch:
    def test_update_last_seen_failure_is_logged(self, monkeypatch, db_session):
        user = User(
            id=1, username="u", nickname="n", email="u@example.com",
            password_hash="x",
        )

        class FakeDB:
            def query(self, *args):
                return self

            def filter(self, *args):
                return self

            def first(self):
                return user

        class FakeWS:
            client = None
            def __init__(self):
                self.sent = []
                self.iterations = 0

            async def close(self, code=1000, reason=""):
                pass

            async def send_text(self, text):
                self.sent.append(text)

            async def receive_text(self):
                self.iterations += 1
                if self.iterations > 1:
                    raise RuntimeError("stop")
                return "{}"

        class FakeManager:
            async def connect(self, **kwargs):
                pass

            def disconnect(self, user_id, conn_id=None):
                return True

        calls = []

        async def fake_verify(token):
            return {"sub": "1", "session_id": "sid"}

        async def fake_handle(raw, user_id, scope, db):
            calls.append(raw)

        def broken_update(db, sid):
            raise RuntimeError("db down")

        monkeypatch.setattr(ws_api, "verify_token", fake_verify)
        monkeypatch.setattr(ws_api, "manager", FakeManager())
        monkeypatch.setattr(ws_api, "handle_message", fake_handle)
        monkeypatch.setattr(ws_api, "_validate_ws_session", lambda *a: True)
        monkeypatch.setattr(ws_api, "update_session_last_seen", broken_update)
        monkeypatch.setattr(ws_api, "_set_session_offline_if_no_ws", lambda *a: None)
        ws = FakeWS()
        asyncio.run(ws_api._handle_notification_connection(ws, FakeDB(), "token"))
        assert calls == ["{}"]
        assert json.loads(ws.sent[0])["type"] == "connected"


class TestSchemaAndHandlerBranches:
    def test_user_login_validator_lines(self):
        from app.schemas.user import UserLogin

        model = UserLogin.model_construct(email="a@example.com", username="b")
        with pytest.raises(ValueError):
            model.check_identifier()
        model = UserLogin.model_construct(email="a@example.com", username="a@example.com")
        assert model.check_identifier() is model

    def test_password_missing_lowercase_message(self):
        from app.utils import validators

        ok, message, _ = validators.check_password_strength("ABCDE1")
        assert ok is False
        assert "lowercase" in message

    def test_message_edit_history_bad_json(self):
        from app.models.message import Message

        message = Message(edit_history="bad-json")
        assert message.get_edit_history_list() == []

    def test_handler_delete_and_pin_false(self, monkeypatch, db_session, user_factory):
        from app.websocket import handlers

        user = user_factory("Alice")
        sent = []

        class FakeManager:
            async def send_personal_message(self, message, user_id):
                sent.append(message)

        monkeypatch.setattr(handlers, "manager", FakeManager())
        monkeypatch.setattr(
            handlers.MessageService, "delete_message", lambda *a: False
        )
        monkeypatch.setattr(
            handlers.MessageService, "pin_message", lambda *a: False
        )
        scope = {"user_id": user.id, "room_id": 1, "nickname": "n"}
        asyncio.run(handlers._handle_delete_message(
            {"message_id": 1}, user.id, scope, db_session
        ))
        asyncio.run(handlers._handle_pin_message(
            {"message_id": 1, "room_id": 1}, user.id, scope, db_session
        ))
        assert [m["message"] for m in sent] == ["消息不存在", "消息不存在"]

    def test_cleanup_unparsed_and_two_user_private(self, monkeypatch, tmp_path):
        from app.services import cleanup_service

        monkeypatch.setattr(cleanup_service, "MESSAGES_DIR", str(tmp_path))
        monkeypatch.setattr(cleanup_service.CleanupService, "get_message_files",
                            lambda: [str(tmp_path / "bad-name.txt")])
        assert cleanup_service.CleanupService.analyze_files() == []

        calls = []
        monkeypatch.setattr(
            cleanup_service.ChatRecordService, "delete_private_file",
            lambda a, b: calls.append((a, b)) or True,
        )
        monkeypatch.setattr(cleanup_service, "_notify_user", lambda **k: None)
        result = cleanup_service.CleanupService.cleanup_expired([{
            "expired": True, "chat_type": "private", "chat_id": 7,
            "user_ids": [3, 4], "file_path": "private_3-4.json",
        }])
        assert result == ["private_3-4.json"]
        assert calls == [(3, 4)]

    def test_cleanup_loop_logs_errors(self, monkeypatch):
        from app.services import cleanup_service

        calls = []

        def broken():
            raise RuntimeError("boom")

        async def fake_sleep(_):
            calls.append(1)
            if len(calls) >= 2:
                raise asyncio.CancelledError()

        monkeypatch.setattr(cleanup_service.CleanupService, "run_cleanup_check", broken)
        monkeypatch.setattr(cleanup_service.asyncio, "sleep", fake_sleep)
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(cleanup_service.CleanupService.run_cleanup_loop())
        assert len(calls) == 2
