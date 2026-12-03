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
from app.database import init_db
from app.api import auth_router, room_router, message_router, admin_router, ws_router, private_router, sessions_router
from app.core.middleware import RequestLogMiddleware, RateLimitMiddleware, GlobalExceptionMiddleware
from app.services.cleanup_service import CleanupService

logger = logging.getLogger(__name__)


async def _cleanup_task():
    """启动清理后台任务"""
    if settings.AUTO_CLEANUP_ENABLED:
        logger.info(f"[cleanup] 自动清理已启用，每 {settings.CLEANUP_CHECK_INTERVAL_HOURS} 小时检查一次")
        await CleanupService.run_cleanup_loop()
    else:
        logger.info("[cleanup] 自动清理已禁用")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时：初始化数据库
    init_db()
    # 启动清理后台任务
    task = asyncio.create_task(_cleanup_task())
    yield
    # 关闭时：取消清理任务
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.PROJECT_VERSION,
        description=settings.PROJECT_DESCRIPTION,
        lifespan=lifespan,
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
    app.include_router(admin_router)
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

    return app
