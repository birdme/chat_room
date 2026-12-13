"""应用工厂、配置、安全、数据库、中间件、心跳与文件锁的单元测试。"""
import asyncio
import importlib
import sqlite3
import sys
import time
import types
import warnings

import pytest
from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import Response

import app as app_package
import app.core.middleware as middleware_module
import app.database as database
import app.utils.file_lock as file_lock_module
from app.core.config import Settings, settings
from app.core.security import (
    create_access_token,
    get_current_active_user,
    get_current_session_id,
    get_current_user,
)
from app.services.file_service import FileServiceError
from app.services.message_service import MessageServiceError
from app.services.room_service import RoomServiceError
from app.utils.file_lock import FileLock, lock_file
from app.websocket.heartbeat import HeartbeatConfig, HeartbeatMonitor


def _request(path="/api/test", method="GET", client=("127.0.0.1", 1)):
    return Request({
        "type": "http",
        "method": method,
        "path": path,
        "headers": [],
        "query_string": b"",
        "client": client,
        "server": ("testserver", 80),
        "scheme": "http",
    })


class TestSettings:
    def test_validator_accepts_defaults(self):
        assert Settings().WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS > 0

    def test_validator_rejections(self):
        with pytest.raises(ValueError, match="HEARTBEAT_INTERVAL"):
            Settings(
                WEBSOCKET_HEARTBEAT_INTERVAL_SECONDS=60,
                WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS=60,
            )
        with pytest.raises(ValueError, match="CHECK_INTERVAL"):
            Settings(
                WEBSOCKET_HEARTBEAT_CHECK_INTERVAL_SECONDS=61,
                WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS=60,
            )
        with pytest.raises(ValueError, match="RECONNECT_INTERVAL"):
            Settings(
                WEBSOCKET_RECONNECT_INTERVAL_SECONDS=60,
                WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS=60,
            )
        with pytest.raises(ValueError, match="OFFLINE_GRACE"):
            Settings(
                OFFLINE_GRACE_SECONDS=60,
                WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS=60,
            )


class TestSecurity:
    def test_password_and_token_helpers(self, user_factory, db_session):
        from app.core.security import hash_password, verify_password

        user = user_factory("Alice")
        hashed = hash_password("password123")
        assert verify_password("password123", hashed)
        assert not verify_password("wrong", hashed)

        assert get_current_user(None, db_session) is None
        assert get_current_session_id(None) is None
        assert get_current_session_id("bad-token") is None

        token = create_access_token({"sub": user.id})
        assert get_current_user(token, db_session).id == user.id
        assert get_current_session_id(token) is None

    def test_current_user_branches(self, db_session, user_factory):
        from app.models.login_session import LoginSession

        user = user_factory("Alice")
        missing_sub = create_access_token({"foo": "bar"})
        assert get_current_user(missing_sub, db_session) is None
        non_int = create_access_token({"sub": "abc"})
        assert get_current_user(non_int, db_session) is None
        missing_user = create_access_token({"sub": "999999"})
        assert get_current_user(missing_user, db_session) is None

        token = create_access_token({"sub": str(user.id), "session_id": "sid"})
        assert get_current_user(token, db_session) is None

        session = LoginSession(
            session_id="sid",
            user_id=user.id,
            username=user.username,
            nickname=user.nickname,
            is_active=True,
        )
        db_session.add(session)
        db_session.commit()
        assert get_current_user(token, db_session).id == user.id
        session.is_active = False
        db_session.commit()
        assert get_current_user(token, db_session) is None

    def test_current_active_user(self, user_factory):
        assert get_current_active_user(user_factory("Alice")).is_active is True
        with pytest.raises(HTTPException) as missing:
            get_current_active_user(None)
        assert missing.value.status_code == 401
        with pytest.raises(HTTPException) as inactive:
            get_current_active_user(user_factory("Disabled", is_active=False))
        assert inactive.value.status_code == 403


