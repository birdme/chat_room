"""
主应用工厂
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import asyncio
import logging
import os

from app.core.config import settings
from app.database import init_db, SessionLocal
from app.crud.login_session import sync_sessions_with_connections
from app.websocket.manager import manager
from app.api import auth_router, room_router, message_router, ws_router, private_router, sessions_router
from app.core.middleware import (
    RequestLogMiddleware,
    RateLimitMiddleware,
    GlobalExceptionMiddleware,
    FrontendCacheMiddleware,
)
from app.services.cleanup_service import CleanupService

logger = logging.getLogger(__name__)


async def _cleanup_task():
    """启动清理后台任务"""
    if settings.AUTO_CLEANUP_ENABLED:
        logger.info(f"[cleanup] 自动清理已启用，每 {settings.CLEANUP_CHECK_INTERVAL_HOURS} 小时检查一次")
        await CleanupService.run_cleanup_loop()
    else:
        logger.info("[cleanup] 自动清理已禁用")


async def _session_sync_loop():
    """定期将“无实时连接且超过最后断开宽限期”的登录会话置为离线。"""
    while True:
        await asyncio.sleep(settings.SESSION_SYNC_INTERVAL_SECONDS)
        try:
            db = SessionLocal()
            try:
                stale_count = sync_sessions_with_connections(
                    db,
                    manager.get_online_session_ids(),
                )
                if stale_count:
                    logger.info(f"[sessions] 清理无实时连接的活跃会话: {stale_count}")
            finally:
                db.close()
        except Exception as exc:
            logger.warning(f"[sessions] 同步活跃会话失败: {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时：初始化数据库
    init_db()
    # 后端重启后，内存里的 WS 连接已清空；数据库中残留的 active 会话
    # 若没有可在重连窗口内恢复的连接，将由启动同步按宽限期处理。
    try:
        db = SessionLocal()
        try:
            stale_count = sync_sessions_with_connections(db, set())
            if stale_count:
                logger.info(f"[sessions] 启动时清理无实时连接的活跃会话: {stale_count}")
        finally:
            db.close()
    except Exception as exc:
        logger.warning(f"[sessions] 启动清理活跃会话失败: {exc}")
    # 启动清理后台任务
    task = asyncio.create_task(_cleanup_task())
    session_task = asyncio.create_task(_session_sync_loop())
    yield
    # 关闭时：取消后台任务，并等待 WS 连接清理完成
    task.cancel()
    session_task.cancel()
    await manager.close_all()
    for current_task in (task, session_task):
        try:
            await current_task
        except asyncio.CancelledError:
            pass
    # close_all 已等待连接处理协程进入 finally；这里再显式落库，
    # 避免 receive 循环尚未退出时清空内存映射导致状态丢失。
    try:
        db = SessionLocal()
        try:
            stale_count = sync_sessions_with_connections(
                db,
                set(),
                force_offline=True,
            )
            if stale_count:
                logger.info(f"[sessions] 应用关闭时清理活跃会话: {stale_count}")
        finally:
            db.close()
    except Exception as exc:
        logger.warning(f"[sessions] 应用关闭清理活跃会话失败: {exc}")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.PROJECT_VERSION,
        description=settings.PROJECT_DESCRIPTION,
        lifespan=lifespan,
        docs_url="/docs" if settings.ENABLE_DOCS else None,
        redoc_url="/redoc" if settings.ENABLE_DOCS else None,
        openapi_url="/openapi.json" if settings.ENABLE_DOCS else None,
    )

    # CORS 中间件（最先注册，确保跨域最先处理）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 自定义中间件（注册顺序：全局异常 → 请求日志 → 速率限制）
    app.add_middleware(GlobalExceptionMiddleware)
    app.add_middleware(RequestLogMiddleware)
    app.add_middleware(RateLimitMiddleware)

    # 注册路由
    app.include_router(auth_router)
    app.include_router(room_router)
    app.include_router(message_router)
    app.include_router(ws_router)
    app.include_router(private_router)
    app.include_router(sessions_router)

    # 挂载静态文件
    upload_dir = settings.UPLOAD_DIR
    if os.path.exists(upload_dir):
        app.mount("/static", StaticFiles(directory=upload_dir), name="static")

    @app.get("/api/health")
    def health_check():
        return {"status": "ok", "version": settings.PROJECT_VERSION}

    # 生产环境：同源托管前端构建产物（Vue Router 使用 hash 模式，无需 SPA 回退）
    if settings.SERVE_FRONTEND:
        # sw.js/manifest/index.html 不允许被强缓存，保证发布后能发现新版本。
        app.add_middleware(FrontendCacheMiddleware)
        frontend_dir = os.path.abspath(settings.FRONTEND_DIST)
        if os.path.isfile(os.path.join(frontend_dir, "index.html")):
            app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
        else:
            logger.warning(f"[frontend] 未找到前端构建产物: {frontend_dir}")

    return app
