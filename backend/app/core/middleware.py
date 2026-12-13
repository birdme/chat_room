"""
统一中间件模块
包含：全局异常处理、请求日志、速率限制
"""
import time
import logging
from typing import Callable, Dict, Any
from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import Request, Response, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.core.config import settings
from app.services.message_service import MessageServiceError
from app.services.room_service import RoomServiceError
from app.services.file_service import FileServiceError

# 配置日志
logger = logging.getLogger("chat_room.api")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    logger.addHandler(handler)


class RequestLogMiddleware(BaseHTTPMiddleware):
    """请求日志中间件：记录每个请求的方法、路径、状态码和处理时间"""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.time()
        response = await call_next(request)
        elapsed = time.time() - start_time
        logger.info(
            "%s %s → %d (%.3fs)",
            request.method,
            request.url.path,
            response.status_code,
            elapsed,
        )
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    简单的内存速率限制中间件
    基于 IP + 路径前缀，使用滑动窗口算法
    """

    def __init__(self, app: ASGIApp):
        super().__init__(app)
        self._records: Dict[str, list] = defaultdict(list)
        self._last_cleanup: float = 0.0
        self._cleanup_interval: float = 300.0   # 每5分钟清理一次过期key
        self._max_records: int = 10000          # 超过此数量强制清理

    # 速率限制配置 {路径前缀: 次数/秒}
    LIMITS: Dict[str, tuple] = {
        "/api/auth/": (10, 60),       # 认证接口：10次/60秒
        "/api/": (60, 60),            # 默认接口：60次/60秒
    }

    def _check_limit(self, key: str, limit: int, window: int) -> bool:
        now = time.time()
        window_start = now - window
        # 清理过期记录
        self._maybe_cleanup(now)
        self._records[key] = [t for t in self._records[key] if t > window_start]
        if len(self._records[key]) >= limit:
            return False
        self._records[key].append(now)
        return True

    def _maybe_cleanup(self, now: float) -> None:
        """定期清理 _records 中长时间未访问的 key，避免无限增长（Issue #47）"""
        if (now - self._last_cleanup < self._cleanup_interval
                and len(self._records) < self._max_records):
            return
        # 移除所有条目标记为过期的 key；key 超过最大窗口(10分钟)且无条目则删除
        max_window = 600.0
        stale_prefixes = []
        for key, timestamps in self._records.items():
            active = [t for t in timestamps if t > now - max_window]
            if not active:
                stale_prefixes.append(key)
            else:
                self._records[key] = active
        for key in stale_prefixes:
            del self._records[key]
        self._last_cleanup = now

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if not settings.RATE_LIMIT_ENABLED:
            return await call_next(request)

        path = request.url.path
        client_ip = request.client.host if request.client else "unknown"
        limit_config = (60, 60)  # 默认

        for prefix, cfg in self.LIMITS.items():
            if path.startswith(prefix):
                limit_config = cfg
                break

        key = f"{client_ip}:{path}"
        if not self._check_limit(key, *limit_config):
            return JSONResponse(
                status_code=429,
                content={"detail": "请求过于频繁，请稍后再试"},
            )

        return await call_next(request)


class GlobalExceptionMiddleware(BaseHTTPMiddleware):
    """
    全局异常处理中间件
    捕获所有未处理的异常，返回统一的 JSON 错误响应
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        try:
            response = await call_next(request)
            return response
        except HTTPException as exc:
            # HTTPException 保留原始状态码和详情
            logger.warning(
                "HTTP %d on %s %s: %s",
                exc.status_code,
                request.method,
                request.url.path,
                exc.detail,
            )
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail},
            )
        except (MessageServiceError, RoomServiceError, FileServiceError) as exc:
            # 自定义服务层异常：根据错误码/消息返回 4xx 而不是 500
            status_code = 400
            msg = getattr(exc, "message", str(exc) or "请求失败")
            error_code = getattr(exc, "error_code", "")
            if "不存在" in msg or error_code in ("MSG_003", "FILE_005"):
                status_code = 404
            elif "无权" in msg or "权限" in msg or error_code in ("MSG_004", "ROOM_003", "FILE_002"):
                status_code = 403
            elif "已满" in msg:
                status_code = 409
            logger.warning(
                "App error %d on %s %s: %s",
                status_code, request.method, request.url.path, msg,
            )
            return JSONResponse(
                status_code=status_code,
                content={"detail": msg, "error_code": error_code} if error_code else {"detail": msg},
            )
        except Exception as exc:
            # 未处理的 500 错误
            logger.exception(
                "Unhandled error on %s %s: %s",
                request.method,
                request.url.path,
                str(exc),
            )
            return JSONResponse(
                status_code=500,
                content={"detail": "服务器内部错误，请稍后重试"},
            )


class FrontendCacheMiddleware(BaseHTTPMiddleware):
    """
    前端入口文件的缓存策略。

    - `sw.js` / `manifest.webmanifest` / `index.html` 必须每次回源校验，
      否则发布新版本后 PWA 会长期停留在旧版本；
    - 带 hash 的 `/assets/*` 保持 StaticFiles 默认行为，可长期缓存。
    """

    NO_CACHE_PATHS = {"/", "/index.html", "/sw.js", "/manifest.webmanifest"}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        path = request.url.path
        if path in self.NO_CACHE_PATHS:
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        elif path.startswith("/assets/") and response.status_code == 200:
            # Vite 产物文件名带内容 hash，发布后 URL 必变，可安全长期缓存。
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response