class TestDatabaseHelpers:
    def test_get_db_closes_session(self, monkeypatch):
        closed = []

        class Session:
            def close(self):
                closed.append(True)

        monkeypatch.setattr(database, "SessionLocal", lambda: Session())
        generator = database.get_db()
        assert isinstance(next(generator), Session)
        with pytest.raises(StopIteration):
            next(generator)
        assert closed == [True]

    def test_missing_tables_are_noop(self, monkeypatch, tmp_path):
        from sqlalchemy import create_engine

        engine = create_engine(f"sqlite:///{tmp_path / 'empty.db'}")
        monkeypatch.setattr(database, "engine", engine)
        database._ensure_sqlite_login_session_columns()
        database._ensure_sqlite_room_member_role()

    def test_adds_missing_columns_and_backfills_founder(self, monkeypatch, tmp_path):
        from sqlalchemy import create_engine

        db_path = tmp_path / "legacy.db"
        engine = create_engine(f"sqlite:///{db_path}")
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "CREATE TABLE login_sessions (id INTEGER PRIMARY KEY)"
            )
            conn.exec_driver_sql(
                "CREATE TABLE rooms (id INTEGER PRIMARY KEY, owner_id INTEGER)"
            )
            conn.exec_driver_sql(
                "CREATE TABLE room_members (room_id INTEGER, user_id INTEGER)"
            )
            conn.exec_driver_sql("INSERT INTO rooms (id, owner_id) VALUES (1, 7)")
            conn.exec_driver_sql(
                "INSERT INTO room_members (room_id, user_id) VALUES (1, 7)"
            )
        monkeypatch.setattr(database, "engine", engine)
        database._ensure_sqlite_login_session_columns()
        database._ensure_sqlite_room_member_role()
        database._ensure_sqlite_login_session_columns()
        database._ensure_sqlite_room_member_role()

        connection = sqlite3.connect(db_path)
        try:
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(login_sessions)")
            }
            assert {"last_seen_at", "last_disconnected_at"} <= columns
            role = connection.execute(
                "SELECT role FROM room_members WHERE user_id=7"
            ).fetchone()[0]
            assert role == "founder"
        finally:
            connection.close()

    def test_init_db_calls_migrations(self, monkeypatch):
        calls = []
        monkeypatch.setattr(database.Base.metadata, "create_all", lambda bind: calls.append("create"))
        monkeypatch.setattr(database, "_ensure_sqlite_login_session_columns", lambda: calls.append("login"))
        monkeypatch.setattr(database, "_ensure_sqlite_room_member_role", lambda: calls.append("role"))
        database.init_db()
        assert calls == ["create", "login", "role"]


