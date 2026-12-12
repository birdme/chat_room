"""CRUD 与服务层剩余分支的单元测试。"""
from datetime import datetime, timedelta, timezone

import pytest

from app.crud import message as message_crud
from app.crud import private_chat as private_chat_crud
from app.crud import room as room_crud
from app.crud import user as user_crud
from app.crud.login_session import (
    as_naive_utc,
    deactivate_session,
    deactivate_user_sessions,
    get_session_by_session_id,
    mark_session_disconnected,
    renew_login_session,
    sync_sessions_with_connections,
    update_session_active,
    update_session_last_seen,
)
from app.crud.room_invite import update_invite_status
from app.models.message import Message
from app.models.room import ROOM_ROLE_ADMIN, ROOM_ROLE_MEMBER
from app.models.room_invite import RoomInviteStatus
from app.services.message_service import MessageService, MessageServiceError
from app.utils.time import utc_now


@pytest.fixture
def room_context(db_session, user_factory):
    owner = user_factory("Owner")
    member = user_factory("Member")
    room = room_crud.create_room(db_session, "room", "", owner.id)
    room_crud.add_member_to_room(db_session, room.id, member.id)
    return owner, member, room


@pytest.fixture
def private_context(db_session, user_factory):
    alice = user_factory("Alice")
    bob = user_factory("Bob")
    return alice, bob, private_chat_crud.create_private_chat(
        db_session, alice.id, bob.id
    )


class TestMessageCrud:
    def test_delete_and_pin_missing(self, db_session):
        assert message_crud.delete_message(db_session, 999999) is False
        assert message_crud.pin_message(db_session, 999999) is False

    def test_delete_and_pin_existing(self, db_session, room_context):
        _, _, room = room_context
        msg = Message(room_id=room.id, sender_id=1, content="x")
        db_session.add(msg)
        db_session.commit()
        assert message_crud.pin_message(db_session, msg.id) is True
        db_session.refresh(msg)
        assert msg.is_pinned is True
        assert message_crud.delete_message(db_session, msg.id) is True
        db_session.refresh(msg)
        assert msg.is_deleted is True

    def test_update_read_status_branches(self, db_session, room_context):
        owner, member, room = room_context
        msg = Message(room_id=room.id, sender_id=owner.id, content="x")
        private_msg = Message(
            private_chat_id=999, sender_id=owner.id, content="p"
        )
        db_session.add_all([msg, private_msg])
        db_session.commit()

        assert message_crud.update_read_status(
            db_session, member.id, "invalid", room.id
        ) is False

        assert message_crud.update_read_status(
            db_session, member.id, "room", room.id, message_id=msg.id
        ) is True
        db_session.refresh(msg)
        assert str(member.id) in msg.read_users
        assert message_crud.update_read_status(
            db_session, member.id, "room", room.id, message_id=msg.id
        ) is False

        assert message_crud.update_read_status(
            db_session, member.id, "private", 999, message_id=private_msg.id
        ) is True

    def test_update_read_status_bad_json(self, db_session, room_context):
        owner, member, room = room_context
        msg = Message(
            room_id=room.id, sender_id=owner.id, content="x", read_users="bad"
        )
        db_session.add(msg)
        db_session.commit()
        assert message_crud.update_read_status(
            db_session, member.id, "room", room.id
        ) is True
        db_session.refresh(msg)
        assert msg.read_users == f"[{member.id}]"


class TestPrivateChatCrud:
    def test_missing_and_delete(self, db_session):
        assert private_chat_crud.is_private_chat_participant(
            db_session, 999999, 1
        ) is False
        assert private_chat_crud.delete_private_chat(db_session, 999999) is False

    def test_list_and_delete(self, db_session, private_context):
        alice, bob, chat = private_context
        assert {c.id for c in private_chat_crud.get_user_private_chats(
            db_session, alice.id
        )} == {chat.id}
        assert private_chat_crud.delete_private_chat(db_session, chat.id) is True
        assert private_chat_crud.get_private_chat(db_session, chat.id) is None


