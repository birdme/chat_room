"""ConnectionManager 完整分支测试。"""
import asyncio
import json

import pytest

from app.websocket.manager import ConnectionManager


class WS:
    def __init__(self, fail_close=False, fail_send=False):
        self.accepted = False
        self.sent = []
        self.closed = []
        self.fail_close = fail_close
        self.fail_send = fail_send

    async def accept(self):
        self.accepted = True

    async def send_text(self, text):
        if self.fail_send:
            raise RuntimeError("send failed")
        self.sent.append(json.loads(text))

    async def close(self, code=1000, reason=""):
        self.closed.append((code, reason))
        if self.fail_close:
            raise RuntimeError("close failed")


def _run(coro):
    return asyncio.run(coro)


async def _connect(manager, user_id, **kwargs):
    ws = kwargs.pop("ws", None) or WS()
    await manager.connect(ws, user_id, **kwargs)
    return ws


class TestCallbacksAndLifecycle:
    def test_connect_callbacks_and_failures(self):
        manager = ConnectionManager()
        events = []

        async def good(user_id, room_id, private_chat_id, nickname):
            events.append((user_id, nickname))

        async def bad(*args):
            raise RuntimeError("cb boom")

        manager.on_connect(good)
        manager.on_connect(bad)
        _run(_connect(manager, 1, room_id=5, nickname="Alice"))
        assert events == [(1, "Alice")]

    def test_disconnect_callbacks_and_failure(self):
        manager = ConnectionManager()
        events = []
        manager.on_disconnect(lambda *a: events.append(("ok",) + a))

        def bad(*args):
            raise RuntimeError("boom")

        manager.on_disconnect(bad)

        async def run():
            await _connect(manager, 1, room_id=5)
            assert manager.disconnect(1) is True

        _run(run())
        assert events[0][0] == "ok"

    def test_disconnect_without_connections(self):
        manager = ConnectionManager()
        assert manager.disconnect(999) is False

    def test_notification_and_private_registration(self):
        manager = ConnectionManager()

        async def run():
            await _connect(manager, 1)
            await _connect(manager, 2, private_chat_id=9)
            assert manager.has_notification_connection(1)
            assert manager.get_private_connections(9) == 1
            assert manager.get_private_user_ids(9) == {2}
            assert manager.get_user_private_chat(2) == 9
            assert manager.get_user_private_chat(3) is None
            assert manager.disconnect(2, private_chat_id=9) is False
            assert not manager.is_connected(2)
            assert manager.private_connections == {}

        _run(run())

    def test_room_and_private_disconnect_cleanup(self):
        manager = ConnectionManager()

        async def run():
            await _connect(manager, 1, room_id=5, private_chat_id=7)
            assert manager.disconnect(1, room_id=5, private_chat_id=7) is True
            assert manager.room_connections == {}
            assert manager.private_connections == {}

        _run(run())


class TestDisconnectMatching:
    def test_conn_id_not_found_returns_false(self):
        manager = ConnectionManager()

        async def run():
            await _connect(manager, 1, room_id=5)
            assert manager.disconnect(1, conn_id=999999) is False
            assert manager.is_connected(1)

        _run(run())

    def test_room_full_match_and_room_only(self):
        manager = ConnectionManager()

        async def run():
            first = await _connect(manager, 1, room_id=5, private_chat_id=7)
            second = await _connect(manager, 1, room_id=5)
            assert manager.disconnect(1, room_id=5, private_chat_id=7) is True
            assert manager.get_connection(1, id(first)) is None
            assert manager.get_connection(1, id(second)) is not None
            assert manager.disconnect(1, room_id=5) is False
            assert not manager.is_connected(1)

        _run(run())

    def test_single_connection_fallback(self):
        manager = ConnectionManager()

        async def run():
            await _connect(manager, 1)
            assert manager.disconnect(1, room_id=99) is False
            assert not manager.is_connected(1)

        _run(run())

    def test_no_match_returns_false(self):
        manager = ConnectionManager()

        async def run():
            await _connect(manager, 1, room_id=5)
            await _connect(manager, 1, room_id=6)
            assert manager.disconnect(1, room_id=99) is False

        _run(run())


class TestBroadcasts:
    def test_personal_send_failure_is_swallowed(self):
        manager = ConnectionManager()

        async def run():
            await _connect(manager, 1, ws=WS(fail_send=True))
            await manager.send_personal_message({"type": "x"}, 1)

        _run(run())

    def test_notification_deduplicates_users(self):
        manager = ConnectionManager()

        async def run():
            ws1 = await _connect(manager, 1)
            ws2 = await _connect(manager, 2)
            await manager.send_notification({"type": "n"}, [1, 1, 2])
            assert ws1.sent[-1]["type"] == "n"
            assert ws2.sent[-1]["type"] == "n"

        _run(run())

    def test_room_and_private_exclusion(self):
        manager = ConnectionManager()

        async def run():
            a = await _connect(manager, 1, room_id=5, private_chat_id=9)
            b = await _connect(manager, 2, room_id=5, private_chat_id=9)
            await manager.broadcast_to_room({"type": "r"}, 5, exclude_user=1)
            await manager.broadcast_to_private_chat({"type": "p"}, 9, exclude_user=2)
            assert a.sent[-1]["type"] == "p"
            assert b.sent[-1]["type"] == "r"

        _run(run())

    def test_system_message_room_private_and_extra(self):
        manager = ConnectionManager()

        async def run():
            ws = await _connect(manager, 1, room_id=5)
            await manager.broadcast_system_message(
                "hello", room_id=5, extra_data={"custom": 1}
            )
            assert ws.sent[-1]["message"]["room_id"] == 5
            assert ws.sent[-1]["message"]["custom"] == 1

            ws2 = await _connect(manager, 2, private_chat_id=9)
            await manager.broadcast_system_message("p", private_chat_id=9)
            assert ws2.sent[-1]["message"]["private_chat_id"] == 9

        _run(run())

    def test_online_count_broadcast(self):
        manager = ConnectionManager()

        async def run():
            ws = await _connect(manager, 1, room_id=5)
            before = len(ws.sent)
            await manager._broadcast_online_count(5)
            assert ws.sent[-1]["type"] == "online_count"
            assert ws.sent[-1]["count"] == 1
            assert len(ws.sent) > before

        _run(run())


