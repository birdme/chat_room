import time
from pathlib import Path
import sys
import asyncio

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.websocket.manager import ConnectionManager


class FakeWebSocket:
    async def accept(self):
        pass

    async def send_text(self, text):
        pass

    async def close(self, code=1000, reason=""):
        pass


def test_heartbeat_timeout_only_removes_stale_connection():
    manager = ConnectionManager()
    user_id = 42
    first = FakeWebSocket()
    second = FakeWebSocket()
    first_conn_id = id(first)
    second_conn_id = id(second)

    async def run_connects():
        await manager.connect(
            first, user_id, room_id=7, username="alice", nickname="alice"
        )
        await manager.connect(
            second, user_id, room_id=7, username="alice", nickname="alice"
        )

    asyncio.run(run_connects())

    stale_last_pong = time.time() - 61
    manager.active_connections[user_id][1]["last_pong"] = stale_last_pong

    manager.update_pong(user_id, conn_id=first_conn_id)
    assert manager.active_connections[user_id][0]["last_pong"] > stale_last_pong
    assert manager.active_connections[user_id][1]["last_pong"] == stale_last_pong

    async def run_heartbeat_once():
        await manager._check_heartbeats_once()

    asyncio.run(run_heartbeat_once())

    assert [conn["conn_id"] for conn in manager.active_connections[user_id]] == [first_conn_id]


def test_connected_welcome_includes_scope_conn_id():
    """房间/私聊欢迎消息必须携带服务端连接 ID，前端心跳才能消费真实值。"""
    import inspect

    from app.api import ws

    source = inspect.getsource(ws._handle_ws_connection)
    welcome_source = source.split("welcome = {", 1)[1].split("}", 1)[0]
    assert '"conn_id": id(websocket)' in welcome_source


def test_realtime_timing_settings_are_centralized_and_ordered():
    from app.core.config import settings
    from app.websocket.manager import ConnectionManager

    manager = ConnectionManager()

    assert manager._heartbeat_interval == settings.WEBSOCKET_HEARTBEAT_CHECK_INTERVAL_SECONDS
    assert manager._pong_timeout == settings.WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS
    assert (
        settings.WEBSOCKET_RECONNECT_INTERVAL_SECONDS
        < settings.WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS
        < settings.OFFLINE_GRACE_SECONDS + settings.SESSION_SYNC_INTERVAL_SECONDS
    )


def test_online_session_ids_ignore_legacy_connections():
    manager = ConnectionManager()
    legacy = FakeWebSocket()
    modern = FakeWebSocket()

    async def run_connects():
        await manager.connect(legacy, 42, session_id=None)
        await manager.connect(modern, 42, room_id=7, session_id="session-42")

    asyncio.run(run_connects())

    assert manager.get_online_session_ids() == {"session-42"}


def test_close_all_waits_for_connection_handler_finally():
    manager = ConnectionManager()
    disconnected = False

    class ControlledWebSocket:
        def __init__(self):
            self.closed = asyncio.Event()

        async def accept(self):
            pass

        async def send_text(self, text):
            pass

        async def close(self, code=1000, reason=""):
            self.closed.set()

        async def receive_text(self):
            await self.closed.wait()
            raise Exception("connection closed")

    websocket = ControlledWebSocket()

    async def handler():
        nonlocal disconnected
        await manager.connect(websocket, 42, session_id="session-42")
        try:
            await websocket.receive_text()
        finally:
            manager.disconnect(42, conn_id=id(websocket))
            disconnected = True

    async def run():
        task = asyncio.create_task(handler())
        await asyncio.sleep(0)
        assert manager.active_connections[42]
        await manager.close_all()
        assert task.done()
        assert disconnected is True
        assert 42 not in manager.active_connections

    asyncio.run(run())
