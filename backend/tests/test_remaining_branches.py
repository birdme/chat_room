"""服务层与 API 层最后一批分支测试。"""
import asyncio
import io
import json
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.crud import private_chat as private_chat_crud
from app.crud import room as room_crud
from app.models.attachment import Attachment
from app.models.message import Message
from app.models.user import User
from app.schemas.room import RoomCreate, RoomUpdate, RoomMemberResponse
from app.schemas.user import UserUpdate, UserLogin
from app.services import chat_record_service, file_service, room_service
from app.services.auth_service import AuthService
from app.services.chat_record_service import ChatRecordService
from app.services.file_service import FileService, FileServiceError
from app.services.message_service import MessageService, MessageServiceError
from app.services.room_service import RoomService, RoomServiceError
from app.utils import file_lock, file_utils
from app.utils.time import utc_now


@pytest.fixture
def room_setup(db_session, user_factory):
    owner = user_factory("Owner")
    admin = user_factory("Admin")
    member = user_factory("Member")
    outsider = user_factory("Outsider")
    room = room_crud.create_room(db_session, "room", "", owner.id, max_members=3)
    room_crud.add_member_to_room(db_session, room.id, admin.id)
    room_crud.add_member_to_room(db_session, room.id, member.id)
    room_crud.set_room_member_role(db_session, room.id, admin.id, "admin")
    return SimpleNamespace(
        owner=owner, admin=admin, member=member, outsider=outsider, room=room
    )


