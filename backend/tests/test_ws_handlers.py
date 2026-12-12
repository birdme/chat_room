"""WebSocket 业务处理器单元测试。"""
import json
from datetime import datetime

import pytest

from app.crud.room import create_room
from app.crud.private_chat import create_private_chat
from app.models.message import Message
from app.schemas.message import MessageResponse
from app.services.message_service import MessageServiceError
from app.websocket import handlers


class FakeWebSocket:
    def __init__(self):
        self.sent = []

    async def send_text(self, text):
        self.sent.append(text)

    async def close(self, code=1000, reason=""):
        pass


class FakeManager:
    def __init__(self):
        self.connections = {}
        self.personal = []
        self.room_broadcasts = []
        self.private_broadcasts = []
        self.system = []
        self.online_count_calls = []
        self.pong_calls = []
        self.notifications = []

    def get_connection(self, user_id, conn_id):
        return self.connections.get((user_id, conn_id))

    async def send_personal_message(self, message, user_id):
        self.personal.append((message, user_id))

    async def broadcast_to_room(self, message, room_id, exclude_user=None):
        self.room_broadcasts.append((message, room_id, exclude_user))

    async def broadcast_to_private_chat(self, message, chat_id, exclude_user=None):
        self.private_broadcasts.append((message, chat_id, exclude_user))

    async def broadcast_system_message(self, content, room_id=None, private_chat_id=None):
        self.system.append((content, room_id, private_chat_id))

    async def _broadcast_online_count(self, room_id):
        self.online_count_calls.append(room_id)

    def update_pong(self, user_id, conn_id=None):
        self.pong_calls.append((user_id, conn_id))
        return True

    async def send_notification(self, message, user_ids):
        self.notifications.append((message, user_ids))


@pytest.fixture
def fake_manager(monkeypatch):
    manager = FakeManager()
    monkeypatch.setattr(handlers, "manager", manager)
    return manager


@pytest.fixture
def room_context(db_session, user_factory):
    owner = user_factory("Owner")
    member = user_factory("Member")
    room = create_room(db_session, "room", "", owner.id)
    from app.crud.room import add_member_to_room

    add_member_to_room(db_session, room.id, member.id)
    return owner, member, room


@pytest.fixture
def private_context(db_session, user_factory):
    alice = user_factory("Alice")
    bob = user_factory("Bob")
    chat = create_private_chat(db_session, alice.id, bob.id)
    return alice, bob, chat


def _scope(user, room_id=None, private_chat_id=None, conn_id=1):
    return {
        "user_id": user.id,
        "room_id": room_id,
        "private_chat_id": private_chat_id,
        "username": user.username,
        "nickname": user.nickname,
        "conn_id": conn_id,
    }


async def _call(raw, user, scope, db):
    await handlers.handle_message(raw, user.id, scope, db)


def _last_payload(fake):
    return fake.personal[-1][0]


class TestDispatchAndHeartbeat:
    def test_invalid_json_and_unknown_type(self, fake_manager, db_session, user_factory):
        user = user_factory("Alice")
        ws = FakeWebSocket()
        fake_manager.connections[(user.id, 1)] = {"ws": ws}
        scope = _scope(user)

        import asyncio

        asyncio.run(_call("{bad json", user, scope, db_session))
        assert json.loads(ws.sent[-1])["type"] == "error"

        asyncio.run(_call(json.dumps({"type": "unknown"}), user, scope, db_session))
        payload = json.loads(ws.sent[-1])
        assert "未知消息类型" in payload["message"]

    def test_handler_exception_returns_error(self, fake_manager, db_session, user_factory, monkeypatch):
        user = user_factory("Alice")

        async def boom(*args, **kwargs):
            raise RuntimeError("boom")

        monkeypatch.setitem(handlers._handlers, "ping", boom)
        import asyncio

        asyncio.run(_call(json.dumps({"type": "ping"}), user, _scope(user), db_session))
        assert "消息处理失败" in _last_payload(fake_manager)["message"]

    def test_send_to_connection_missing_and_send_failure(self, fake_manager, db_session, user_factory, monkeypatch):
        user = user_factory("Alice")
        import asyncio

        asyncio.run(handlers._send_to_connection(_scope(user, conn_id=99), {"type": "x"}))
        assert fake_manager.personal == []

        class BadWS(FakeWebSocket):
            async def send_text(self, text):
                raise RuntimeError("closed")

        fake_manager.connections[(user.id, 1)] = {"ws": BadWS()}
        asyncio.run(handlers._send_to_connection(_scope(user), {"type": "x"}))

    def test_ping_and_pong(self, fake_manager, db_session, user_factory):
        user = user_factory("Alice")
        ws = FakeWebSocket()
        fake_manager.connections[(user.id, 1)] = {"ws": ws}
        import asyncio

        asyncio.run(_call(json.dumps({"type": "ping"}), user, _scope(user), db_session))
        assert fake_manager.pong_calls == [(user.id, 1)]
        assert json.loads(ws.sent[-1])["type"] == "pong"

        scope_no_conn = _scope(user, conn_id=None)
        asyncio.run(handlers._handle_ping({}, user.id, scope_no_conn, db_session))
        asyncio.run(handlers._handle_pong({}, user.id, scope_no_conn, db_session))
        assert len(fake_manager.pong_calls) == 1


