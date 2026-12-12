"""最后一批未覆盖分支：应用启动同步、鉴权更新、搜索/置顶服务、文件工具、管理器细节。"""
import asyncio
import json
from types import SimpleNamespace

import pytest

from app import _session_sync_loop
from app.core.security import hash_password
from app.crud import room as room_crud
from app.models.attachment import Attachment
from app.models.message import Message
from app.models.user import User
from app.services.message_service import MessageService, MessageServiceError
from app.services import auth_service, message_service
from app.utils import file_utils, validators
from app.websocket.manager import ConnectionManager


class WS:
    def __init__(self, fail_close=False):
        self.sent = []
        self.closed = []
        self.fail_close = fail_close

    async def accept(self):
        pass

    async def send_text(self, text):
        self.sent.append(json.loads(text))

    async def close(self, code=1000, reason=""):
        self.closed.append((code, reason))
        if self.fail_close:
            raise RuntimeError("close failed")


async def _connect(manager, user_id, room_id=None, **kwargs):
    ws = kwargs.pop("ws", None) or WS()
    await manager.connect(ws, user_id, room_id=room_id, **kwargs)
    return ws


class TestSessionSyncLoop:
    def test_success_and_failure_paths(self, monkeypatch):
        calls = {"sync": 0, "close": 0}

        class FakeDB:
            def close(self):
                calls["close"] += 1

        monkeypatch.setattr("app.SessionLocal", lambda: FakeDB())

        def sync(db, ids):
            calls["sync"] += 1
            if calls["sync"] == 1:
                return 3
            raise RuntimeError("db down")

        monkeypatch.setattr("app.sync_sessions_with_connections", sync)

        async def fake_sleep(_):
            if calls["sync"] >= 2:
                raise asyncio.CancelledError()

        monkeypatch.setattr("app.asyncio.sleep", fake_sleep)
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(_session_sync_loop())
        assert calls["sync"] == 2
        assert calls["close"] == 2


class TestAuthApiEdge:
    def test_update_me_user_disappeared(self, monkeypatch):
        from fastapi import HTTPException
        from app.api import auth as auth_api
        from app.schemas.user import UserUpdate

        monkeypatch.setattr(auth_api.AuthService, "update_profile", lambda *a: None)
        with pytest.raises(HTTPException) as exc:
            auth_api.update_me(UserUpdate(), None, SimpleNamespace(id=1))
        assert exc.value.status_code == 404

    def test_refresh_invalid_session(self, monkeypatch, db_session, user_factory):
        user = user_factory("Alice")
        monkeypatch.setattr(auth_service, "renew_login_session", lambda *a: None)
        result = auth_service.AuthService.refresh_token(db_session, user, "missing")
        assert result.success is False
        assert result.user is user

    def test_login_returns_inactive_user(self, monkeypatch, db_session, user_factory):
        from app.schemas.user import UserLogin

        user = user_factory("Inactive", is_active=False)
        monkeypatch.setattr(auth_service, "authenticate_user", lambda *a, **k: user)
        result = auth_service.AuthService.login(
            db_session, UserLogin(email=user.email, password="password123")
        )
        assert result.success is False
        assert result.message == "账号已被禁用"


class TestRoomRemoveApiError:
    def test_remove_member_service_error(self, monkeypatch):
        from fastapi import HTTPException
        from app.api import room as room_api
        from app.services.room_service import RoomServiceError

        def broken(*args, **kwargs):
            raise RoomServiceError("无权移除成员", "ROOM_003")

        monkeypatch.setattr(room_api.RoomService, "remove_member", broken)
        with pytest.raises(HTTPException) as exc:
            room_api.remove_room_member(1, 2, None, SimpleNamespace(id=1))
        assert exc.value.status_code == 403


class TestLogoutUnknownOwnSession:
    def test_unknown_session_id(self, monkeypatch, db_session, user_factory):
        from fastapi import HTTPException
        from starlette.requests import Request
        from app.api import sessions as sessions_api
        from app.core.security import create_access_token

        user = user_factory("Alice")
        token = create_access_token({"sub": str(user.id), "session_id": "unknown"})
        request = Request({
            "type": "http",
            "headers": [(b"authorization", f"Bearer {token}".encode())],
        })
        monkeypatch.setattr(
            sessions_api, "get_session_by_session_id",
            lambda db, sid: SimpleNamespace(user_id=user.id + 1),
        )
        with pytest.raises(HTTPException) as exc:
            asyncio.run(sessions_api.logout(request, db_session, user, "unknown"))
        assert exc.value.status_code == 401
        assert "会话不存在" in exc.value.detail


