"""
WebSocket 连接管理器
支持心跳检测、房间在线人数通知、消息类型扩展
"""
import json
import asyncio
import logging
from typing import Dict, Set, Optional, Any
from datetime import datetime, timezone
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """WebSocket 连接管理器"""

    def __init__(self):
        # user_id -> {ws, room_id, last_pong, username, nickname}
        self.active_connections: Dict[int, Dict[str, Any]] = {}
        # room_id -> set of user_ids
        self.room_connections: Dict[int, Set[int]] = {}
        # 心跳检测任务
        self._heartbeat_task: Optional[asyncio.Task] = None
        self._heartbeat_interval = 30  # 30秒心跳
        self._pong_timeout = 10  # 10秒无响应视为断开

    async def connect(
        self,
        websocket: WebSocket,
        user_id: int,
        room_id: int,
        username: str = "",
        nickname: str = "",
    ):
        """接受WebSocket连接并注册"""
        await websocket.accept()
        self.active_connections[user_id] = {
            "ws": websocket,
            "room_id": room_id,
            "last_pong": datetime.now(timezone.utc).timestamp(),
            "username": username,
            "nickname": nickname,
        }
        if room_id not in self.room_connections:
            self.room_connections[room_id] = set()
        self.room_connections[room_id].add(user_id)

        # 广播在线人数
        await self._broadcast_online_count(room_id)

        # 启动心跳（只启动一次）
        if self._heartbeat_task is None or self._heartbeat_task.done():
            self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())

        logger.info(
            f"用户 {user_id}({nickname}) 连接房间 {room_id}, "
            f"当前在线: {self.get_room_connections(room_id)}"
        )

    def disconnect(self, user_id: int, room_id: int):
        """断开连接并从注册表中移除"""
        self.active_connections.pop(user_id, None)
        was_connected = False
        if room_id in self.room_connections:
            self.room_connections[room_id].discard(user_id)
            was_connected = True
            if not self.room_connections[room_id]:
                del self.room_connections[room_id]

        logger.info(
            f"用户 {user_id} 断开房间 {room_id}, "
            f"当前在线: {self.get_room_connections(room_id)}"
        )
        return was_connected

    async def send_personal_message(self, message: dict, user_id: int):
        """向指定用户发送消息"""
        conn = self.active_connections.get(user_id)
        if conn:
            try:
                await conn["ws"].send_text(json.dumps(message, ensure_ascii=False))
            except Exception as e:
                logger.warning(f"发送消息给用户 {user_id} 失败: {e}")

    async def broadcast_to_room(
        self, message: dict, room_id: int, exclude_user: Optional[int] = None
    ):
        """向房间内所有用户广播（排除指定用户）"""
        user_ids = self.room_connections.get(room_id, set())
        for uid in user_ids:
            if uid == exclude_user:
                continue
            await self.send_personal_message(message, uid)

    async def broadcast_system_to_room(
        self, room_id: int, content: str, extra_data: Optional[dict] = None
    ):
        """向房间广播系统消息"""
        msg = {
            "type": "new_message",
            "message": {
                "id": 0,
                "room_id": room_id,
                "sender_id": 0,
                "sender_name": "系统",
                "sender_avatar": "",
                "msg_type": "system",
                "content": content,
                "reply_to": 0,
                "is_pinned": False,
                "attachments": [],
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
        }
        if extra_data:
            msg["message"].update(extra_data)
        await self.broadcast_to_room(msg, room_id)

    async def _broadcast_online_count(self, room_id: int):
        """广播房间在线人数"""
        count = self.get_room_connections(room_id)
        await self.broadcast_to_room(
            {"type": "online_count", "room_id": room_id, "count": count},
            room_id,
        )

    async def _heartbeat_loop(self):
        """心跳检测循环：定期发送 ping，移除超时连接"""
        while True:
            await asyncio.sleep(self._heartbeat_interval)
            now = datetime.now(timezone.utc).timestamp()
            timeout_users = []
            # 发送 ping
            for user_id, conn in list(self.active_connections.items()):
                try:
                    await conn["ws"].send_text(
                        json.dumps({"type": "ping"}, ensure_ascii=False)
                    )
                except Exception:
                    timeout_users.append((user_id, conn["room_id"]))
                    continue
                # 检查 pong 超时
                if now - conn["last_pong"] > self._pong_timeout:
                    timeout_users.append((user_id, conn["room_id"]))
            # 移除超时用户
            for uid, rid in timeout_users:
                logger.warning(f"用户 {uid} 心跳超时，断开连接")
                try:
                    conn = self.active_connections.get(uid)
                    if conn:
                        await conn["ws"].close(code=1001, reason="心跳超时")
                except Exception:
                    pass
                self.disconnect(uid, rid)
                await self._broadcast_online_count(rid)
                # 广播用户离线
                await self.broadcast_system_to_room(
                    rid, f"用户 {uid} 已离线（心跳超时）"
                )

    def update_pong(self, user_id: int):
        """更新用户最后pong时间"""
        conn = self.active_connections.get(user_id)
        if conn:
            conn["last_pong"] = datetime.now(timezone.utc).timestamp()

    def is_connected(self, user_id: int) -> bool:
        """检查用户是否在线"""
        return user_id in self.active_connections

    def get_room_connections(self, room_id: int) -> int:
        """获取房间在线人数"""
        return len(self.room_connections.get(room_id, set()))

    def get_room_user_ids(self, room_id: int) -> Set[int]:
        """获取房间所有在线用户ID"""
        return self.room_connections.get(room_id, set()).copy()

    def get_user_room(self, user_id: int) -> Optional[int]:
        """获取用户当前所在房间"""
        conn = self.active_connections.get(user_id)
        if conn:
            return conn["room_id"]
        return None

    def get_user_info(self, user_id: int) -> Optional[dict]:
        """获取用户连接信息"""
        return self.active_connections.get(user_id)

    async def close_all(self):
        """关闭所有连接（用于应用关闭）"""
        for user_id, conn in list(self.active_connections.items()):
            try:
                await conn["ws"].close(code=1001, reason="服务器关闭")
            except Exception:
                pass
        self.active_connections.clear()
        self.room_connections.clear()
        if self._heartbeat_task and not self._heartbeat_task.done():
            self._heartbeat_task.cancel()


manager = ConnectionManager()