class TestRoomService:
    def test_create_and_list(self, db_session, user_factory):
        owner = user_factory("Owner")
        resp = RoomService.create(
            db_session, RoomCreate(name="n", description=None), owner
        )
        assert resp.member_count == 1
        listed = RoomService.list_user_rooms(db_session, owner)
        assert listed[0].id == resp.id
        all_rooms = RoomService.list_rooms(db_session, owner)
        assert any(r.id == resp.id for r in all_rooms)

    def test_get_room_info_errors(self, db_session, room_setup):
        with pytest.raises(RoomServiceError):
            RoomService.get_room_info(db_session, 999999, room_setup.owner)
        room_crud.update_room(db_session, room_setup.room.id, is_active=False)
        with pytest.raises(RoomServiceError):
            RoomService.get_room_info(db_session, room_setup.room.id, room_setup.owner)

    def test_update_errors_and_success(self, db_session, room_setup, monkeypatch):
        with pytest.raises(RoomServiceError) as err:
            RoomService.update(db_session, 999999, RoomUpdate(name="x"), room_setup.owner)
        assert err.value.error_code == "ROOM_002"
        with pytest.raises(RoomServiceError) as err:
            RoomService.update(
                db_session, room_setup.room.id, RoomUpdate(name="x"),
                room_setup.outsider,
            )
        assert err.value.error_code == "ROOM_003"
        monkeypatch.setattr(room_service, "update_room", lambda *a, **k: None)
        with pytest.raises(RoomServiceError) as err:
            RoomService.update(
                db_session, room_setup.room.id, RoomUpdate(name="x"), room_setup.owner
            )
        assert err.value.error_code == "ROOM_002"

    def test_delete_errors_and_success(self, db_session, room_setup, user_factory):
        with pytest.raises(RoomServiceError):
            RoomService.delete(db_session, 999999, room_setup.owner)
        with pytest.raises(RoomServiceError):
            RoomService.delete(db_session, room_setup.room.id, room_setup.outsider)
        other = user_factory("Other")
        other_room = room_crud.create_room(db_session, "other", "", other.id)
        assert RoomService.delete(db_session, other_room.id, other) is True

    def test_join_errors_and_success(self, db_session, room_setup, user_factory):
        with pytest.raises(RoomServiceError):
            RoomService.join_room(db_session, 999999, room_setup.member)
        private_room = room_crud.create_room(
            db_session, "p", "", room_setup.owner.id, type="private"
        )
        with pytest.raises(RoomServiceError):
            RoomService.join_room(db_session, private_room.id, room_setup.outsider)
        full_room = room_crud.create_room(
            db_session, "full", "", room_setup.owner.id, max_members=1
        )
        with pytest.raises(RoomServiceError):
            RoomService.join_room(db_session, full_room.id, room_setup.outsider)
        joined = user_factory("Joined")
        public = room_crud.create_room(db_session, "public", "", room_setup.owner.id)
        assert RoomService.join_room(db_session, public.id, joined) is True

    def test_invite_flow(self, db_session, room_setup, user_factory):
        with pytest.raises(RoomServiceError):
            RoomService.invite_member(db_session, 999999, 1, room_setup.owner)
        with pytest.raises(RoomServiceError):
            RoomService.invite_member(
                db_session, room_setup.room.id, room_setup.outsider.id,
                room_setup.outsider,
            )
        with pytest.raises(RoomServiceError):
            RoomService.invite_member(
                db_session, room_setup.room.id, 999999, room_setup.owner
            )
        with pytest.raises(RoomServiceError):
            RoomService.invite_member(
                db_session, room_setup.room.id, room_setup.member.id,
                room_setup.owner,
            )
        invite = RoomService.invite_member(
            db_session, room_setup.room.id, room_setup.outsider.id,
            room_setup.owner,
        )
        assert invite.status == "pending"
        assert [i.id for i in RoomService.list_invites(db_session, room_setup.outsider)] == [
            invite.id
        ]

    def test_accept_reject_errors(self, db_session, room_setup):
        with pytest.raises(RoomServiceError):
            RoomService.accept_invite(db_session, 999999, room_setup.outsider)
        with pytest.raises(RoomServiceError):
            RoomService.reject_invite(db_session, 999999, room_setup.outsider)
        invite = RoomService.invite_member(
            db_session, room_setup.room.id, room_setup.outsider.id,
            room_setup.owner,
        )
        with pytest.raises(RoomServiceError):
            RoomService.accept_invite(db_session, invite.id, room_setup.member)
        assert RoomService.reject_invite(db_session, invite.id, room_setup.outsider) is True
        with pytest.raises(RoomServiceError) as err:
            RoomService.reject_invite(db_session, invite.id, room_setup.outsider)
        assert err.value.error_code == "ROOM_009"

    def test_accept_room_missing_and_full(self, db_session, room_setup, user_factory):
        invite = RoomService.invite_member(
            db_session, room_setup.room.id, room_setup.outsider.id,
            room_setup.owner,
        )
        room_crud.update_room(db_session, room_setup.room.id, is_active=False)
        with pytest.raises(RoomServiceError):
            RoomService.accept_invite(db_session, invite.id, room_setup.outsider)
        room_crud.update_room(db_session, room_setup.room.id, is_active=True, max_members=1)
        with pytest.raises(RoomServiceError) as err:
            RoomService.accept_invite(db_session, invite.id, room_setup.outsider)
        assert err.value.error_code == "ROOM_004"

    def test_accept_success(self, db_session, room_setup):
        room_crud.update_room(db_session, room_setup.room.id, max_members=10)
        invite = RoomService.invite_member(
            db_session, room_setup.room.id, room_setup.outsider.id,
            room_setup.owner,
        )
        assert RoomService.accept_invite(
            db_session, invite.id, room_setup.outsider
        ) is True
        assert room_crud.is_room_member(
            db_session, room_setup.room.id, room_setup.outsider.id
        )

    def test_leave_room(self, db_session, room_setup):
        with pytest.raises(RoomServiceError):
            RoomService.leave_room(db_session, 999999, room_setup.member)
        with pytest.raises(RoomServiceError) as err:
            RoomService.leave_room(db_session, room_setup.room.id, room_setup.owner)
        assert err.value.error_code == "ROOM_005"
        assert RoomService.leave_room(
            db_session, room_setup.room.id, room_setup.member
        ) is True

    def test_get_members(self, db_session, room_setup):
        with pytest.raises(RoomServiceError):
            RoomService.get_members(db_session, 999999, room_setup.member)
        with pytest.raises(RoomServiceError):
            RoomService.get_members(db_session, room_setup.room.id, room_setup.outsider)
        members = RoomService.get_members(db_session, room_setup.room.id, room_setup.member)
        assert len(members) == 3

    def test_add_member_flow(self, db_session, room_setup, user_factory):
        room_crud.update_room(db_session, room_setup.room.id, max_members=10)
        with pytest.raises(RoomServiceError):
            RoomService.add_member(db_session, 999999, room_setup.member.id, room_setup.owner)
        with pytest.raises(RoomServiceError):
            RoomService.add_member(
                db_session, room_setup.room.id, room_setup.member.id, room_setup.member
            )
        with pytest.raises(RoomServiceError):
            RoomService.add_member(db_session, room_setup.room.id, 999999, room_setup.owner)
        newcomer = user_factory("Newcomer")
        assert RoomService.add_member(
            db_session, room_setup.room.id, newcomer.id, room_setup.admin
        ) is True

    def test_remove_member_flow(self, db_session, room_setup, user_factory):
        room_crud.update_room(db_session, room_setup.room.id, max_members=10)
        with pytest.raises(RoomServiceError):
            RoomService.remove_member(db_session, 999999, room_setup.member.id, room_setup.owner)
        with pytest.raises(RoomServiceError):
            RoomService.remove_member(
                db_session, room_setup.room.id, room_setup.member.id, room_setup.member
            )
        with pytest.raises(RoomServiceError):
            RoomService.remove_member(
                db_session, room_setup.room.id, room_setup.owner.id, room_setup.owner
            )
        admin2 = user_factory("Admin2")
        room_crud.add_member_to_room(db_session, room_setup.room.id, admin2.id)
        room_crud.set_room_member_role(db_session, room_setup.room.id, admin2.id, "admin")
        with pytest.raises(RoomServiceError):
            RoomService.remove_member(
                db_session, room_setup.room.id, admin2.id, room_setup.admin
            )
        assert RoomService.remove_member(
            db_session, room_setup.room.id, admin2.id, room_setup.owner
        ) is True

    def test_set_member_role_flow(self, db_session, room_setup, monkeypatch):
        with pytest.raises(RoomServiceError):
            RoomService.set_member_role(
                db_session, 999999, room_setup.member.id, "admin", room_setup.owner
            )
        with pytest.raises(RoomServiceError):
            RoomService.set_member_role(
                db_session, room_setup.room.id, room_setup.member.id, "admin",
                room_setup.admin,
            )
        with pytest.raises(RoomServiceError):
            RoomService.set_member_role(
                db_session, room_setup.room.id, room_setup.owner.id, "admin",
                room_setup.owner,
            )
        with pytest.raises(RoomServiceError):
            RoomService.set_member_role(
                db_session, room_setup.room.id, room_setup.member.id, "owner",
                room_setup.owner,
            )
        with pytest.raises(RoomServiceError):
            RoomService.set_member_role(
                db_session, room_setup.room.id, 999999, "admin", room_setup.owner
            )
        result = RoomService.set_member_role(
            db_session, room_setup.room.id, room_setup.member.id, "admin",
            room_setup.owner,
        )
        assert result.role == "admin"
        monkeypatch.setattr(room_service, "get_room_member_rows", lambda *a: [])
        with pytest.raises(RoomServiceError) as err:
            RoomService.set_member_role(
                db_session, room_setup.room.id, room_setup.member.id, "member",
                room_setup.owner,
            )
        assert err.value.error_code == "ROOM_011"


