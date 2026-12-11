"""
WebSocket 连接管理器
管理所有活跃的 WebSocket 连接、房间映射、在线状态
"""
import json
import asyncio
import logging
from typing import Dict, Set, Optional, Any, Callable
from datetime import datetime, timezone
from fastapi import WebSocket

from app.core.config import settings

logger = logging.getLogger(__name__)


class ConnectionManager:
    """WebSocket 连接管理器 - 管理连接生命周期和房间映射"""

    def __init__(self):
        # user_id -> list of conn_info dicts (支持同用户多终端)
        self.active_connections: Dict[int, list[dict]] = {}
        # room_id -> set of user_ids
        self.room_connections: Dict[int, Set[int]] = {}
        # private_chat_id -> set of user_ids (私聊会话在线用户)
        self.private_connections: Dict[int, Set[int]] = {}
        # 心跳检测任务
        self._heartbeat_task: Optional[asyncio.Task] = None
        self._heartbeat_interval = settings.WEBSOCKET_HEARTBEAT_CHECK_INTERVAL_SECONDS
        self._pong_timeout = settings.WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS
        # 连接状态变化回调
        self._on_connect_callbacks: list[Callable] = []
        self._on_disconnect_callbacks: list[Callable] = []
        # 保存用户的全局通知通道连接 ID
        self.notification_connections: Dict[int, Set[int]] = {}

    def on_connect(self, callback: Callable):
        """注册连接建立回调"""
        self._on_connect_callbacks.append(callback)

    def on_disconnect(self, callback: Callable):
        """注册连接断开回调"""
        self._on_disconnect_callbacks.append(callback)

    async def connect(
        self,
        websocket: WebSocket,
        user_id: int,
        room_id: Optional[int] = None,
        private_chat_id: Optional[int] = None,
        username: str = "",
        nickname: str = "",
        client_info: Optional[dict] = None,
        session_id: Optional[str] = None,
    ):
        """接受 WebSocket 连接并注册"""
        await websocket.accept()

        conn_info = {
            "ws": websocket,
            "conn_id": id(websocket),  # 连接唯一标识
            "room_id": room_id,
            "private_chat_id": private_chat_id,
            "last_pong": datetime.now(timezone.utc).timestamp(),
            "username": username,
            "nickname": nickname,
            "client_info": client_info or {},
            "session_id": session_id,
            "connected_at": datetime.now(timezone.utc).isoformat(),
            # 连接建立时的调用者就是 WebSocket 端点协程。
            # 关闭服务时可等待这些协程完成，让端点 finally 正常执行。
            "handler_task": asyncio.current_task(),
        }
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(conn_info)

        if room_id is None and private_chat_id is None:
            self.notification_connections.setdefault(user_id, set()).add(id(websocket))

        if room_id is not None:
            if room_id not in self.room_connections:
                self.room_connections[room_id] = set()
            self.room_connections[room_id].add(user_id)

        if private_chat_id is not None:
            if private_chat_id not in self.private_connections:
                self.private_connections[private_chat_id] = set()
            self.private_connections[private_chat_id].add(user_id)

        # 广播房间在线人数
        if room_id is not None:
            await self._broadcast_online_count(room_id)

        # 启动心跳（只启动一次）
        self._ensure_heartbeat()

        # 触发连接回调
        for cb in self._on_connect_callbacks:
            try:
                await cb(user_id, room_id, private_chat_id, nickname)
            except Exception as e:
                logger.error(f"连接回调执行失败: {e}")

        logger.info(
            f"用户 {user_id}({nickname}) 连接房间={room_id} 私聊={private_chat_id}, "
            f"当前在线: {self.get_room_connections(room_id or 0)}"
        )

    def disconnect(self, user_id: int, room_id: Optional[int] = None,
                   private_chat_id: Optional[int] = None,
                   conn_id: Optional[int] = None):
        """断开连接并从注册表中移除"""
        conns = self.active_connections.get(user_id, [])
        if not conns:
            return False
        
        # 找匹配的连接（优先用 conn_id 精确匹配）
        target_idx = None
        for i, c in enumerate(conns):
            if conn_id is not None and c.get("conn_id") == conn_id:
                target_idx = i
                break
        # 如果没有指定 conn_id，再尝试按 room_id/private_chat_id 匹配。
        # 指定了 conn_id 却找不到时必须直接返回，不能退化到“只剩一条就删它”：
        # 心跳超时/登出会先精确移除连接，随后该连接 handler 的 finally 还会
        # 再调用一次 disconnect；若此时只按数量兜底，会把同用户另一条仍
        # 存活的连接误删。
        if conn_id is not None:
            if target_idx is None:
                return False
        else:
            for i, c in enumerate(conns):
                if room_id is not None and c.get("room_id") == room_id and private_chat_id is not None and c.get("private_chat_id") == private_chat_id:
                    target_idx = i
                    break
            if target_idx is None:
                for i, c in enumerate(conns):
                    if room_id is not None and c.get("room_id") == room_id:
                        target_idx = i
                        break
        # 旧调用方可能只传 room/private 而不传 conn_id；
        # 此兼容兜底仅在无法精确匹配时使用。
        if target_idx is None and conn_id is None and len(conns) == 1:
            target_idx = 0
        
        if target_idx is None:
            return False
        
        conn = conns.pop(target_idx)
        
        # 如果该用户没有更多连接，从 active_connections 移除
        if not conns:
            del self.active_connections[user_id]

        is_notification_connection = (
            room_id is None
            and private_chat_id is None
            and conn.get("room_id") is None
            and conn.get("private_chat_id") is None
        )
        if is_notification_connection:
            conn_id = conn.get("conn_id")
            self.notification_connections.get(user_id, set()).discard(conn_id)
            if not self.notification_connections.get(user_id, set()):
                self.notification_connections.pop(user_id, None)

        # 使用传入的参数，如果未传则使用存储的值
        rid = room_id if room_id is not None else conn.get("room_id")
        pcid = private_chat_id if private_chat_id is not None else conn.get("private_chat_id")

        was_connected = False
        if rid is not None and rid in self.room_connections:
            self.room_connections[rid].discard(user_id)
            was_connected = True
            if not self.room_connections[rid]:
                del self.room_connections[rid]

        if pcid is not None and pcid in self.private_connections:
            self.private_connections[pcid].discard(user_id)
            if not self.private_connections[pcid]:
                del self.private_connections[pcid]

        logger.info(
            f"用户 {user_id} 断开 room={rid} private_chat={pcid}, "
            f"房间在线: {self.get_room_connections(rid or 0)}"
        )

        # 触发断开回调
        for cb in self._on_disconnect_callbacks:
            try:
                cb(user_id, rid, pcid)
            except Exception as e:
                logger.error(f"断开回调执行失败: {e}")

        return was_connected

    async def send_personal_message(self, message: dict, user_id: int):
        """向指定用户的某一条连接发送 JSON 消息（兼容旧版行为，发给所有连接）"""
        conns = self.active_connections.get(user_id, [])
        for conn in conns:
            try:
                await conn["ws"].send_text(json.dumps(message, ensure_ascii=False))
            except Exception as e:
                logger.warning(f"发送消息给用户 {user_id} 失败: {e}")

    async def send_notification(self, message: dict, user_ids):
        """向指定用户列表推送全局通知"""
        for uid in set(user_ids):
            await self.send_personal_message(message, uid)

    async def broadcast_to_room(
        self, message: dict, room_id: int, exclude_user: Optional[int] = None
    ):
        """向房间内所有用户广播"""
        user_ids = self.room_connections.get(room_id, set())
        for uid in list(user_ids):
            if uid == exclude_user:
                continue
            await self.send_personal_message(message, uid)

    async def broadcast_to_private_chat(
        self, message: dict, private_chat_id: int, exclude_user: Optional[int] = None
    ):
        """向私聊会话中的在线用户广播"""
        user_ids = self.private_connections.get(private_chat_id, set())
        for uid in list(user_ids):
            if uid == exclude_user:
                continue
            await self.send_personal_message(message, uid)

    async def broadcast_system_message(
        self,
        content: str,
        room_id: Optional[int] = None,
        private_chat_id: Optional[int] = None,
        extra_data: Optional[dict] = None,
    ):
        """广播系统消息到房间或私聊"""
        msg = {
            "type": "new_message",
            "message": {
                "id": 0,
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

        if room_id is not None:
            msg["message"]["room_id"] = room_id
            await self.broadcast_to_room(msg, room_id)
        if private_chat_id is not None:
            msg["message"]["private_chat_id"] = private_chat_id
            await self.broadcast_to_private_chat(msg, private_chat_id)

    async def _broadcast_online_count(self, room_id: int):
        """广播房间在线人数"""
        count = self.get_room_connections(room_id)
        await self.broadcast_to_room(
            {"type": "online_count", "room_id": room_id, "count": count},
            room_id,
        )

    def _ensure_heartbeat(self):
        """确保心跳任务在运行"""
        if self._heartbeat_task is None or self._heartbeat_task.done():
            self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())

    async def _heartbeat_loop(self):
        """心跳检测循环：定期检查 last_seen，移除超时连接"""
        # 使用永久循环，而不是仅在 active_connections 非空时循环。
        # 否则所有连接断开后任务退出，后续新连接不会再恢复心跳检测。
        while True:
            await asyncio.sleep(self._heartbeat_interval)
            if not self.active_connections:
                continue
            await self._check_heartbeats_once()

    async def _check_heartbeats_once(self):
        """执行一次心跳超时检查（供测试和内部复用使用）"""
        now = datetime.now(timezone.utc).timestamp()
        timeout_conns = []

        for user_id, conns in list(self.active_connections.items()):
            for conn in list(conns):
                last_seen = conn.get("last_pong") or 0
                if now - last_seen > self._pong_timeout:
                    timeout_conns.append((user_id, conn.get("conn_id")))

        for uid, conn_id in timeout_conns:
            logger.warning(f"用户 {uid} 心跳超时，断开连接")
            conns = self.active_connections.get(uid, [])
            target_idx = None
            for i, c in enumerate(conns):
                if c.get("conn_id") == conn_id:
                    target_idx = i
                    break
            if target_idx is None:
                continue

            conn = conns[target_idx]
            rid = conn.get("room_id")
            try:
                await conn["ws"].close(code=1001, reason="心跳超时")
            except Exception:
                pass
            self.disconnect(uid, conn_id=conn_id)
            if rid is not None:
                await self._broadcast_online_count(rid)
                nickname = conn.get("nickname") or f"用户{uid}"
                await self.broadcast_system_message(
                    f"{nickname} 已离线（心跳超时）",
                    room_id=rid,
                )

    def update_pong(self, user_id: int, conn_id: Optional[int] = None):
        """更新单个连接的最后 pong 时间"""
        conns = self.active_connections.get(user_id, [])
        if conn_id is None:
            logger.warning(f"用户 {user_id} 收到无 conn_id 的 pong，忽略")
            return

        for conn in conns:
            if conn.get("conn_id") == conn_id:
                conn["last_pong"] = self._now_timestamp()
                return True

        logger.warning(
            f"用户 {user_id} 收到未知连接的心跳: conn_id={conn_id}，已忽略"
        )
        return False

    def _now_timestamp(self) -> float:
        return datetime.now(timezone.utc).timestamp()

    def is_connected(self, user_id: int) -> bool:
        """检查用户是否在线"""
        return user_id in self.active_connections

    def has_notification_connection(self, user_id: int) -> bool:
        """检查用户是否仍保持全局通知通道"""
        return bool(self.notification_connections.get(user_id))

    def get_connection(self, user_id: int, conn_id: int):
        """按服务端连接 ID 精确查找连接。"""
        for conn in self.active_connections.get(user_id, []):
            if conn.get("conn_id") == conn_id:
                return conn
        return None

    def has_session_connection(self, user_id: int, session_id: Optional[str]) -> bool:
        """检查指定登录会话是否仍有任意 WebSocket 连接。

        在线状态必须按 session_id 判定，不能用“用户仍有任意通知通道”
        代替；否则 A 终端的通知连接会让已断开的 B 终端错过宽限期起点。
        """
        if not session_id:
            return False
        return any(
            conn.get("session_id") == session_id
            for conn in self.active_connections.get(user_id, [])
        )

    def get_online_session_ids(self) -> set:
        """获取当前有任意 WebSocket 的登录会话 ID。

        没有携带 session_id 的旧 token 连接无法对应数据库中的
        终端会话，因此不能作为任意登录会话在线的依据。
        """
        return {
            session_id
            for conns in self.active_connections.values()
            for conn in conns
            if (session_id := conn.get("session_id"))
        }

    def get_room_connections(self, room_id: int) -> int:
        """获取房间在线人数"""
        return len(self.room_connections.get(room_id, set()))

    def get_private_connections(self, private_chat_id: int) -> int:
        """获取私聊会话在线人数"""
        return len(self.private_connections.get(private_chat_id, set()))

    def get_room_user_ids(self, room_id: int) -> Set[int]:
        """获取房间所有在线用户 ID"""
        return self.room_connections.get(room_id, set()).copy()

    def get_private_user_ids(self, private_chat_id: int) -> Set[int]:
        """获取私聊会话在线用户 ID"""
        return self.private_connections.get(private_chat_id, set()).copy()

    def get_user_room(self, user_id: int) -> Optional[int]:
        """获取用户当前所在房间"""
        conns = self.active_connections.get(user_id, [])
        if conns:
            return conns[0].get("room_id")
        return None

    def get_user_private_chat(self, user_id: int) -> Optional[int]:
        """获取用户当前所在私聊会话"""
        conns = self.active_connections.get(user_id, [])
        if conns:
            return conns[0].get("private_chat_id")
        return None

    def get_user_info(self, user_id: int) -> Optional[dict]:
        """获取用户所有连接信息（合并为列表）"""
        conns = self.active_connections.get(user_id, [])
        result = []
        for conn in conns:
            result.append({
                "user_id": user_id,
                "conn_id": conn.get("conn_id"),
                "room_id": conn.get("room_id"),
                "private_chat_id": conn.get("private_chat_id"),
                "username": conn.get("username"),
                "nickname": conn.get("nickname"),
                "client_info": conn.get("client_info"),
                "connected_at": conn.get("connected_at"),
            })
        return result if result else None

    def get_all_online_users(self) -> list[dict]:
        """获取所有在线用户列表（按连接粒度返回，同一用户多个连接返回多条）"""
        result = []
        for user_id, conns in list(self.active_connections.items()):
            for conn in conns:
                result.append({
                    "user_id": user_id,
                    "conn_id": conn.get("conn_id"),
                    "room_id": conn.get("room_id"),
                    "private_chat_id": conn.get("private_chat_id"),
                    "username": conn.get("username"),
                    "nickname": conn.get("nickname"),
                    "client_info": conn.get("client_info"),
                    "connected_at": conn.get("connected_at"),
                })
        return result

    def get_online_count(self) -> int:
        """获取总在线用户数"""
        return len(self.active_connections)

    async def close_all(self):
        """关闭所有连接（用于应用关闭时清理）"""
        current_task = asyncio.current_task()
        handler_tasks = {
            task
            for conns in self.active_connections.values()
            for conn in conns
            if (task := conn.get("handler_task")) is not None and task is not current_task
        }

        # 先停止心跳检查，避免关闭过程中心跳任务并发移除连接。
        heartbeat_task = self._heartbeat_task
        if heartbeat_task is not None and not heartbeat_task.done():
            heartbeat_task.cancel()
            await asyncio.gather(heartbeat_task, return_exceptions=True)
        self._heartbeat_task = None

        for user_id, conns in list(self.active_connections.items()):
            for conn in conns:
                try:
                    await conn["ws"].close(code=1001, reason="服务器关闭")
                except Exception:
                    pass

        if handler_tasks:
            done, pending = await asyncio.wait(handler_tasks, timeout=5)
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)

        self.active_connections.clear()
        self.room_connections.clear()
        self.private_connections.clear()
        self.notification_connections.clear()
        if self._heartbeat_task and not self._heartbeat_task.done():
            self._heartbeat_task.cancel()
            await asyncio.gather(self._heartbeat_task, return_exceptions=True)


# 全局单例
manager = ConnectionManager()