class TestTypingAndRead:
    def test_typing_and_stop_typing(self, fake_manager, db_session, user_factory):
        user = user_factory("Alice")
        import asyncio

        asyncio.run(handlers._handle_typing({"room_id": 7}, user.id, _scope(user), db_session))
        assert fake_manager.room_broadcasts[-1][0]["type"] == "typing"
        assert fake_manager.room_broadcasts[-1][0]["nickname"] == user.nickname

        asyncio.run(handlers._handle_stop_typing({}, user.id, _scope(user, room_id=8), db_session))
        assert fake_manager.room_broadcasts[-1][0]["room_id"] == 8

        before = len(fake_manager.room_broadcasts)
        asyncio.run(handlers._handle_typing({}, user.id, _scope(user), db_session))
        asyncio.run(handlers._handle_stop_typing({}, user.id, _scope(user), db_session))
        assert len(fake_manager.room_broadcasts) == before

    def test_read_room_and_private(self, fake_manager, db_session, user_factory, monkeypatch):
        calls = []

        def update_read_status(db, user_id, scope, scope_id, message_id):
            calls.append((user_id, scope, scope_id, message_id))
            return True

        monkeypatch.setattr("app.crud.message.update_read_status", update_read_status)
        user = user_factory("Alice")
        import asyncio

        asyncio.run(handlers._handle_read(
            {"message_id": 3, "room_id": 5}, user.id, _scope(user), db_session
        ))
        assert calls[-1] == (user.id, "room", 5, 3)
        assert fake_manager.room_broadcasts[-1][0]["type"] == "read"

        asyncio.run(handlers._handle_read(
            {"message_id": 4, "private_chat_id": 6}, user.id, _scope(user), db_session
        ))
        assert calls[-1] == (user.id, "private", 6, 4)
        assert fake_manager.private_broadcasts[-1][0]["type"] == "read"


class TestNewMessage:
    def test_room_message_broadcasts_and_notifies(
        self, fake_manager, db_session, room_context, monkeypatch
    ):
        owner, member, room = room_context
        scope = _scope(owner, room_id=room.id)
        notified = []

        async def send_message_notification(**kwargs):
            notified.append(kwargs)

        monkeypatch.setattr(handlers, "send_message_notification", send_message_notification)
        import asyncio

        asyncio.run(_call(
            json.dumps({"type": "new_message", "content": "hello"}),
            owner, scope, db_session,
        ))
        broadcast, target_room, _ = fake_manager.room_broadcasts[-1]
        assert target_room == room.id
        assert broadcast["message"]["content"] == "hello"
        assert notified[-1]["room_id"] == room.id
        assert notified[-1]["sender_id"] == owner.id

    def test_private_message_uses_scope_chat(
        self, fake_manager, db_session, private_context, monkeypatch
    ):
        alice, bob, chat = private_context
        scope = _scope(alice, private_chat_id=chat.id)
        notified = []

        async def send_message_notification(**kwargs):
            notified.append(kwargs)

        monkeypatch.setattr(handlers, "send_message_notification", send_message_notification)
        import asyncio

        asyncio.run(_call(
            json.dumps({"type": "private_message", "content": "p2p"}),
            alice, scope, db_session,
        ))
        broadcast, target_chat, _ = fake_manager.private_broadcasts[-1]
        assert target_chat == chat.id
        assert broadcast["message"]["content"] == "p2p"
        assert notified[-1]["private_chat_id"] == chat.id

    def test_new_message_validation_errors(
        self, fake_manager, db_session, user_factory
    ):
        user = user_factory("Alice")
        import asyncio

        asyncio.run(handlers._handle_new_message(
            {"content": ""}, user.id, _scope(user), db_session
        ))
        assert "不能为空" in _last_payload(fake_manager)["message"]

        asyncio.run(handlers._handle_new_message(
            {"content": "x", "msg_type": "video"}, user.id, _scope(user), db_session
        ))
        assert "不支持的消息类型" in _last_payload(fake_manager)["message"]

        asyncio.run(handlers._handle_new_message(
            {"content": "x"}, 9999, _scope(user), db_session
        ))
        assert _last_payload(fake_manager)["message"] == "用户不存在"

    def test_new_message_service_error_and_no_scope(
        self, fake_manager, db_session, user_factory, monkeypatch
    ):
        user = user_factory("Alice")
        import asyncio

        def fail(*args, **kwargs):
            raise MessageServiceError("没有权限", "MSG_002")

        original = handlers.MessageService.send_message
        monkeypatch.setattr(handlers.MessageService, "send_message", fail)
        asyncio.run(handlers._handle_new_message(
            {"content": "x", "room_id": 1}, user.id, _scope(user), db_session
        ))
        assert _last_payload(fake_manager)["message"] == "没有权限"

        monkeypatch.setattr(handlers.MessageService, "send_message", original)
        asyncio.run(handlers._handle_new_message(
            {"content": "x"}, user.id, _scope(user), db_session
        ))
        assert "必须指定聊天室或私聊会话" == _last_payload(fake_manager)["message"]