class TestChatRecordBranches:
    def test_append_failures_and_scope_checks(self, monkeypatch):
        assert ChatRecordService.append_room_message(
            message_id=1, sender_id=1, sender_name="a", content="x", room_id=None
        ) is False
        assert ChatRecordService.append_private_message(
            message_id=1, sender_id=1, sender_name="a", content="x",
            chat_user1_id=None, chat_user2_id=2,
        ) is False

        def broken_lock(*args, **kwargs):
            raise OSError("lock fail")

        monkeypatch.setattr(chat_record_service, "FileLock", broken_lock)
        assert ChatRecordService.append_room_message(
            message_id=1, sender_id=1, sender_name="a", content="x", room_id=1
        ) is False

    def test_read_wrappers_and_file_checks(self, isolate_message_storage):
        messages = isolate_message_storage["messages"]
        (messages / "room_1.json").write_text(
            json.dumps({"content": "r"}) + "\n", encoding="utf-8"
        )
        (messages / "private_1-2.json").write_text(
            json.dumps({"content": "p"}) + "\n", encoding="utf-8"
        )
        assert ChatRecordService.read_room_messages(1)[0]["content"] == "r"
        assert ChatRecordService.read_private_messages(2, 1)[0]["content"] == "p"
        assert ChatRecordService.count_room_records(1) == 1
        assert ChatRecordService.count_private_records(1, 2) == 1
        assert ChatRecordService.room_message_file_exists(1)
        assert ChatRecordService.private_message_file_exists(2, 1)
        assert ChatRecordService.get_room_file_path(1).endswith("room_1.json")
        assert ChatRecordService.get_private_file_path(2, 1).endswith(
            "private_1-2.json"
        )
        assert ChatRecordService.delete_room_file(1) is True
        assert ChatRecordService.delete_private_file(1, 2) is True

    def test_format_and_export_variants(self):
        ms = 2_000_000_000_000
        text = ChatRecordService._format_record_text(
            {"ts": ms, "sender_name": "", "sender_id": 7, "content": "x"}
        )
        assert "用户7" in text and "2000-01-01" not in text

        assert "content-fallback" in ChatRecordService._format_record_text(
            {"ts": 1, "sender_name": "a", "msg_type": "file",
             "content": "content-fallback"}
        )
        with_att = ChatRecordService._format_record_text({
            "ts": 1, "sender_name": "a", "msg_type": "image",
            "attachments": [{"file_size": 5, "original_name": "a.png"}],
        })
        assert "[文件] a.png (5 bytes)" in with_att
        no_att_original = ChatRecordService._format_record_text({
            "ts": 1, "sender_name": "a", "msg_type": "file",
            "content": "c",
            "attachments": [{"file_size": 0}],
        })
        assert "[文件] c (0 bytes)" in no_att_original

        export = ChatRecordService._build_export_text(
            [{"ts": 1, "sender_name": "a", "content": "x"}]
        )
        assert "服务器不保留历史记录" in export
        assert ChatRecordService._build_export_text([], title="t").startswith("t")

        assert "room=5" in ChatRecordService.export_room_messages(5)
        assert "1-2" in ChatRecordService.export_private_messages(1, 2)