class TestMiddleware:
    def test_request_log(self):
        middleware = middleware_module.RequestLogMiddleware(app=None)
        response = asyncio.run(middleware.dispatch(_request(), lambda request: _response()))
        assert response.status_code == 200

    def test_rate_limit_disabled(self, monkeypatch):
        monkeypatch.setattr(middleware_module.settings, "RATE_LIMIT_ENABLED", False)
        middleware = middleware_module.RateLimitMiddleware(app=None)
        assert asyncio.run(middleware.dispatch(_request(), lambda r: _response())).status_code == 200

    def test_rate_limit_allows_then_blocks(self, monkeypatch):
        monkeypatch.setattr(middleware_module.settings, "RATE_LIMIT_ENABLED", True)
        middleware = middleware_module.RateLimitMiddleware(app=None)
        middleware.LIMITS = {"/api/": (1, 60)}
        first = asyncio.run(middleware.dispatch(_request(), lambda r: _response()))
        second = asyncio.run(middleware.dispatch(_request(), lambda r: _response()))
        assert first.status_code == 200
        assert second.status_code == 429

    def test_rate_limit_cleanup(self):
        middleware = middleware_module.RateLimitMiddleware(app=None)
        now = time.time()
        middleware._records["old"] = [now - 1000]
        middleware._records["fresh"] = [now]
        middleware._last_cleanup = 0
        middleware._maybe_cleanup(now)
        assert "old" not in middleware._records
        assert "fresh" in middleware._records
        assert middleware._last_cleanup == now

    def test_rate_limit_cleanup_skips_recent(self):
        middleware = middleware_module.RateLimitMiddleware(app=None)
        now = time.time()
        middleware._last_cleanup = now - 1
        middleware._records["fresh"] = [now]
        middleware._maybe_cleanup(now)
        assert middleware._last_cleanup == now - 1

    def test_global_exception_http(self):
        middleware = middleware_module.GlobalExceptionMiddleware(app=None)

        async def raise_http(request):
            raise HTTPException(status_code=418, detail="teapot")

        response = asyncio.run(middleware.dispatch(_request(), raise_http))
        assert response.status_code == 418

    @pytest.mark.parametrize("exc,status", [
        (MessageServiceError("不存在", "MSG_003"), 404),
        (RoomServiceError("无权访问", "ROOM_003"), 403),
        (FileServiceError("聊天室已满", "FILE_001"), 409),
        (RoomServiceError("未知错误", ""), 400),
    ])
    def test_global_exception_app_errors(self, exc, status):
        middleware = middleware_module.GlobalExceptionMiddleware(app=None)

        async def raise_app(request):
            raise exc

        response = asyncio.run(middleware.dispatch(_request(), raise_app))
        assert response.status_code == status

    def test_global_exception_500(self):
        middleware = middleware_module.GlobalExceptionMiddleware(app=None)

        async def raise_unknown(request):
            raise RuntimeError("boom")

        response = asyncio.run(middleware.dispatch(_request(), raise_unknown))
        assert response.status_code == 500

    @pytest.mark.parametrize(
        "path,no_cache",
        [
            ("/", True),
            ("/index.html", True),
            ("/sw.js", True),
            ("/manifest.webmanifest", True),
            ("/assets/index-abc.js", "immutable"),
        ],
    )
    def test_frontend_cache_headers(self, path, no_cache):
        middleware = middleware_module.FrontendCacheMiddleware(app=None)

        response = asyncio.run(
            middleware.dispatch(_request(path), lambda request: _response())
        )

        if no_cache is True:
            assert response.headers["cache-control"] == "no-cache, no-store, must-revalidate"
        elif no_cache == "immutable":
            assert response.headers["cache-control"] == "public, max-age=31536000, immutable"
        else:
            assert "cache-control" not in response.headers


async def _response():
    return Response(status_code=200)


