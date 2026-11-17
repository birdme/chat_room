"""
兼容层 - 保持原有导入路径可用
委托给 app.websocket.manager
"""
import warnings
warnings.warn(
    "app.core.websocket_manager 已弃用，请改用 app.websocket.manager",
    DeprecationWarning,
    stacklevel=2,
)

from app.websocket.manager import ConnectionManager, manager

__all__ = ["ConnectionManager", "manager"]
