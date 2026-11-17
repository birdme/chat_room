"""
WebSocket 消息处理器
处理所有 WebSocket 消息类型的业务逻辑
"""
import json
import logging
from typing import Optional, Any
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.websocket.manager import manager
from app.database import get_db
from app.models.user import User
from app.crud.message import create_message, get_message
from app.crud.room import get_room, is_room_member
from app.crud.private_chat import get_private_chat, is_private_chat_participant
from app.schemas.message import MessageCreate

logger = logging.getLogger(__name__)


async def handle_message(raw_data: str, user_id: int, scope: dict, db: Session):
    """分发 WebSocket 消息到对应的处理函数"""
    try:
        data = json.loads(raw_data)
    except json.JSONDecodeError:
        await manager.send_personal_message(
            {"type": "error", "message": "消息格式错误，需要有效的 JSON"},
            user_id,
        )
        return

    msg_type = data.get("type", "")
    handler = _handlers.get(msg_type)

    if handler is None:
        await manager.send_personal_message(
            {"type": "error", "message": f"未知消息类型: {msg_type}"},
            user_id,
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


async def _handle_ping(data: dict, user_id: int, scope: dict, db: Session):
    """心跳回应"""
    manager.update_pong(user_id)
    await manager.send_personal_message({"type": "pong"}, user_id)


async def _handle_pong(data: dict, user_id: int, scope: dict, db: Session):
    """客户端 pong 响应（也更新心跳时间）"""
    manager.update_pong(user_id)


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

    # 验证回复的消息
    if reply_to and room_id:
        replied_msg = get_message(db, reply_to)
        if not replied_msg or replied_msg.room_id != room_id:
            await manager.send_personal_message(
                {"type": "error", "message": "回复的消息不存在或不在当前房间"}, user_id
            )
            return

    user = db.query(User).filter(User.id == user_id).first()

    if room_id:
        # 发送到聊天室
        msg = create_message(
            db=db,
            room_id=room_id,
            sender_id=user_id,
            msg_type=msg_type,
            content=content,
            reply_to=reply_to,
        )
        message_data = _build_message_response(msg, user)
        message_data["room_id"] = room_id
        await manager.broadcast_to_room(
            {"type": "new_message", "message": message_data},
            room_id,
        )

    elif private_chat_id:
        # 发送到私聊
        chat = get_private_chat(db, private_chat_id)
        if not chat:
            await manager.send_personal_message(
                {"type": "error", "message": "私聊会话不存在"}, user_id
            )
            return
        if not is_private_chat_participant(db, private_chat_id, user_id):
            await manager.send_personal_message(
                {"type": "error", "message": "你不是该私聊的参与者"}, user_id
            )
            return

        msg = create_message(
            db=db,
            private_chat_id=private_chat_id,
            sender_id=user_id,
            msg_type=msg_type,
            content=content,
            reply_to=reply_to,
        )
        message_data = _build_message_response(msg, user)
        message_data["private_chat_id"] = private_chat_id
        await manager.broadcast_to_private_chat(
            {"type": "new_message", "message": message_data},
            private_chat_id,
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
    msg = get_message(db, message_id)

    if not msg:
        await manager.send_personal_message(
            {"type": "error", "message": "消息不存在"}, user_id
        )
        return

    if msg.sender_id != user_id:
        # 检查是否管理员或房主
        user = db.query(User).filter(User.id == user_id).first()
        if not user or user.role not in ("admin", "owner"):
            await manager.send_personal_message(
                {"type": "error", "message": "无权删除此消息"}, user_id
            )
            return

    msg.is_deleted = True
    db.commit()

    broadcast_data = {
        "type": "message_deleted",
        "message_id": message_id,
    }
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

    # 权限检查
    user = db.query(User).filter(User.id == user_id).first()
    room = get_room(db, room_id)
    if not room or not user:
        await manager.send_personal_message(
            {"type": "error", "message": "房间或用户不存在"}, user_id
        )
        return

    is_admin = user.role in ("admin", "owner")
    is_owner = room.creator_id == user_id
    if not is_admin and not is_owner:
        await manager.send_personal_message(
            {"type": "error", "message": "无权操作置顶"}, user_id
        )
        return

    msg = get_message(db, message_id)
    if not msg:
        await manager.send_personal_message(
            {"type": "error", "message": "消息不存在"}, user_id
        )
        return

    msg.is_pinned = not msg.is_pinned
    db.commit()

    await manager.broadcast_to_room(
        {
            "type": "message_pinned",
            "message_id": message_id,
            "is_pinned": msg.is_pinned,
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


def _build_message_response(msg, user) -> dict:
    """构建消息响应数据"""
    return {
        "id": msg.id,
        "sender_id": msg.sender_id,
        "sender_name": user.nickname if user else "",
        "sender_avatar": user.avatar if user else "",
        "msg_type": msg.msg_type,
        "content": msg.content,
        "reply_to": msg.reply_to,
        "is_pinned": getattr(msg, "is_pinned", False),
        "is_deleted": getattr(msg, "is_deleted", False),
        "attachments": getattr(msg, "attachments", []),
        "created_at": msg.created_at.isoformat() if hasattr(msg.created_at, 'isoformat') else str(msg.created_at),
        "updated_at": msg.updated_at.isoformat() if hasattr(msg.updated_at, 'isoformat') else str(msg.updated_at),
    }