class TestFileServiceBranches:
    def test_upload_missing_room_closed_room_and_non_member(
        self, db_session, room_setup
    ):
        data = io.BytesIO(b"x")
        data.name = "x.txt"
        with pytest.raises(FileServiceError) as err:
            asyncio.run(FileService.upload_file(
                db_session, data, "a.txt", 999999, "file", room_setup.owner
            ))
        assert err.value.error_code == "FILE_001"

        room_crud.update_room(db_session, room_setup.room.id, is_active=False)
        with pytest.raises(FileServiceError):
            asyncio.run(FileService.upload_file(
                db_session, io.BytesIO(b"x"), "a.txt", room_setup.room.id,
                "file", room_setup.owner,
            ))
        room_crud.update_room(db_session, room_setup.room.id, is_active=True)
        with pytest.raises(FileServiceError) as err:
            asyncio.run(FileService.upload_file(
                db_session, io.BytesIO(b"x"), "a.txt", room_setup.room.id,
                "file", room_setup.outsider,
            ))
        assert err.value.error_code == "FILE_002"

    def test_upload_missing_private_and_non_participant(self, db_session, room_setup):
        with pytest.raises(FileServiceError) as err:
            asyncio.run(FileService.upload_file(
                db_session, io.BytesIO(b"x"), "a.txt", None, "file",
                room_setup.owner, private_chat_id=999999,
            ))
        assert err.value.error_code == "FILE_001"
        chat = private_chat_crud.create_private_chat(
            db_session, room_setup.owner.id, room_setup.member.id
        )
        with pytest.raises(FileServiceError) as err:
            asyncio.run(FileService.upload_file(
                db_session, io.BytesIO(b"x"), "a.txt", None, "file",
                room_setup.outsider, private_chat_id=chat.id,
            ))
        assert err.value.error_code == "FILE_002"

    def test_upload_non_io_file_and_too_large(self, db_session, room_setup, monkeypatch):
        from app.services import file_service as fs

        class NotIO:
            def read(self, size=-1):
                return b""

        monkeypatch.setattr(fs.settings, "MAX_UPLOAD_SIZE", 1)
        with pytest.raises(FileServiceError) as err:
            asyncio.run(FileService.upload_file(
                db_session, io.BytesIO(b"abc"), "a.txt", room_setup.room.id,
                "file", room_setup.owner,
            ))
        assert err.value.error_code == "FILE_004"

        monkeypatch.setattr(fs.settings, "MAX_UPLOAD_SIZE", 10)
        result = asyncio.run(FileService.upload_file(
            db_session, NotIO(), "a.txt", room_setup.room.id,
            "file", room_setup.owner,
        ))
        assert result.file_size == 0

    def test_upload_private_success_branches(
        self, db_session, room_setup, monkeypatch
    ):
        chat = private_chat_crud.create_private_chat(
            db_session, room_setup.owner.id, room_setup.member.id
        )
        monkeypatch.setattr(
            chat_record_service.ChatRecordService, "append_private_message",
            lambda **kwargs: True,
        )
        result = asyncio.run(FileService.upload_file(
            db_session, io.BytesIO(b"payload"), "a.txt", None, "file",
            room_setup.owner, private_chat_id=chat.id,
        ))
        assert result.original_name == "a.txt"

    def test_get_file_path_and_url_branches(
        self, db_session, room_setup, isolate_message_storage
    ):
        att = SimpleNamespace(file_path="")
        assert FileService.get_file_path(att) is None
        att.file_path = "missing"
        assert FileService.get_file_path(att) is None

        with pytest.raises(FileServiceError):
            FileService.get_file_url(db_session, 999999, room_setup.owner)

        msg = Message(room_id=room_setup.room.id, sender_id=room_setup.owner.id)
        db_session.add(msg)
        db_session.commit()
        orphan = Attachment(
            message_id=999999, filename="a", original_name="a.txt",
            file_path="a.txt", file_size=1, mime_type="text/plain",
        )
        db_session.add(orphan)
        db_session.commit()
        with pytest.raises(FileServiceError):
            FileService.get_file_url(db_session, orphan.id, room_setup.owner)

        no_scope_msg = Message(sender_id=room_setup.owner.id)
        db_session.add(no_scope_msg)
        db_session.commit()
        no_scope_att = Attachment(
            message_id=no_scope_msg.id, filename="a", original_name="a.txt",
            file_path="a.txt", file_size=1, mime_type="text/plain",
        )
        db_session.add(no_scope_att)
        db_session.commit()
        with pytest.raises(FileServiceError):
            FileService.get_file_url(db_session, no_scope_att.id, room_setup.owner)

        uploads = isolate_message_storage["uploads"]
        (uploads / "a.txt").write_text("x", encoding="utf-8")
        room_att = Attachment(
            message_id=msg.id, filename="a", original_name="a.txt",
            file_path="a.txt", file_size=1, mime_type="text/plain",
        )
        db_session.add(room_att)
        db_session.commit()
        info = FileService.get_file_url(db_session, room_att.id, room_setup.admin)
        assert info["exists"] is True

    def test_get_file_url_private_participant(
        self, db_session, room_setup, isolate_message_storage
    ):
        chat = private_chat_crud.create_private_chat(
            db_session, room_setup.owner.id, room_setup.member.id
        )
        msg = Message(private_chat_id=chat.id, sender_id=room_setup.owner.id)
        db_session.add(msg)
        db_session.commit()
        (isolate_message_storage["uploads"] / "p.txt").write_text("p", encoding="utf-8")
        att = Attachment(
            message_id=msg.id, filename="p", original_name="p.txt",
            file_path="p.txt", file_size=1, mime_type="text/plain",
        )
        db_session.add(att)
        db_session.commit()
        assert FileService.get_file_url(db_session, att.id, room_setup.member)["id"] == att.id
        with pytest.raises(FileServiceError):
            FileService.get_file_url(db_session, att.id, room_setup.outsider)