class TestAppFactoryAndLifespan:
    def test_health_and_main_import(self, client):
        assert client.get("/api/health").json()["status"] == "ok"
        import app.main as main_module
        assert main_module.app.title == settings.PROJECT_NAME

    def test_deprecated_manager_import(self):
        import app.core.websocket_manager as legacy

        assert legacy.manager is not None

    def test_frontend_entry_files_are_not_strongly_cached(self, monkeypatch, tmp_path):
        from fastapi.testclient import TestClient

        (tmp_path / "index.html").write_text("<!doctype html><div id=app></div>", encoding="utf-8")
        (tmp_path / "sw.js").write_text("self.addEventListener('fetch', () => {})", encoding="utf-8")
        (tmp_path / "manifest.webmanifest").write_text("{}", encoding="utf-8")

        monkeypatch.setattr(settings, "SERVE_FRONTEND", True)
        monkeypatch.setattr(settings, "FRONTEND_DIST", str(tmp_path))
        application = app_package.create_app()
        test_client = TestClient(application)
        try:
            for path in ("/", "/sw.js", "/manifest.webmanifest"):
                response = test_client.get(path)
                assert response.status_code == 200
                assert response.headers["cache-control"] == "no-cache, no-store, must-revalidate"
        finally:
            test_client.close()

    def test_cleanup_task_disabled(self, monkeypatch):
        monkeypatch.setattr(settings, "AUTO_CLEANUP_ENABLED", False)
        asyncio.run(app_package._cleanup_task())

    def test_cleanup_task_enabled(self, monkeypatch):
        called = []
        monkeypatch.setattr(settings, "AUTO_CLEANUP_ENABLED", True)
        from app.services.cleanup_service import CleanupService
        monkeypatch.setattr(CleanupService, "run_cleanup_loop",
                            lambda: _record(called, "cleanup"))
        asyncio.run(app_package._cleanup_task())
        assert called == ["cleanup"]

    def test_session_sync_loop(self, monkeypatch):
        counts = []
        sleeps = []

        class DB:
            def close(self):
                counts.append("closed")

        async def fake_sleep(seconds):
            sleeps.append(seconds)
            if len(sleeps) > 1:
                raise asyncio.CancelledError()

        monkeypatch.setattr(settings, "SESSION_SYNC_INTERVAL_SECONDS", 1)
        monkeypatch.setattr(app_package, "SessionLocal", lambda: DB())
        monkeypatch.setattr(app_package, "sync_sessions_with_connections",
                            lambda db, online: counts.append("sync") or 2)
        monkeypatch.setattr(app_package.asyncio, "sleep", fake_sleep)
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(app_package._session_sync_loop())
        assert "sync" in counts and "closed" in counts

    def test_session_sync_loop_logs_error(self, monkeypatch):
        calls = []

        async def fake_sleep(_):
            calls.append(1)
            if calls:
                raise asyncio.CancelledError()

        def broken():
            raise RuntimeError("db down")

        monkeypatch.setattr(app_package.asyncio, "sleep", fake_sleep)
        monkeypatch.setattr(app_package, "SessionLocal", broken)
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(app_package._session_sync_loop())

    def test_lifespan_success(self, monkeypatch):
        events = []

        class DB:
            def close(self):
                events.append("close")

        async def fake_cleanup():
            return None

        async def fake_sync():
            return None

        async def fake_close_all():
            events.append("close_all")

        monkeypatch.setattr(app_package, "init_db", lambda: events.append("init"))
        monkeypatch.setattr(app_package, "SessionLocal", lambda: DB())
        monkeypatch.setattr(app_package, "sync_sessions_with_connections",
                            lambda db, online, force_offline=False: 1)
        monkeypatch.setattr(app_package, "_cleanup_task", fake_cleanup)
        monkeypatch.setattr(app_package, "_session_sync_loop", fake_sync)
        monkeypatch.setattr(app_package.manager, "close_all", fake_close_all)

        async def run():
            async with app_package.lifespan(None):
                events.append("body")

        asyncio.run(run())
        assert "init" in events and "body" in events and "close_all" in events

    def test_lifespan_startup_and_shutdown_errors(self, monkeypatch):
        events = []

        def broken_session():
            raise RuntimeError("db down")

        async def close_all():
            events.append("close_all")

        async def noop():
            return None

        monkeypatch.setattr(app_package, "init_db", lambda: events.append("init"))
        monkeypatch.setattr(app_package, "SessionLocal", broken_session)
        monkeypatch.setattr(app_package, "_cleanup_task", noop)
        monkeypatch.setattr(app_package, "_session_sync_loop", noop)
        monkeypatch.setattr(app_package.manager, "close_all", close_all)

        async def run():
            async with app_package.lifespan(None):
                events.append("body")

        asyncio.run(run())
        assert "body" in events and "close_all" in events

    def test_static_mount_when_upload_dir_exists(self, monkeypatch, tmp_path):
        monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
        application = app_package.create_app()
        assert any(getattr(route, "name", "") == "static" for route in application.routes)


async def _record(calls, value):
    calls.append(value)


