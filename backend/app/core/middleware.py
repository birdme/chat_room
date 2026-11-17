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

    # 速率限制配置 {路径前缀: 次数/秒}
    LIMITS: Dict[str, tuple] = {
        "/api/auth/": (10, 60),       # 认证接口：10次/60秒
        "/api/": (60, 60),            # 默认接口：60次/60秒
    }

    def _check_limit(self, key: str, limit: int, window: int) -> bool:
        now = time.time()
        window_start = now - window
        # 清理过期记录
        self._records[key] = [t for t in self._records[key] if t > window_start]
        if len(self._records[key]) >= limit:
            return False
        self._records[key].append(now)
        return True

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