class TestAuthServiceBranches:
    def test_register_existing_and_create_failure(self, db_session, user_factory, monkeypatch):
        from app.schemas.user import UserCreate
        from app.services import auth_service as auth_mod

        existing = user_factory("Alice")
        result = AuthService.register(
            db_session,
            UserCreate(username=existing.email, password="password123"),
        )
        assert result.error_code == "AUTH_001"
        result = AuthService.register(
            db_session,
            UserCreate(
                username="bob@example.com", email=existing.email,
                password="password123",
            ),
        )
        assert result.error_code == "AUTH_001"

        def broken_create(*args, **kwargs):
            raise RuntimeError("db down")

        monkeypatch.setattr(auth_mod, "create_user", broken_create)
        result = AuthService.register(
            db_session,
            UserCreate(username="new@example.com", password="password123"),
        )
        assert result.success is False
        assert "db down" in result.message

    def test_register_nickname_defaults_and_success(self, db_session):
        from app.schemas.user import UserCreate

        result = AuthService.register(
            db_session,
            UserCreate(username="new@example.com", password="password123"),
            {"ip": "127.0.0.1", "terminal_type": "mobile"},
        )
        assert result.success is True
        assert result.user.nickname == "new"

    def test_login_inactive_user_and_no_client_info(self, db_session, user_factory):
        inactive = user_factory("Inactive", is_active=False)
        result = AuthService.login(
            db_session,
            UserLogin(email=inactive.email, password="password123"),
        )
        assert result.error_code == "AUTH_002"

        active = user_factory("Active")
        result = AuthService.login(
            db_session,
            UserLogin(email=active.email, password="password123"),
        )
        assert result.success is True

    def test_refresh_token_branches(self, db_session, user_factory):
        from app.crud.login_session import create_login_session

        user = user_factory("Alice")
        result = AuthService.refresh_token(db_session, user)
        assert result.error_code == "AUTH_002"
        assert result.user is None

        session = create_login_session(
            db_session, user.id, user.username, user.nickname, "10.0.0.1", "pc"
        )
        result = AuthService.refresh_token(db_session, user, session.session_id)
        assert result.success is True

    def test_profile_and_password_changes(self, db_session, user_factory):
        user = user_factory("Alice")
        assert AuthService.get_profile(user).id == user.id
        with pytest.raises(ValueError):
            AuthService.update_profile(
                db_session, user.id, UserUpdate(password="newpass123")
            )
        with pytest.raises(ValueError):
            AuthService.update_profile(
                db_session, user.id,
                UserUpdate(password="newpass123", old_password="wrong"),
            )
        updated = AuthService.update_profile(
            db_session, user.id,
            UserUpdate(password="newpass123", old_password="password123"),
        )
        assert updated is not None
        assert AuthService.update_profile(
            db_session, 999999,
            UserUpdate(password="newpass123", old_password="password123"),
        ) is None


