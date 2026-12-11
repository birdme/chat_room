"""
统一的时间工具函数。

数据库 DateTime 列使用 naive UTC 值；获取当前时间时不能使用
Python 3.12 起已弃用的 ``datetime.utcnow()``。
"""

from datetime import datetime, timezone


def utc_now() -> datetime:
    """返回数据库约定使用的 naive UTC 当前时间。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)