class TestMessageSearchAndPin:
    def _room(self, db_session, owner):
        return room_crud.create_room(db_session, "r", "", owner.id)

    def test_search_errors(self, db_session, user_factory, monkeypatch):
        owner = user_factory("Owner")
        outsider = user_factory("Outsider")
        with pytest.raises(MessageServiceError) as err:
            MessageService.search(db_session, 999999, owner)
        assert err.value.error_code == "MSG_001"

        room = self._room(db_session, owner)
        with pytest.raises(MessageServiceError) as err:
            MessageService.search(db_session, room.id, outsider)
        assert err.value.error_code == "MSG_002"

    def test_search_success(self, db_session, user_factory):
        owner = user_factory("Owner")
        room = self._room(db_session, owner)
        msg = Message(
            room_id=room.id, sender_id=owner.id, content="hello",
            msg_type="text",
        )
        db_session.add(msg)
        db_session.commit()
        results, total = MessageService.search(
            db_session, room.id, owner, keyword="hello"
        )
        assert total == 1
        assert results[0].content == "hello"

    def test_pin_room_missing(self, db_session, user_factory, monkeypatch):
        owner = user_factory("Owner")
        room = self._room(db_session, owner)
        msg = Message(
            room_id=room.id, sender_id=owner.id, content="x", msg_type="text"
        )
        db_session.add(msg)
        db_session.commit()
        monkeypatch.setattr(message_service, "get_room", lambda db, rid: None)
        with pytest.raises(MessageServiceError) as err:
            MessageService.pin_message(db_session, msg.id, owner)
        assert err.value.error_code == "MSG_001"


class TestMessageToResponseBranches:
    def test_sender_resolution_and_dt_conversion(self):
        sender = SimpleNamespace(
            nickname=None, username="u", avatar="", id=1
        )
        msg = SimpleNamespace(
            id=1,
            room_id=2,
            private_chat_id=None,
            sender_id=1,
            sender=sender,
            msg_type=None,
            content=None,
            reply_to=None,
            is_pinned=False,
            attachments=[],
            created_at="already",
            updated_at=None,
        )
        resp = MessageService._to_response(msg)
        assert resp.sender_name == "u"
        assert resp.msg_type == "text"
        assert resp.content == ""
        assert resp.created_at == "already"
        assert resp.updated_at == ""

    def test_attachment_branch_and_sender_avatar(self):
        from datetime import datetime

        sender = SimpleNamespace(
            nickname="Nick", username="u", avatar="a.png", id=1
        )
        att = SimpleNamespace(
            id=1, message_id=1, filename="f", original_name="o",
            file_size=1, mime_type="text/plain",
            created_at=datetime(2026, 1, 1),
        )
        msg = SimpleNamespace(
            id=1, room_id=None, private_chat_id=1, sender_id=1, sender=None,
            msg_type="file", content="c", reply_to=5, is_pinned=True,
            attachments=[att], created_at=datetime(2026, 1, 2),
            updated_at=datetime(2026, 1, 3),
        )
        resp = MessageService._to_response(msg, sender)
        assert resp.sender_name == "Nick"
        assert resp.sender_avatar == "a.png"
        assert resp.attachments[0].created_at == "2026-01-01T00:00:00"