class TestFileLockAndUtils:
    def test_file_lock_context_and_timeout(self, tmp_path, monkeypatch):
        lock_path = str(tmp_path / "x.lock")
        with file_lock.FileLock(lock_path, timeout=0.1) as lock:
            assert lock._fd is not None
        assert lock._fd is None

        class FakeTime:
            def __init__(self):
                self.now = 0.0

            def time(self):
                self.now += 1.0
                return self.now

            def sleep(self, _):
                pass

        fake = FakeTime()
        monkeypatch.setattr(file_lock, "time", fake)

        def broken_open(*args, **kwargs):
            raise OSError("busy")

        monkeypatch.setattr(file_lock.os, "open", broken_open)
        with pytest.raises(TimeoutError):
            file_lock.FileLock(lock_path, timeout=0.1, interval=0).acquire()

    def test_file_lock_acquire_closes_stale_fd(self, tmp_path, monkeypatch):
        lock = file_lock.FileLock(str(tmp_path / "y.lock"), timeout=0)
        lock._fd = 123
        closed = []
        monkeypatch.setattr(file_lock.os, "close", lambda fd: closed.append(fd))

        def broken_open(*args, **kwargs):
            raise OSError("busy")

        monkeypatch.setattr(file_lock.os, "open", broken_open)
        with pytest.raises(TimeoutError):
            lock.acquire()
        assert closed == [123]
        assert lock._fd is None

    def test_file_lock_decorator_and_locked(self, tmp_path):
        path = str(tmp_path / "z.lock")

        @file_lock.lock_file(path, timeout=1)
        def add(a, b):
            return a + b

        assert add(1, 2) == 3
        with file_lock.FileLock(path, timeout=1).locked():
            pass

    def test_file_lock_release_swallows_errors(self, tmp_path, monkeypatch):
        lock = file_lock.FileLock(str(tmp_path / "q.lock"), timeout=1)
        lock._fd = 5

        def broken_close(_):
            raise OSError("close fail")

        monkeypatch.setattr(file_lock.os, "close", broken_close)
        lock.release()
        assert lock._fd is None

    def test_file_utils_read_and_count_errors(self, monkeypatch, tmp_path):
        def broken_open(*args, **kwargs):
            raise OSError("boom")

        monkeypatch.setattr(file_utils, "open", broken_open, raising=False)
        target = tmp_path / "x.json"
        target.write_text("x", encoding="utf-8")
        assert file_utils.read_messages_reverse(str(target)) == []
        assert file_utils.count_message_lines(str(target)) == 0

    def test_file_utils_bad_json_at_eof(self, tmp_path):
        target = tmp_path / "tail.json"
        target.write_bytes(b'{"a": 1}\nnot-json')
        records = file_utils.read_messages_reverse(str(target))
        assert len(records) == 1


