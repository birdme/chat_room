"""
WebSocket 消息处理器
处理所有 WebSocket 消息类型的业务逻辑
"""
import json
import logging
from typing import Any
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.websocket.manager import manager

from app.models.user import User
from app.crud.message import get_message
from app.schemas.message import MessageCreate
from app.services.message_service import MessageService, MessageServiceError
from app.services.notification_service import send_message_notification


logger = logging.getLogger(__name__)


async def handle_message(raw_data: str, user_id: int, scope: dict, db: Session):
    """分发 WebSocket 消息到对应的处理函数"""
    try:
        data = json.loads(raw_data)
    except json.JSONDecodeError:
        await _send_to_connection(
            scope, {"type": "error", "message": "消息格式错误，需要有效的 JSON"}
        )
        return

    msg_type = data.get("type", "")
    handler = _handlers.get(msg_type)

    if handler is None:
        await _send_to_connection(
            scope, {"type": "error", "message": f"未知消息类型: {msg_type}"}
        )
        return

    try:
        await handler(data, user_id, scope, db)
    except Exception as e:
        logger.error(f"处理消息 {msg_type} 失败 (user={user_id}): {e}", exc_info=True)
        await manager.send_personal_message(
            {"type": "error", "message": f"消息处理失败: {str(e)}"},
            user_id,
        )


async def _send_to_connection(scope: dict, message: dict):
    conn_id = scope.get("conn_id")
    conn = (
        manager.get_connection(scope.get("user_id"), conn_id)
        if conn_id is not None
        else None
    )
    if conn is None:
        logger.warning("连接 %s 已不存在，丢弃消息: %s", conn_id, message.get("type"))
        return
    try:
        await conn["ws"].send_text(json.dumps(message, ensure_ascii=False))
    except Exception as exc:
        logger.warning("发送消息到连接 %s 失败: %s", conn_id, exc)


async def _handle_ping(data: dict, user_id: int, scope: dict, db: Session):
    """心跳回应；只信任当前连接作用域中的服务端连接 ID"""
    conn_id = scope.get("conn_id")
    if conn_id is None:
        logger.warning(f"用户 {user_id} 心跳缺少连接作用域，忽略本次 pong 更新")
        return
    manager.update_pong(user_id, conn_id=conn_id)
    await _send_to_connection(scope, {"type": "pong"})


async def _handle_pong(data: dict, user_id: int, scope: dict, db: Session):
    """客户端 pong 响应（也更新心跳时间）"""
    conn_id = scope.get("conn_id")
    if conn_id is None:
        logger.warning(f"用户 {user_id} pong 缺少连接作用域，忽略本次心跳更新")
        return
    manager.update_pong(user_id, conn_id=conn_id)


async def _handle_typing(data: dict, user_id: int, scope: dict, db: Session):
    """输入中状态通知"""
    room_id = data.get("room_id") or scope.get("room_id")
    if room_id:
        await manager.broadcast_to_room(
            {
                "type": "typing",
                "user_id": user_id,
                "username": scope.get("username", ""),
                "nickname": scope.get("nickname", ""),
                "room_id": room_id,
            },
            room_id,
            exclude_user=user_id,
        )


async def _handle_stop_typing(data: dict, user_id: int, scope: dict, db: Session):
    """停止输入状态通知"""
    room_id = data.get("room_id") or scope.get("room_id")
    if room_id:
        await manager.broadcast_to_room(
            {
                "type": "stop_typing",
                "user_id": user_id,
                "room_id": room_id,
            },
            room_id,
            exclude_user=user_id,
        )