class TestRoomCrud:
    def test_counts(self, db_session, room_context):
        _, _, room = room_context
        assert room_crud.count_rooms(db_session) >= 1
        assert room_crud.count_rooms(db_session, active_only=False) >= 1
        assert room_crud.get_room_member_counts(db_session, []) == {}
        assert room_crud.get_room_member_counts(db_session, [room.id])[room.id] == 2

    def test_missing_room_branches(self, db_session):
        assert room_crud.update_room(db_session, 999999, name="x") is None
        assert room_crud.add_member_to_room(db_session, 999999, 1) is False
        assert room_crud.is_room_admin(db_session, 999999, 1) is False
        assert room_crud.get_room_members(db_session, 999999) == []
        assert room_crud.get_room_member_rows(db_session, 999999) == []

    def test_add_member_invalid_role_and_full(self, db_session, user_factory):
        owner = user_factory("Owner")
        room = room_crud.create_room(db_session, "full", "", owner.id, max_members=1)
        with pytest.raises(ValueError):
            room_crud.add_member_to_room(db_session, room.id, owner.id, role="bad")
        other = user_factory("Other")
        assert room_crud.add_member_to_room(db_session, room.id, other.id) is False

    def test_set_role_invalid_and_missing(self, db_session, room_context):
        _, member, room = room_context
        with pytest.raises(ValueError):
            room_crud.set_room_member_role(db_session, room.id, member.id, "bad")
        assert room_crud.set_room_member_role(
            db_session, room.id, 999999, ROOM_ROLE_ADMIN
        ) is False

    def test_get_member_rows_owner_role_override(self, db_session, room_context):
        owner, _, room = room_context
        room_crud.set_room_member_role(db_session, room.id, owner.id, ROOM_ROLE_MEMBER)
        rows = room_crud.get_room_member_rows(db_session, room.id)
        founder = next(r for r in rows if r["id"] == owner.id)
        assert founder["role"] == "founder"


class TestUserCrud:
    def test_search_and_count(self, db_session, user_factory):
        user_factory("Alice")
        user_factory("Bob")
        assert len(user_crud.get_users(db_session, keyword="Ali")) == 1
        assert user_crud.count_users(db_session, keyword="Ali") == 1
        assert user_crud.count_users(db_session) >= 2

    def test_update_missing_and_password(self, db_session, user_factory):
        assert user_crud.update_user(db_session, 999999, nickname="x") is None
        user = user_factory("Alice")
        user_crud.update_user(db_session, user.id, password="newpass123")
        assert user_crud.authenticate_user(
            db_session, email=user.email, password="newpass123"
        ).id == user.id

    def test_authenticate_branches(self, db_session, user_factory):
        user = user_factory("Alice")
        assert user_crud.authenticate_user(db_session, email="") is None
        assert user_crud.authenticate_user(
            db_session, username="wrong", email=user.email, password="password123"
        ) is None
        assert user_crud.authenticate_user(
            db_session, email="missing@example.com", password="x"
        ) is None
        assert user_crud.update_last_login(db_session, 999999) is None


class TestLoginSessionCrud:
    def test_as_naive_utc(self):
        assert as_naive_utc(None) is None
        aware = datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=8)))
        assert as_naive_utc(aware) == datetime(2025, 12, 31, 16)

    def test_sync_force_offline(self, db_session, user_factory):
        from app.crud.login_session import create_login_session

        user = user_factory("Alice")
        first = create_login_session(
            db_session, user.id, user.username, user.nickname, "10.0.0.1", "pc"
        )
        second = create_login_session(
            db_session, user.id, user.username, user.nickname, "10.0.0.2", "pc"
        )
        assert sync_sessions_with_connections(
            db_session, set(), force_offline=True
        ) == 2
        assert not first.is_active and not second.is_active

    def test_sync_grace_reference_none_and_expired(
        self, db_session, user_factory
    ):
        from app.crud.login_session import create_login_session

        user = user_factory("Alice")
        no_reference = create_login_session(
            db_session, user.id, user.username, user.nickname, "10.0.0.1", "pc"
        )
        no_reference.last_seen_at = None
        no_reference.last_disconnected_at = None
        expired = create_login_session(
            db_session, user.id, user.username, user.nickname, "10.0.0.2", "pc"
        )
        expired.expires_at = utc_now() - timedelta(seconds=1)
        db_session.commit()
        assert sync_sessions_with_connections(
            db_session, set(), offline_grace_seconds=999999
        ) == 2

    def test_deactivate_and_update_helpers(self, db_session, user_factory):
        from app.crud.login_session import create_login_session

        user = user_factory("Alice")
        session = create_login_session(
            db_session, user.id, user.username, user.nickname, "10.0.0.1", "pc"
        )
        assert update_session_last_seen(db_session, "missing") is False
        assert mark_session_disconnected(db_session, "missing") is False
        assert update_session_active(db_session, "missing", user.id) is False
        assert deactivate_session(db_session, "missing") is False
        assert get_session_by_session_id(db_session, "missing") is None

        assert update_session_active(db_session, session.session_id, user.id) is True
        assert update_session_last_seen(db_session, session.session_id) is True
        assert mark_session_disconnected(
            db_session, session.session_id, user.id + 1
        ) is False
        assert mark_session_disconnected(
            db_session, session.session_id, user.id
        ) is True

        assert deactivate_user_sessions(db_session, 999999) is False
        assert deactivate_session(db_session, session.session_id) is True
        assert update_session_active(db_session, session.session_id, user.id) is False

    def test_update_session_active_expired_and_renew(self, db_session, user_factory):
        from app.crud.login_session import create_login_session

        user = user_factory("Alice")
        session = create_login_session(
            db_session, user.id, user.username, user.nickname, "10.0.0.1", "pc"
        )
        session.expires_at = utc_now() - timedelta(seconds=1)
        db_session.commit()
        assert update_session_active(db_session, session.session_id, user.id) is False

        session2 = create_login_session(
            db_session, user.id, user.username, user.nickname, "10.0.0.2", "pc"
        )
        assert renew_login_session(db_session, "missing", user.id) is None
        assert renew_login_session(
            db_session, session2.session_id, user.id, timedelta(minutes=5)
        ) is not None

        session2.is_active = False
        db_session.commit()
        assert renew_login_session(db_session, session2.session_id, user.id) is None

        session3 = create_login_session(
            db_session, user.id, user.username, user.nickname, "10.0.0.3", "pc"
        )
        session3.expires_at = utc_now() - timedelta(seconds=1)
        db_session.commit()
        assert renew_login_session(db_session, session3.session_id, user.id) is None


