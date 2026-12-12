"""通知服务、聊天记录清理、心跳监控与文件锁测试。"""
import asyncio
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

from app.crud.private_chat import create_private_chat
from app.crud.room import add_member_to_room, create_room
from app.models.message import Message
from app.services import cleanup_service, notification_service
from app.services.chat_record_service import ChatRecordService
from app.services.cleanup_service import CleanupService
from app.utils.file_lock import FileLock, lock_file
from app.websocket import heartbeat as heartbeat_module


class NotificationManager:
    def __init__(self):
        self.calls = []

    async def send_notification(self, message, user_ids):
        self.calls.append((message, list(user_ids)))


@pytest.fixture
def notification_manager(monkeypatch):
    manager = NotificationManager()
    manager_module = sys.modules["app.websocket.manager"]
    monkeypatch.setattr(manager_module, "manager", manager)
    return manager


class TestNotificationService:
    def test_room_notification_excludes_sender(
        self, db_session, user_factory, notification_manager
    ):
        owner = user_factory("Owner")
        member = user_factory("Member")
        room = create_room(db_session, "room", "", owner.id)
        add_member_to_room(db_session, room.id, member.id)

        asyncio.run(notification_service.send_message_notification(
            {"id": 1}, room_id=room.id, sender_id=owner.id,
        ))
        assert notification_manager.calls[-1][1] == [member.id]
        assert notification_manager.calls[-1][0]["type"] == "new_message_notification"

    def test_private_notification_excludes_sender(
        self, db_session, user_factory, notification_manager
    ):
        alice = user_factory("Alice")
        bob = user_factory("Bob")
        chat = create_private_chat(db_session, alice.id, bob.id)

        asyncio.run(notification_service.send_message_notification(
            {"id": 2}, private_chat_id=chat.id, sender_id=alice.id,
        ))
        assert notification_manager.calls[-1][1] == [bob.id]

    def test_no_targets_or_missing_chat_is_noop(self, notification_manager):
        asyncio.run(notification_service.send_message_notification({"id": 3}))
        asyncio.run(notification_service.send_message_notification(
            {"id": 4}, private_chat_id=999999, sender_id=1,
        ))
        asyncio.run(notification_service.send_message_notification(
            {"id": 5}, room_id=999999, sender_id=1,
        ))
        assert notification_manager.calls == []


class TestCleanupHelpers:
    def test_parse_file_name(self):
        assert cleanup_service._parse_file_name("room_12.json") == ("room", 12, None)
        assert cleanup_service._parse_file_name("C:/x/private_3-9.json") == ("private", 3, 9)
        assert cleanup_service._parse_file_name("random.txt") is None
        assert cleanup_service._parse_file_name("room_x.json") is None
        assert cleanup_service._parse_file_name("private_1.json") is None

    def test_latest_timestamp(self):
        assert cleanup_service._get_latest_timestamp([]) is None
        assert cleanup_service._get_latest_timestamp([{"ts": 1.5}]) == 1.5
        assert cleanup_service._get_latest_timestamp([{"ts": 2_000_000_000_000}]) == 2_000_000_000
        assert cleanup_service._get_latest_timestamp([{}]) is None

    def test_notify_user_running_loop(self, monkeypatch):
        created = []
        notifications = []

        class Loop:
            def is_running(self):
                return True

        class FakeManager:
            async def send_personal_message(self, message, user_id):
                notifications.append((message, user_id))

        monkeypatch.setattr(cleanup_service.asyncio, "get_event_loop", lambda: Loop())
        monkeypatch.setattr(
            cleanup_service.asyncio, "create_task", lambda coro: created.append(coro)
        )
        manager_module = sys.modules["app.websocket.manager"]
        monkeypatch.setattr(manager_module, "manager", FakeManager())

        cleanup_service._notify_user(
            user_id=1,
            sub_type="warning",
            chat_type="room",
            chat_id=2,
            content="hi",
            retention_days=2,
            expires_at="2026-01-01",
        )
        assert created
        asyncio.run(created[-1])
        assert notifications[-1][0]["sub_type"] == "warning"

    def test_notify_user_without_loop(self, monkeypatch):
        def raise_runtime():
            raise RuntimeError("no loop")

        monkeypatch.setattr(cleanup_service.asyncio, "get_event_loop", raise_runtime)
        cleanup_service._notify_user(1, "x", "room", 1, "c", 2)