async def _handle_read(data: dict, user_id: int, scope: dict, db: Session):
    """已读回执处理"""
    message_id = data.get("message_id", 0)
    room_id = data.get("room_id") or scope.get("room_id")
    private_chat_id = data.get("private_chat_id") or scope.get("private_chat_id")

    # 更新消息已读状态
    from app.crud.message import update_read_status
    if room_id:
        update_read_status(db, user_id, "room", room_id, message_id)
        await manager.broadcast_to_room(
            {
                "type": "read",
                "user_id": user_id,
                "username": scope.get("username", ""),
                "nickname": scope.get("nickname", ""),
                "message_id": message_id,
                "room_id": room_id,
            },
            room_id,
            exclude_user=user_id,
        )
    elif private_chat_id:
        update_read_status(db, user_id, "private", private_chat_id, message_id)
        await manager.broadcast_to_private_chat(
            {
                "type": "read",
                "user_id": user_id,
                "username": scope.get("username", ""),
                "nickname": scope.get("nickname", ""),
                "message_id": message_id,
                "private_chat_id": private_chat_id,
            },
            private_chat_id,
            exclude_user=user_id,
        )


async def _handle_new_message(data: dict, user_id: int, scope: dict, db: Session):
    """处理新消息发送"""
    content = data.get("content", "")
    msg_type = data.get("msg_type", "text")
    reply_to = data.get("reply_to", 0)
    room_id = data.get("room_id") or scope.get("room_id")
    private_chat_id = data.get("private_chat_id") or scope.get("private_chat_id")

    if not content and msg_type in ("text",):
        await manager.send_personal_message(
            {"type": "error", "message": "消息内容不能为空"}, user_id
        )
        return

    if msg_type not in ("text", "image", "file", "system", "notice"):
        await manager.send_personal_message(
            {"type": "error", "message": f"不支持的消息类型: {msg_type}"}, user_id
        )
        return

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        await manager.send_personal_message(
            {"type": "error", "message": "用户不存在"}, user_id
        )
        return

    try:
        result = MessageService.send_message(
            db, MessageCreate(
                room_id=room_id,
                private_chat_id=private_chat_id,
                msg_type=msg_type,
                content=content,
                reply_to=reply_to,
            ), user,
        )
    except MessageServiceError as e:
        await manager.send_personal_message(
            {"type": "error", "message": e.message}, user_id
        )
        return

    message_data = result.model_dump()

    if room_id:
        # 发送到聊天室
        message_data["room_id"] = room_id
        await manager.broadcast_to_room(
            {"type": "new_message", "message": message_data},
            room_id,
        )
        await send_message_notification(
            message_data=message_data,
            room_id=room_id,
            sender_id=user_id,
        )

    elif private_chat_id:
        # 发送到私聊
        message_data["private_chat_id"] = private_chat_id
        await manager.broadcast_to_private_chat(
            {"type": "new_message", "message": message_data},
            private_chat_id,
        )
        await send_message_notification(
            message_data=message_data,
            private_chat_id=private_chat_id,
            sender_id=user_id,
        )


async def _handle_edit_message(data: dict, user_id: int, scope: dict, db: Session):
    """编辑消息"""
    message_id = data.get("message_id", 0)
    new_content = data.get("content", "")

    if not new_content:
        await manager.send_personal_message(
            {"type": "error", "message": "编辑内容不能为空"}, user_id
        )
        return

    msg = get_message(db, message_id)
    if not msg:
        await manager.send_personal_message(
            {"type": "error", "message": "消息不存在"}, user_id
        )
        return
    if msg.sender_id != user_id:
        await manager.send_personal_message(
            {"type": "error", "message": "只能编辑自己的消息"}, user_id
        )
        return

    # 保存编辑历史
    history = msg.get_edit_history_list() if hasattr(msg, 'get_edit_history_list') else []
    history.append({
        "content": msg.content,
        "edited_at": datetime.now(timezone.utc).isoformat(),
    })
    msg.content = new_content
    msg.edit_history = json.dumps(history, ensure_ascii=False)
    db.commit()

    broadcast_data = {
        "type": "message_edited",
        "message_id": message_id,
        "content": new_content,
        "sender_id": user_id,
    }

    if msg.room_id:
        broadcast_data["room_id"] = msg.room_id
        await manager.broadcast_to_room(broadcast_data, msg.room_id)
    if msg.private_chat_id:
        broadcast_data["private_chat_id"] = msg.private_chat_id
        await manager.broadcast_to_private_chat(broadcast_data, msg.private_chat_id)