class TestHeartbeat:
    def test_ensure_heartbeat_creates_once(self):
        manager = ConnectionManager()

        async def run():
            manager._ensure_heartbeat()
            task = manager._heartbeat_task
            manager._ensure_heartbeat()
            assert manager._heartbeat_task is task
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

        _run(run())

    def test_heartbeat_loop_skips_when_empty_then_checks(self, monkeypatch):
        manager = ConnectionManager()
        manager._heartbeat_interval = 0.001
        calls = []

        async def check():
            calls.append(True)
            raise asyncio.CancelledError()

        monkeypatch.setattr(manager, "_check_heartbeats_once", check)

        async def run():
            manager.active_connections[1] = [{"conn_id": 1}]
            manager.active_connections[2] = []
            task = asyncio.create_task(manager._heartbeat_loop())
            await asyncio.sleep(0.02)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

        _run(run())
        assert calls

    def test_check_heartbeats_closes_timeout_connection(self):
        manager = ConnectionManager()
        manager._pong_timeout = 1
        closed = []

        async def run():
            ws = WS()
            await _connect(manager, 1, room_id=5, ws=ws)
            manager.active_connections[1][0]["last_pong"] = 0
            await manager._check_heartbeats_once()
            assert ws.closed[-1][0] == 1001

        _run(run())
        assert not manager.is_connected(1)

    def test_check_heartbeats_skips_missing_conn_and_close_error(self):
        manager = ConnectionManager()
        manager._pong_timeout = 1

        async def run():
            ws = WS(fail_close=True)
            await _connect(manager, 1, ws=ws)
            manager.active_connections[1][0]["last_pong"] = 0
            manager.active_connections[2] = [{"conn_id": 123, "last_pong": 0}]
            original = manager.disconnect

            def remove_other(uid, conn_id=None, **kwargs):
                if uid == 2:
                    return False
                return original(uid, conn_id=conn_id, **kwargs)

            manager.disconnect = remove_other
            await manager._check_heartbeats_once()
            assert ws.closed == [(1001, "心跳超时")]
            assert 2 in manager.active_connections

        _run(run())

    def test_update_pong(self):
        manager = ConnectionManager()

        async def run():
            ws = await _connect(manager, 1)
            assert manager.update_pong(1) is None
            assert manager.update_pong(1, conn_id=999) is False
            manager.active_connections[1][0]["last_pong"] = 0
            assert manager.update_pong(1, conn_id=id(ws)) is True
            assert manager.active_connections[1][0]["last_pong"] > 0

        _run(run())


class TestQueries:
    def test_connection_queries(self):
        manager = ConnectionManager()

        async def run():
            ws = await _connect(
                manager, 1, room_id=5, username="u", nickname="n",
                client_info={"ip": "x"}, session_id="sid",
            )
            assert manager.is_connected(1)
            assert manager.has_session_connection(1, "sid")
            assert manager.has_session_connection(1, None) is False
            assert manager.get_online_session_ids() == {"sid"}
            assert manager.get_room_connections(5) == 1
            assert manager.get_room_connections(6) == 0
            assert manager.get_room_user_ids(5) == {1}
            assert manager.get_user_room(1) == 5
            assert manager.get_user_room(2) is None
            info = manager.get_user_info(1)
            assert info[0]["conn_id"] == id(ws)
            assert info[0]["client_info"] == {"ip": "x"}
            assert manager.get_user_info(2) is None
            assert manager.get_all_online_users()[0]["username"] == "u"
            assert manager.get_online_count() == 1

        _run(run())

    def test_close_all_cleans_everything(self):
        manager = ConnectionManager()

        async def run():
            ws1 = await _connect(manager, 1, room_id=5)
            ws2 = await _connect(manager, 2, private_chat_id=9)
            await manager.close_all()
            assert ws1.closed[-1][0] == 1001
            assert ws2.closed[-1][0] == 1001
            assert manager.active_connections == {}
            assert manager.room_connections == {}
            assert manager.private_connections == {}
            assert manager.notification_connections == {}

        _run(run())

    def test_close_all_tolerates_close_errors_and_pending_handlers(self):
        manager = ConnectionManager()

        async def run():
            ws = WS(fail_close=True)
            await _connect(manager, 1, ws=ws)
            await manager.close_all()
            assert manager.active_connections == {}

        _run(run())

    def test_close_all_cancels_heartbeat(self):
        manager = ConnectionManager()

        async def run():
            manager._ensure_heartbeat()
            await asyncio.sleep(0)
            task = manager._heartbeat_task
            await manager.close_all()
            assert task.cancelled() or task.done()
            assert manager._heartbeat_task is None

        _run(run())