class TestApiHelperBranches:
    def test_room_error_mapping(self):
        from fastapi import HTTPException
        from app.api import room as room_api

        class Err:
            error_code = "ROOM_0xx"

        for code, status in (
            ("ROOM_002", 404), ("ROOM_003", 403), ("ROOM_004", 409),
            ("ROOM_008", 404),
        ):
            with pytest.raises(HTTPException) as exc:
                room_api._raise_room_error(SimpleNamespace(
                    message="x", error_code=code
                ))
            assert exc.value.status_code == status

        with pytest.raises(HTTPException) as exc:
            room_api._raise_room_error(SimpleNamespace(message="不存在", error_code=""))
        assert exc.value.status_code == 404
        with pytest.raises(HTTPException) as exc:
            room_api._raise_room_error(SimpleNamespace(message="无权", error_code=""))
        assert exc.value.status_code == 403
        with pytest.raises(HTTPException) as exc:
            room_api._raise_room_error(SimpleNamespace(message="other"))
        assert exc.value.status_code == 400

    def test_message_error_mapping(self):
        from fastapi import HTTPException
        from app.api import message as message_api

        for code, status in (
            ("MSG_001", 404), ("MSG_003", 404), ("MSG_002", 403),
            ("MSG_004", 403), ("FILE_001", 404), ("FILE_005", 404),
            ("FILE_002", 403),
        ):
            with pytest.raises(HTTPException) as exc:
                message_api._raise_message_error(SimpleNamespace(
                    message="x", error_code=code
                ))
            assert exc.value.status_code == status

        with pytest.raises(HTTPException) as exc:
            message_api._raise_message_error(SimpleNamespace(message="不存在"))
        assert exc.value.status_code == 404
        with pytest.raises(HTTPException) as exc:
            message_api._raise_message_error(SimpleNamespace(message="无权"))
        assert exc.value.status_code == 403
        with pytest.raises(HTTPException) as exc:
            message_api._raise_message_error(SimpleNamespace(message="other"))
        assert exc.value.status_code == 400

    def test_sessions_mask_and_token_session_id(self):
        from fastapi import HTTPException
        from starlette.requests import Request
        from app.api import sessions as sessions_api
        from app.core.security import create_access_token

        assert sessions_api._mask_ip("") == "unknown"
        assert sessions_api._mask_ip("unknown") == "unknown"
        assert sessions_api._mask_ip("1.2.3.4") == "1.2.*.*"
        assert sessions_api._mask_ip("::1") == "***"

        def make_request(headers):
            return Request({"type": "http", "headers": headers})

        assert sessions_api._token_session_id(make_request([])) is None
        assert sessions_api._token_session_id(make_request([
            (b"authorization", b"Basic abc")
        ])) is None
        assert sessions_api._token_session_id(make_request([
            (b"authorization", b"Bearer bad.token.value")
        ])) is None
        token = create_access_token({"sub": "1", "session_id": "sid"})
        assert sessions_api._token_session_id(make_request([
            (b"authorization", f"Bearer {token}".encode())
        ])) == "sid"


