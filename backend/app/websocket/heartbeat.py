"""
WebSocket 心跳检测模块
独立的心跳管理，支持自定义间隔和超时
"""
import asyncio
import logging
from typing import Optional

from app.websocket.manager import manager

logger = logging.getLogger(__name__)


class HeartbeatConfig:
    """心跳配置"""
    def __init__(
        self,
        interval: int | None = None,
        timeout: int | None = None,
        enabled: bool = True,
    ):
        from app.core.config import settings

        self.interval = interval or settings.WEBSOCKET_HEARTBEAT_CHECK_INTERVAL_SECONDS
        self.timeout = timeout or settings.WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS
        self.enabled = enabled


class HeartbeatMonitor:
    """心跳监控器 - 可自定义的心跳检测"""

    def __init__(self, config: Optional[HeartbeatConfig] = None):
        self.config = config or HeartbeatConfig()
        self._task: Optional[asyncio.Task] = None
        self._running = False

    async def start(self):
        """启动心跳监控"""
        if self._running:
            logger.warning("心跳监控已在运行")
            return
        if not self.config.enabled:
            logger.info("心跳监控已禁用")
            return

        self._running = True
        self._task = asyncio.create_task(self._loop())
        logger.info(f"心跳监控已启动 (间隔={self.config.interval}s, 超时={self.config.timeout}s)")

    async def stop(self):
        """停止心跳监控"""
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("心跳监控已停止")

    async def _loop(self):
        """心跳检测循环"""
        while self._running:
            await asyncio.sleep(self.config.interval)
            # 使用 manager 的心跳检测
            if manager._heartbeat_task and manager._heartbeat_task.done():
                manager._heartbeat_interval = self.config.interval
                manager._pong_timeout = self.config.timeout
                manager._ensure_heartbeat()

    @property
    def is_running(self) -> bool:
        return self._running


# 全局心跳监控实例
heartbeat = HeartbeatMonitor()