class TestFileUtilsMore:
    def test_read_by_time_and_count_missing(self, tmp_path):
        target = tmp_path / "t.jsonl"
        target.write_text(
            '{"ts": 100}\n{"ts": 2000000000000}\n', encoding="utf-8"
        )
        rows = file_utils.read_messages_by_time(str(target))
        assert len(rows) == 2
        rows = file_utils.read_messages_by_time(
            str(target), start_time=150, end_time=2100000000
        )
        assert len(rows) == 1
        assert file_utils.count_message_lines(str(tmp_path / "missing")) == 0
        assert file_utils.get_file_size_mb(str(tmp_path / "missing")) == 0.0
        assert file_utils.delete_message_file(str(tmp_path / "missing")) is False
        assert file_utils.file_exists(str(target)) is True

    def test_list_message_files_missing_and_filter(self, tmp_path):
        assert list(file_utils.list_message_files(str(tmp_path / "nope"))) == []
        (tmp_path / "a.json").write_text("{}", encoding="utf-8")
        (tmp_path / "b.jsonl").write_text("{}", encoding="utf-8")
        files = list(file_utils.list_message_files(str(tmp_path)))
        assert len(files) == 1 and files[0].endswith("a.json")

    def test_check_disk_space_exception_returns_true(self, monkeypatch):
        import shutil

        def boom(_):
            raise RuntimeError("disk")

        monkeypatch.setattr(shutil, "disk_usage", boom)
        assert file_utils.check_disk_space() is True

    def test_bad_json_at_eof_no_newline(self, tmp_path):
        target = tmp_path / "bad.jsonl"
        target.write_text("not-json", encoding="utf-8")
        assert file_utils.read_messages_reverse(str(target)) == []


class TestValidatorRoomName:
    def test_room_name_boundaries(self):
        assert validators.validate_room_name("")[0] is False
        assert validators.validate_room_name("x" * 101)[0] is False
        assert validators.validate_room_name("ok") == (True, "OK")

        class Weird:
            def __bool__(self):
                return True

            def strip(self):
                return "x"

            def __len__(self):
                return 0

        assert validators.validate_room_name(Weird())[0] is False


class TestUserLoginEmailMissing:
    def test_email_none(self):
        from app.schemas.user import UserLogin

        model = UserLogin.model_construct(email=None, username=None)
        with pytest.raises(ValueError):
            model.check_identifier()


class TestFileServicePathExists:
    def test_get_file_path(self, tmp_path, monkeypatch):
        from app.core.config import settings
        from app.services.file_service import FileService

        monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
        (tmp_path / "a.txt").write_text("x", encoding="utf-8")
        assert FileService.get_file_path(SimpleNamespace(file_path=None)) is None
        assert FileService.get_file_path(SimpleNamespace(file_path="a.txt")) == str(
            tmp_path / "a.txt"
        )
        assert FileService.get_file_path(SimpleNamespace(file_path="missing")) is None


class TestMessageAttachmentSerialization:
    def test_send_message_with_attachments(self, db_session, user_factory):
        from app.models.attachment import Attachment
        from app.schemas.message import MessageCreate

        owner = user_factory("Owner")
        room = room_crud.create_room(db_session, "r", "", owner.id)
        msg = Message(
            room_id=room.id, sender_id=owner.id, content="file", msg_type="file"
        )
        db_session.add(msg)
        db_session.commit()
        att = Attachment(
            message_id=msg.id, filename="f.txt", original_name="o.txt",
            file_path="f.txt", file_size=3, mime_type="text/plain",
        )
        db_session.add(att)
        db_session.commit()
        db_session.refresh(msg)
        resp = MessageService._to_response(msg, owner)
        assert resp.attachments[0].filename == "f.txt"

    def test_search_inactive_room(self, db_session, user_factory):
        owner = user_factory("Owner")
        room = room_crud.create_room(db_session, "r", "", owner.id)
        room_crud.update_room(db_session, room.id, is_active=False)
        with pytest.raises(MessageServiceError) as err:
            MessageService.search(db_session, room.id, owner)
        assert err.value.error_code == "MSG_001"

    def test_send_message_serializes_attachments(
        self, db_session, user_factory, monkeypatch
    ):
        from app.models.attachment import Attachment
        from app.schemas.message import MessageCreate

        owner = user_factory("Owner")
        room = room_crud.create_room(db_session, "r", "", owner.id)

        def fake_create(db, **kwargs):
            msg = Message(
                room_id=kwargs.get("room_id"),
                private_chat_id=kwargs.get("private_chat_id"),
                sender_id=kwargs["sender_id"],
                msg_type="file",
                content="file",
            )
            db.add(msg)
            db.commit()
            att = Attachment(
                message_id=msg.id, filename="f.txt", original_name="o.txt",
                file_path="f.txt", file_size=3, mime_type="text/plain",
            )
            db.add(att)
            db.commit()
            db.refresh(msg)
            return msg

        monkeypatch.setattr(message_service, "create_message", fake_create)
        resp = MessageService.send_message(
            db_session,
            MessageCreate(room_id=room.id, msg_type="file", content="file"),
            owner,
        )
        assert resp.attachments[0].filename == "f.txt"