class TestWsSessionHelpers:
    def test_set_session_offline_variants(self, monkeypatch):
        from app.api import ws as ws_api

        class FakeManager:
            def __init__(self, has=True):
                self.has = has

            def has_session_connection(self, user_id, session_id):
                return self.has

        called = []
        monkeypatch.setattr(ws_api, "manager", FakeManager(has=True))
        monkeypatch.setattr(
            ws_api, "mark_session_disconnected",
            lambda db, sid: called.append(sid),
        )
        ws_api._set_session_offline_if_no_ws(None, None, 1)
        ws_api._set_session_offline_if_no_ws(None, "sid", 1)
        assert called == []

        monkeypatch.setattr(ws_api, "manager", FakeManager(has=False))
        monkeypatch.setattr(
            ws_api, "mark_session_disconnected",
            lambda db, sid: called.append(sid) or True,
        )
        ws_api._set_session_offline_if_no_ws(None, "sid", 1)
        assert called == ["sid"]

        def broken(db, sid):
            raise RuntimeError("db")

        monkeypatch.setattr(ws_api, "mark_session_disconnected", broken)
        ws_api._set_session_offline_if_no_ws(None, "sid2", 1)

    def test_validate_ws_session_failures(self, monkeypatch, db_session, user_factory):
        from app.api import ws as ws_api
        from app.crud.login_session import create_login_session

        class WS:
            def __init__(self):
                self.closed = []

            async def close(self, code=1000, reason=""):
                self.closed.append((code, reason))

        async def run_case(session_id, payload, user_id, session_obj=None):
            ws = WS()
            if session_obj is not None:
                monkeypatch.setattr(
                    ws_api, "get_session_by_session_id", lambda db, sid: session_obj
                )
            result = ws_api._validate_ws_session(
                db_session, ws, session_id, payload, user_id
            )
            await asyncio.sleep(0)
            return result, ws

        user = user_factory("Alice")
        result, ws = asyncio.run(run_case(
            "sid", {"sub": "bad"}, user.id
        ))
        assert result is False and ws.closed

        result, ws = asyncio.run(run_case("sid", {"sub": str(user.id)}, user.id))
        assert result is False and ws.closed

        session = create_login_session(
            db_session, user.id, user.username, user.nickname, "1.1.1.1", "pc"
        )
        session.is_active = False
        db_session.commit()
        result, ws = asyncio.run(run_case(
            session.session_id, {"sub": str(user.id)}, user.id, session
        ))
        assert result is False and ws.closed

        session.is_active = True
        session.expires_at = utc_now() - timedelta(seconds=1)
        db_session.commit()
        result, ws = asyncio.run(run_case(
            session.session_id, {"sub": str(user.id)}, user.id, session
        ))
        assert result is False and ws.closed

        session.expires_at = utc_now() + timedelta(hours=1)
        db_session.commit()
        with monkeypatch.context() as m:
            m.setattr(ws_api, "update_session_active", lambda *a, **k: False)
            result, ws = asyncio.run(run_case(
                session.session_id, {"sub": str(user.id)}, user.id, session
            ))
        assert result is False and ws.closed

        result, ws = asyncio.run(run_case(
            session.session_id, {"sub": str(user.id)}, user.id
        ))
        assert result is True and ws.closed == []