class TestCleanupService:
    def test_get_message_files_missing_dir(self, monkeypatch, tmp_path):
        monkeypatch.setattr(cleanup_service, "MESSAGES_DIR", str(tmp_path / "missing"))
        assert CleanupService.get_message_files() == []
        monkeypatch.setattr(cleanup_service, "MESSAGES_DIR", "")
        assert CleanupService.get_message_files() == []

    def test_analyze_files_statuses(self, monkeypatch, tmp_path):
        from app.utils import file_utils

        monkeypatch.setattr(cleanup_service, "MESSAGES_DIR", str(tmp_path))
        monkeypatch.setattr(file_utils, "MESSAGES_DIR", str(tmp_path))
        now = datetime.now(timezone.utc).timestamp()
        (tmp_path / "room_1.json").write_text(
            json.dumps({"ts": now}) + "\n", encoding="utf-8"
        )
        (tmp_path / "room_2.json").write_text(
            json.dumps({"ts": now - 10 * 86400}) + "\n", encoding="utf-8"
        )
        (tmp_path / "room_3.json").write_text("", encoding="utf-8")
        (tmp_path / "private_1-2.json").write_text(
            json.dumps({"ts": now + 100}) + "\n", encoding="utf-8"
        )
        (tmp_path / "ignore.txt").write_text("x", encoding="utf-8")

        result = CleanupService.analyze_files()
        statuses = {os.path.basename(item["file_path"]): item["status"] for item in result}
        assert statuses["room_1.json"] in ("active",)
        assert statuses["room_2.json"] == "expired"
        assert statuses["room_3.json"] == "empty"
        assert statuses["private_1-2.json"] == "active"
        private_item = next(i for i in result if i["chat_type"] == "private")
        assert private_item["user_ids"] == [1, 2]

    def test_send_retention_warnings(self, db_session, user_factory, monkeypatch, tmp_path):
        owner = user_factory("Owner")
        room = create_room(db_session, "room", "", owner.id)
        notified = []

        monkeypatch.setattr(
            CleanupService, "send_retention_warnings",
            CleanupService.send_retention_warnings,
        )
        monkeypatch.setattr(
            cleanup_service, "_notify_user",
            lambda **kwargs: notified.append(kwargs),
        )
        analyses = [
            {"status": "active", "expires_in_minutes": 30, "chat_type": "room",
             "chat_id": room.id, "file_path": "room_1.json", "expires_at": "x"},
            {"status": "active", "expires_in_minutes": 0, "chat_type": "room",
             "chat_id": room.id, "file_path": "skip.json"},
            {"status": "active", "expires_in_minutes": 30, "chat_type": "private",
             "chat_id": 1, "user_ids": [1, 2], "file_path": "private_1-2.json"},
            {"status": "expired", "expires_in_minutes": 0, "chat_type": "room",
             "chat_id": room.id, "file_path": "old.json"},
        ]
        warned = CleanupService.send_retention_warnings(analyses)
        assert warned == ["room_1.json", "private_1-2.json"]
        assert [n["user_id"] for n in notified] == [owner.id, 1, 2]
        assert notified[0]["sub_type"] == "retention_warning"

    def test_send_retention_warnings_member_lookup_failure(self, monkeypatch):
        notified = []
        monkeypatch.setattr(cleanup_service, "_notify_user",
                            lambda **kwargs: notified.append(kwargs))

        import app.database as database

        def broken_session():
            raise RuntimeError("db down")

        monkeypatch.setattr(database, "SessionLocal", broken_session)
        result = CleanupService.send_retention_warnings([
            {"status": "active", "expires_in_minutes": 10, "chat_type": "room",
             "chat_id": 1, "file_path": "room_1.json"},
        ])
        assert result == ["room_1.json"]
        assert notified == []

    def test_cleanup_expired_room_and_private(
        self, monkeypatch, tmp_path, db_session, user_factory
    ):
        from app.utils import file_utils

        monkeypatch.setattr(cleanup_service, "MESSAGES_DIR", str(tmp_path))
        monkeypatch.setattr(file_utils, "MESSAGES_DIR", str(tmp_path))
        owner = user_factory("Owner")
        chat_owner = user_factory("ChatOwner")
        room = create_room(db_session, "room", "", owner.id)
        notified = []
        monkeypatch.setattr(cleanup_service, "_notify_user",
                            lambda **kwargs: notified.append(kwargs))

        room_file = tmp_path / f"room_{room.id}.json"
        room_file.write_text("{}\n", encoding="utf-8")
        private_file = tmp_path / "private_1-2.json"
        private_file.write_text("{}\n", encoding="utf-8")

        deleted = CleanupService.cleanup_expired([
            {"expired": True, "chat_type": "room", "chat_id": room.id,
             "user_ids": [], "file_path": str(room_file)},
            {"expired": True, "chat_type": "private", "chat_id": 1,
             "user_ids": [], "file_path": str(private_file)},
            {"expired": False, "chat_type": "room", "chat_id": 1,
             "file_path": "keep.json"},
        ])
        assert len(deleted) == 2
        assert not room_file.exists() and not private_file.exists()
        assert {n["sub_type"] for n in notified} == {"cleanup_notification"}

    def test_cleanup_expired_private_fallback_and_failure(self, monkeypatch, tmp_path):
        monkeypatch.setattr(cleanup_service, "MESSAGES_DIR", str(tmp_path))
        parsed_calls = []

        def fake_delete_room(room_id):
            parsed_calls.append(("room", room_id))
            return True

        def fake_delete_private(uid1, uid2):
            parsed_calls.append(("private", uid1, uid2))
            return True

        monkeypatch.setattr(cleanup_service.ChatRecordService, "delete_room_file", fake_delete_room)
        monkeypatch.setattr(cleanup_service.ChatRecordService, "delete_private_file", fake_delete_private)
        monkeypatch.setattr(cleanup_service, "_notify_user", lambda **kwargs: None)

        imported = CleanupService.cleanup_expired([
            {"expired": True, "chat_type": "private", "chat_id": 7,
             "user_ids": [], "file_path": "private_3-4.json"},
            {"expired": True, "chat_type": "private", "chat_id": 8,
             "user_ids": [], "file_path": "weird.json"},
            {"expired": True, "chat_type": "room", "chat_id": 9,
             "user_ids": [], "file_path": "room_9.json"},
        ])
        assert ("private", 3, 4) in parsed_calls
        assert ("private", 8, 8) in parsed_calls
        assert ("room", 9) in parsed_calls
        assert len(imported) == 3

        def broken(room_id):
            raise RuntimeError("boom")

        monkeypatch.setattr(cleanup_service.ChatRecordService, "delete_room_file", broken)
        assert CleanupService.cleanup_expired([
            {"expired": True, "chat_type": "room", "chat_id": 1,
             "user_ids": [1], "file_path": "room_1.json"},
        ]) == []

    def test_cleanup_expired_member_lookup_failure(self, monkeypatch):
        monkeypatch.setattr(cleanup_service.ChatRecordService, "delete_room_file", lambda rid: True)
        import app.database as database

        def broken_session():
            raise RuntimeError("db down")

        monkeypatch.setattr(database, "SessionLocal", broken_session)
        monkeypatch.setattr(cleanup_service, "_notify_user", lambda **kwargs: None)
        assert CleanupService.cleanup_expired([
            {"expired": True, "chat_type": "room", "chat_id": 1,
             "user_ids": [], "file_path": "room_1.json"},
        ]) == ["room_1.json"]

    def test_run_cleanup_check_disabled_and_timed(self, monkeypatch):
        monkeypatch.setattr(cleanup_service.settings, "AUTO_CLEANUP_ENABLED", False)
        assert CleanupService.run_cleanup_check()["enabled"] is False

        monkeypatch.setattr(cleanup_service.settings, "AUTO_CLEANUP_ENABLED", True)
        monkeypatch.setattr(CleanupService, "analyze_files", lambda: [
            {"file_path": "a", "status": "active"},
        ])
        monkeypatch.setattr(CleanupService, "send_retention_warnings", lambda analyses: ["a"])
        monkeypatch.setattr(CleanupService, "cleanup_expired", lambda analyses: ["a"])
        monkeypatch.setattr(cleanup_service.settings, "CLEANUP_HOUR", 0)
        result = CleanupService.run_cleanup_check()
        assert result["warning_count"] == 1
        assert result["deleted_count"] == 1
        assert result["is_cleanup_time"] is True

    def test_run_cleanup_loop(self, monkeypatch):
        calls = []

        monkeypatch.setattr(CleanupService, "run_cleanup_check",
                            lambda: calls.append(1) or {"ok": True})
        monkeypatch.setattr(cleanup_service.settings, "CLEANUP_CHECK_INTERVAL_HOURS", 0)

        async def fast_sleep(_):
            if len(calls) >= 2:
                raise asyncio.CancelledError()

        monkeypatch.setattr(cleanup_service.asyncio, "sleep", fast_sleep)

        with pytest.raises(asyncio.CancelledError):
            asyncio.run(CleanupService.run_cleanup_loop())
        assert len(calls) >= 2