class TestManagerMore:
    def test_heartbeat_missing_conn_and_nickname_fallback(self):
        manager = ConnectionManager()
        manager._pong_timeout = 1

        async def run():
            ws = WS()
            await _connect(manager, 1, room_id=5, ws=ws)
            manager.active_connections[1][0]["last_pong"] = 0
            manager.active_connections[2] = [
                {"conn_id": 999, "last_pong": 0, "room_id": None}
            ]
            manager.active_connections[3] = [
                {"conn_id": 1000, "last_pong": 0, "room_id": None}
            ]
            original = manager.disconnect

            def disconnect(uid, conn_id=None, **kwargs):
                if uid == 2:
                    return False
                if uid == 3:
                    return False
                return original(uid, conn_id=conn_id, **kwargs)

            manager.disconnect = disconnect
            await manager._check_heartbeats_once()
            assert ws.closed[-1][0] == 1001

        asyncio.run(run())

    def test_heartbeat_target_disappears(self):
        manager = ConnectionManager()
        manager._pong_timeout = 1

        class VanishingDict(dict):
            def get(self, key, default=None):
                if key == 7:
                    return []
                return super().get(key, default)

        async def run():
            manager.active_connections = VanishingDict(
                {7: [{"conn_id": 1, "last_pong": 0, "room_id": None}]}
            )
            await manager._check_heartbeats_once()

        asyncio.run(run())

    def test_heartbeat_loop_skips_empty_connections(self, monkeypatch):
        manager = ConnectionManager()
        manager._heartbeat_interval = 0.001
        called = []

        async def check():
            called.append(True)

        monkeypatch.setattr(manager, "_check_heartbeats_once", check)

        async def run():
            task = asyncio.create_task(manager._heartbeat_loop())
            await asyncio.sleep(0.01)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

        asyncio.run(run())
        assert called == []

    def test_close_all_rechecks_heartbeat_after_close(self):
        manager = ConnectionManager()

        class RearmingWS(WS):
            async def close(self, code=1000, reason=""):
                await super().close(code, reason)
                manager._heartbeat_task = asyncio.create_task(asyncio.sleep(10))

        async def run():
            ws = RearmingWS()
            await manager.connect(ws, 1)
            await manager.close_all()
            assert manager.active_connections == {}

        asyncio.run(run())

    def test_close_all_second_heartbeat_cleanup_branch(self):
        manager = ConnectionManager()

        class DoneTask:
            def done(self):
                return False

            def cancel(self):
                pass

            def __await__(self):
                if False:
                    yield

        async def run():
            await _connect(manager, 1)
            manager._heartbeat_task = DoneTask()
            await manager.close_all()

        asyncio.run(run())


class TestFileLockRetryBranches:
    def test_stale_close_failure_and_sleep_retry(self, monkeypatch):
        from app.utils import file_lock

        class FakeTime:
            def time(self):
                return 0.0

            def sleep(self, _):
                raise RuntimeError("retry")

        monkeypatch.setattr(file_lock, "time", FakeTime())

        def broken_open(*args, **kwargs):
            raise OSError("busy")

        def broken_close(_):
            raise OSError("close")

        monkeypatch.setattr(file_lock.os, "open", broken_open)
        monkeypatch.setattr(file_lock.os, "close", broken_close)
        lock = file_lock.FileLock("x.lock", timeout=10, interval=0)
        lock._fd = 7
        with pytest.raises(RuntimeError):
            lock.acquire()
        assert lock._fd is None


class TestHandlersPong:
    def test_pong_updates_connection(self, monkeypatch):
        from app.websocket import handlers

        updated = []
        monkeypatch.setattr(
            handlers.manager, "update_pong",
            lambda uid, conn_id=None: updated.append((uid, conn_id)),
        )
        asyncio.run(handlers._handle_pong({}, 1, {"conn_id": 9}, None))
        assert updated == [(1, 9)]
