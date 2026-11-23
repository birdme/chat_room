"""通用分页 Schema"""
from typing import Generic, List, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PageResponse(BaseModel, Generic[T]):
    """通用分页响应，包装 items + 分页元数据"""
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int