class TestEditDeletePin:
    def _create_message(self, db_session, sender, room=None, private_chat=None, content="old"):
        msg = Message(
            room_id=room.id if room else None,
            private_chat_id=private_chat.id if private_chat else None,
            sender_id=sender.id,
            content=content,
            msg_type="text",
        )
        db_session.add(msg)
        db_session.commit()
        db_session.refresh(msg)
        return msg

    def test_edit_requires_content_and_owner(
        self, fake_manager, db_session, room_context
    ):
        owner, member, room = room_context
        msg = self._create_message(db_session, owner, room=room, content="original")
        import asyncio

        asyncio.run(handlers._handle_edit_message(
            {"message_id": msg.id, "content": ""}, owner.id, _scope(owner), db_session
        ))
        assert "不能为空" in _last_payload(fake_manager)["message"]

        asyncio.run(handlers._handle_edit_message(
            {"message_id": 9999, "content": "x"}, owner.id, _scope(owner), db_session
        ))
        assert _last_payload(fake_manager)["message"] == "消息不存在"

        asyncio.run(handlers._handle_edit_message(
            {"message_id": msg.id, "content": "hijack"}, member.id, _scope(member), db_session
        ))
        assert _last_payload(fake_manager)["message"] == "只能编辑自己的消息"

    def test_edit_room_and_private_broadcasts(
        self, fake_manager, db_session, room_context, private_context
    ):
        owner, _member, room = room_context
        alice, _bob, chat = private_context
        room_msg = self._create_message(db_session, owner, room=room, content="before")
        chat_msg = self._create_message(db_session, alice, private_chat=chat, content="p-before")
        import asyncio

        asyncio.run(handlers._handle_edit_message(
            {"message_id": room_msg.id, "content": "after"},
            owner.id, _scope(owner), db_session,
        ))
        assert fake_manager.room_broadcasts[-1][0]["type"] == "message_edited"
        assert fake_manager.room_broadcasts[-1][0]["content"] == "after"

        asyncio.run(handlers._handle_edit_message(
            {"message_id": chat_msg.id, "content": "p-after"},
            alice.id, _scope(alice), db_session,
        ))
        assert fake_manager.private_broadcasts[-1][0]["type"] == "message_edited"
        db_session.refresh(room_msg)
        assert json.loads(room_msg.edit_history)[0]["content"] == "before"

    def test_delete_message_errors_and_success(
        self, fake_manager, db_session, room_context, monkeypatch
    ):
        owner, member, room = room_context
        msg = self._create_message(db_session, owner, room=room)
        import asyncio

        asyncio.run(handlers._handle_delete_message(
            {"message_id": msg.id}, 9999, _scope(owner), db_session
        ))
        assert _last_payload(fake_manager)["message"] == "用户不存在"

        def fail(*args, **kwargs):
            raise MessageServiceError("无权删除此消息", "MSG_004")

        original = handlers.MessageService.delete_message
        monkeypatch.setattr(handlers.MessageService, "delete_message", fail)
        asyncio.run(handlers._handle_delete_message(
            {"message_id": msg.id}, member.id, _scope(member), db_session
        ))
        assert _last_payload(fake_manager)["message"] == "无权删除此消息"

        monkeypatch.setattr(handlers.MessageService, "delete_message", original)
        asyncio.run(handlers._handle_delete_message(
            {"message_id": 9999}, owner.id, _scope(owner), db_session
        ))
        assert _last_payload(fake_manager)["message"] == "消息不存在"

        asyncio.run(handlers._handle_delete_message(
            {"message_id": msg.id}, owner.id, _scope(owner), db_session
        ))
        assert fake_manager.room_broadcasts[-1][0]["type"] == "message_deleted"

    def test_delete_private_branch(
        self, fake_manager, db_session, private_context
    ):
        alice, _bob, chat = private_context
        msg = self._create_message(db_session, alice, private_chat=chat)
        import asyncio

        asyncio.run(handlers._handle_delete_message(
            {"message_id": msg.id}, alice.id, _scope(alice), db_session
        ))
        assert fake_manager.private_broadcasts[-1][0]["type"] == "message_deleted"

    def test_pin_message_errors_and_room_broadcast(
        self, fake_manager, db_session, room_context, monkeypatch
    ):
        owner, member, room = room_context
        msg = self._create_message(db_session, owner, room=room)
        import asyncio

        asyncio.run(handlers._handle_pin_message(
            {"message_id": msg.id}, owner.id, _scope(owner), db_session
        ))
        assert _last_payload(fake_manager)["message"] == "只有聊天室消息可以置顶"

        asyncio.run(handlers._handle_pin_message(
            {"message_id": msg.id, "room_id": room.id}, 9999, _scope(owner), db_session
        ))
        assert _last_payload(fake_manager)["message"] == "用户不存在"

        def fail(*args, **kwargs):
            raise MessageServiceError("无权置顶消息", "MSG_004")

        original = handlers.MessageService.pin_message
        monkeypatch.setattr(handlers.MessageService, "pin_message", fail)
        asyncio.run(handlers._handle_pin_message(
            {"message_id": msg.id, "room_id": room.id}, member.id, _scope(member), db_session
        ))
        assert _last_payload(fake_manager)["message"] == "无权置顶消息"

        monkeypatch.setattr(handlers.MessageService, "pin_message", original)
        asyncio.run(handlers._handle_pin_message(
            {"message_id": 9999, "room_id": room.id}, owner.id, _scope(owner), db_session
        ))
        assert _last_payload(fake_manager)["message"] == "消息不存在"

        asyncio.run(handlers._handle_pin_message(
            {"message_id": msg.id, "room_id": room.id}, owner.id, _scope(owner), db_session
        ))
        assert fake_manager.room_broadcasts[-1][0]["type"] == "message_pinned"

    def test_pin_broadcast_truthy_fallback_when_message_missing(
        self, fake_manager, db_session, monkeypatch
    ):
        from app.crud.room import create_room

        owner = None
        from app.models.user import User
        from app.core.security import hash_password

        owner = User(
            username="owner@example.com",
            email="owner@example.com",
            nickname="Owner",
            password_hash=hash_password("password123"),
        )
        db_session.add(owner)
        db_session.commit()
        room = create_room(db_session, "room", "", owner.id)

        monkeypatch.setattr(handlers, "get_message", lambda db, mid: None)
        monkeypatch.setattr(handlers.MessageService, "pin_message", lambda *a, **k: True)
        import asyncio

        asyncio.run(handlers._handle_pin_message(
            {"message_id": 123, "room_id": room.id}, owner.id, _scope(owner), db_session
        ))
        payload = fake_manager.room_broadcasts[-1][0]
        assert payload["is_pinned"] is True
        assert payload["pinned_by"] == owner.id


class TestJoinLeave:
    def test_join_and_leave_broadcast(self, fake_manager, db_session, user_factory):
        user = user_factory("Alice")
        import asyncio

        asyncio.run(handlers._handle_join_room(
            {"room_id": 3}, user.id, _scope(user), db_session
        ))
        assert fake_manager.system[-1][0].endswith("加入了聊天室")
        assert fake_manager.online_count_calls[-1] == 3

        asyncio.run(handlers._handle_leave_room(
            {"room_id": 3}, user.id, _scope(user), db_session
        ))
        assert fake_manager.system[-1][0].endswith("离开了聊天室")
        assert len(fake_manager.online_count_calls) == 2

    def test_join_leave_without_room_is_noop(
        self, fake_manager, db_session, user_factory
    ):
        user = user_factory("Alice")
        import asyncio

        asyncio.run(handlers._handle_join_room({}, user.id, _scope(user), db_session))
        asyncio.run(handlers._handle_leave_room({}, user.id, _scope(user), db_session))
        assert fake_manager.system == []