class TestInviteCrud:
    def test_update_missing(self, db_session):
        assert update_invite_status(
            db_session, 999999, RoomInviteStatus.ACCEPTED
        ) is None


class TestMessageService:
    def test_send_room_and_private(self, db_session, room_context, private_context):
        from app.schemas.message import MessageCreate

        owner, _, room = room_context
        alice, _, chat = private_context
        room_resp = MessageService.send_message(
            db_session, MessageCreate(room_id=room.id, content="hello"), owner
        )
        assert room_resp.content == "hello"
        private_resp = MessageService.send_message(
            db_session, MessageCreate(private_chat_id=chat.id, content="p2p"), alice
        )
        assert private_resp.private_chat_id == chat.id

    def test_send_errors(self, db_session, user_factory, room_context):
        from app.schemas.message import MessageCreate

        owner, _, room = room_context
        outsider = user_factory("Outsider")
        with pytest.raises(MessageServiceError) as missing:
            MessageService.send_message(
                db_session, MessageCreate(room_id=999999, content="x"), owner
            )
        assert missing.value.error_code == "MSG_001"
        with pytest.raises(MessageServiceError):
            MessageService.send_message(
                db_session, MessageCreate(room_id=room.id, content="x"), outsider
            )
        with pytest.raises(MessageServiceError):
            MessageService.send_message(
                db_session, MessageCreate(private_chat_id=999999, content="x"), owner
            )
        with pytest.raises(MessageServiceError):
            MessageService.send_message(
                db_session, MessageCreate(content="x"), owner
            )

    def test_get_messages_and_search(self, db_session, room_context):
        from app.schemas.message import MessageCreate

        owner, member, room = room_context
        MessageService.send_message(
            db_session, MessageCreate(room_id=room.id, content="needle"), owner
        )
        messages = MessageService.get_messages(db_session, room.id, member)
        assert messages[0].content == "needle"
        results, total = MessageService.search(
            db_session, room.id, member, keyword="needle"
        )
        assert total == 1
        with pytest.raises(MessageServiceError):
            MessageService.get_messages(db_session, 999999, member)

    def test_pin_and_delete_paths(self, db_session, room_context):
        from app.schemas.message import MessageCreate

        owner, member, room = room_context
        msg = MessageService.send_message(
            db_session, MessageCreate(room_id=room.id, content="x"), owner
        )
        assert MessageService.pin_message(db_session, msg.id, owner) is True
        with pytest.raises(MessageServiceError):
            MessageService.pin_message(db_session, msg.id, member)
        assert MessageService.delete_message(db_session, msg.id, owner) is True
        with pytest.raises(MessageServiceError):
            MessageService.delete_message(db_session, 999999, owner)