class TestHeartbeatMonitor:
    def test_config_defaults_and_custom(self):
        config = HeartbeatConfig(interval=3, timeout=9, enabled=False)
        assert config.interval == 3
        assert config.timeout == 9
        assert config.enabled is False

    def test_start_disabled(self):
        monitor = HeartbeatMonitor(HeartbeatConfig(enabled=False))
        asyncio.run(monitor.start())
        assert monitor.is_running is False

    def test_start_stop_and_duplicate(self, monkeypatch):
        monitor = HeartbeatMonitor(HeartbeatConfig(interval=0, timeout=1))

        async def fast_loop():
            while True:
                await asyncio.sleep(0)

        monkeypatch.setattr(monitor, "_loop", fast_loop)

        async def run():
            await monitor.start()
            assert monitor.is_running is True
            await monitor.start()
            await monitor.stop()
            assert monitor.is_running is False

        asyncio.run(run())

    def test_stop_without_task(self):
        monitor = HeartbeatMonitor(HeartbeatConfig())
        asyncio.run(monitor.stop())
        assert monitor.is_running is False

    def test_loop_restarts_manager_heartbeat(self, monkeypatch):
        heartbeat_mod = importlib.import_module("app.websocket.heartbeat")
        real_manager = heartbeat_mod.manager
        monitor = HeartbeatMonitor(HeartbeatConfig(interval=0.001, timeout=5))
        monitor._running = True
        restarted = []

        class DoneTask:
            def done(self):
                return True

        class FakeManager:
            _heartbeat_task = DoneTask()
            _heartbeat_interval = None
            _pong_timeout = None

            def _ensure_heartbeat(self):
                restarted.append(True)

        monkeypatch.setattr(heartbeat_mod, "manager", FakeManager())

        async def run():
            monitor._task = asyncio.create_task(monitor._loop())
            await asyncio.sleep(0.02)
            monitor._running = False
            monitor._task.cancel()
            try:
                await monitor._task
            except asyncio.CancelledError:
                pass

        asyncio.run(run())
        assert restarted


class TestFileLock:
    def test_context_and_decorator(self, tmp_path):
        lock_path = str(tmp_path / "lock" / "a.lock")
        with FileLock(lock_path, timeout=1) as lock:
            assert lock._fd is not None
        assert lock._fd is None

        calls = []

        @lock_file(str(tmp_path / "decorator.lock"), timeout=1)
        def target(value):
            calls.append(value)
            return value + 1

        assert target(1) == 2
        assert calls == [1]

    def test_locked_context_manager(self, tmp_path):
        lock = FileLock(str(tmp_path / "locked.lock"), timeout=1)
        with lock.locked():
            assert lock._fd is not None
        assert lock._fd is None

    def test_timeout_and_fd_cleanup(self, monkeypatch, tmp_path):
        times = iter([0, 100])
        monkeypatch.setattr(file_lock_module.time, "time", lambda: next(times))
        monkeypatch.setattr(file_lock_module.os, "open",
                            lambda *a, **k: (_ for _ in ()).throw(OSError("busy")))
        with pytest.raises(TimeoutError):
            FileLock(str(tmp_path / "x.lock"), timeout=1).acquire()

    def test_posix_branches(self, monkeypatch, tmp_path):
        calls = []
        file_lock_module.fcntl = types.SimpleNamespace(
            LOCK_EX=1, LOCK_NB=2, LOCK_UN=4,
            flock=lambda fd, op: calls.append((fd, op)),
        )
        monkeypatch.setattr(file_lock_module.os, "name", "posix")
        with FileLock(str(tmp_path / "posix.lock"), timeout=1) as lock:
            assert lock._fd is not None
        assert calls and calls[-1][1] == 4

    def test_fcntl_import_branch(self, monkeypatch):
        fake_fcntl = types.SimpleNamespace(
            LOCK_EX=1, LOCK_NB=2, LOCK_UN=4, flock=lambda *a: None,
        )
        monkeypatch.setitem(sys.modules, "fcntl", fake_fcntl)
        monkeypatch.setattr(file_lock_module.os, "name", "posix")
        reloaded = importlib.reload(file_lock_module)
        assert reloaded.fcntl is fake_fcntl

    def test_release_tolerates_os_error(self):
        lock = FileLock("x")
        lock._fd = 999999
        lock.release()
        assert lock._fd is None