async def _handle_delete_message(data: dict, user_id: int, scope: dict, db: Session):
    """删除消息"""
    message_id = data.get("message_id", 0)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        await manager.send_personal_message(
            {"type": "error", "message": "用户不存在"}, user_id
        )
        return

    try:
        deleted = MessageService.delete_message(db, message_id, user)
    except MessageServiceError as e:
        await manager.send_personal_message(
            {"type": "error", "message": e.message}, user_id
        )
        return
    if not deleted:
        await manager.send_personal_message(
            {"type": "error", "message": "消息不存在"}, user_id
        )
        return

    msg = get_message(db, message_id)

    broadcast_data = {
        "type": "message_deleted",
        "message_id": message_id,
    }
    if msg:
        if msg.room_id:
            broadcast_data["room_id"] = msg.room_id
            await manager.broadcast_to_room(broadcast_data, msg.room_id)
        if msg.private_chat_id:
            broadcast_data["private_chat_id"] = msg.private_chat_id
            await manager.broadcast_to_private_chat(broadcast_data, msg.private_chat_id)


async def _handle_pin_message(data: dict, user_id: int, scope: dict, db: Session):
    """置顶/取消置顶消息"""
    message_id = data.get("message_id", 0)
    room_id = data.get("room_id") or scope.get("room_id")

    if not room_id:
        await manager.send_personal_message(
            {"type": "error", "message": "只有聊天室消息可以置顶"}, user_id
        )
        return

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        await manager.send_personal_message(
            {"type": "error", "message": "用户不存在"}, user_id
        )
        return

    try:
        updated = MessageService.pin_message(db, message_id, user)
    except MessageServiceError as e:
        await manager.send_personal_message(
            {"type": "error", "message": e.message}, user_id
        )
        return
    if not updated:
        await manager.send_personal_message(
            {"type": "error", "message": "消息不存在"}, user_id
        )
        return

    msg = get_message(db, message_id)

    await manager.broadcast_to_room(
        {
            "type": "message_pinned",
            "message_id": message_id,
            "is_pinned": msg.is_pinned if msg else True,
            "room_id": room_id,
            "pinned_by": user_id,
        },
        room_id,
    )


async def _handle_private_new_message(data: dict, user_id: int, scope: dict, db: Session):
    """快捷处理私聊消息（兼容旧版前端）"""
    data["private_chat_id"] = data.get("private_chat_id") or scope.get("private_chat_id")
    await _handle_new_message(data, user_id, scope, db)


async def _handle_join_room(data: dict, user_id: int, scope: dict, db: Session):
    """用户加入房间通知"""
    room_id = data.get("room_id")
    nickname = scope.get("nickname", f"用户{user_id}")
    if room_id:
        await manager.broadcast_system_message(
            f"{nickname} 加入了聊天室",
            room_id=room_id,
        )
        await manager._broadcast_online_count(room_id)


async def _handle_leave_room(data: dict, user_id: int, scope: dict, db: Session):
    """用户离开房间通知"""
    room_id = data.get("room_id")
    nickname = scope.get("nickname", f"用户{user_id}")
    if room_id:
        await manager.broadcast_system_message(
            f"{nickname} 离开了聊天室",
            room_id=room_id,
        )
        await manager._broadcast_online_count(room_id)


# 消息类型 -> 处理器映射
_handlers: dict[str, Any] = {
    "ping": _handle_ping,
    "pong": _handle_pong,
    "typing": _handle_typing,
    "stop_typing": _handle_stop_typing,
    "read": _handle_read,
    "new_message": _handle_new_message,
    "private_message": _handle_private_new_message,
    "edit_message": _handle_edit_message,
    "delete_message": _handle_delete_message,
    "pin_message": _handle_pin_message,
    "join_room": _handle_join_room,
    "leave_room": _handle_leave_room,
}
