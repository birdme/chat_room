"""
通用响应工具

提供标准化的 API 响应格式，包括成功响应、分页响应、错误响应等。
"""

from typing import Any, Generic, List, Optional, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel):
    """通用 API 响应"""
    code: int = 200
    message: str = "ok"
    data: Any = None


class PageResponse(BaseModel, Generic[T]):
    """分页响应"""
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int


def success(data: Any = None, message: str = "ok") -> ApiResponse:
    """成功响应"""
    return ApiResponse(code=200, message=message, data=data)


def fail(code: int = 400, message: str = "error", data: Any = None) -> ApiResponse:
    """失败响应"""
    return ApiResponse(code=code, message=message, data=data)


def created(data: Any = None, message: str = "ok") -> ApiResponse:
    """创建成功响应"""
    return ApiResponse(code=201, message=message, data=data)


def unauthorized(message: str = "请先登录") -> ApiResponse:
    """未授权响应"""
    return ApiResponse(code=401, message=message)


def forbidden(message: str = "无权限访问") -> ApiResponse:
    """禁止访问响应"""
    return ApiResponse(code=403, message=message)


def not_found(message: str = "资源不存在") -> ApiResponse:
    """未找到响应"""
    return ApiResponse(code=404, message=message)


def server_error(message: str = "服务器内部错误") -> ApiResponse:
    """服务器错误响应"""
    return ApiResponse(code=500, message=message)


def page(items: List[T], total: int, page_num: int, page_size: int) -> ApiResponse:
    """分页响应"""
    total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
    return success(
        data=PageResponse(
            items=items,
            total=total,
            page=page_num,
            page_size=page_size,
            total_pages=total_pages,
        )
    )
