"""
WebSocket 路由
支持多类型消息：text/image/file/system/notice
支持 typing（输入中）、read（已读回执）、ping/pong（心跳）
"""
import json
import logging
from typing import Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.orm import Session
from jose import jwt, JWTError

from app.database import get_db
from app.core.config import settings
from app.core.websocket_manager import manager
from app.crud.message import create_message, get_message
from app.crud.room import get_room, is_room_member
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ws", tags=["WebSocket"])


async def verify_token(token: str) -> Optional[dict]:
    """验证 JWT Token，返回 payload 或 None"""
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        return None


@router.websocket("/{room_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    room_id: int,
    token: str = Query(...),
    db: Session = Depends(get_db),
):
    """主WebSocket端点 - 实时消息通信"""
    # 验证 token
    payload = await verify_token(token)
    if payload is None:
        await websocket.close(code=4001, reason="无效的 Token")
        return

    user_id: int = payload.get("sub")
    if user_id is None:
        await websocket.close(code=4001, reason="Token 中缺少用户信息")
        return

    # 验证房间存在
    room = get_room(db, room_id)
    if not room:
        await websocket.close(code=4004, reason="房间不存在")
        return

    # 检查房间成员
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        await websocket.close(code=4001, reason="用户不存在")
        return

    if not is_room_member(db, room_id, user_id):
        await websocket.close(code=4003, reason="你不是房间成员")
        return

    # 如果用户已在其他房间，先断开旧连接
    old_room = manager.get_user_room(user_id)
    if old_room and old_room != room_id:
        logger.info(f"用户 {user_id} 从房间 {old_room} 移至 {room_id}")
        manager.disconnect(user_id, old_room)

    # 建立连接
    await manager.connect(
        websocket=websocket,
        user_id=user_id,
        room_id=room_id,
        username=user.username,
        nickname=user.nickname,
    )

    try:
        while True:
            raw_data = await websocket.receive_text()
            await handle_ws_message(raw_data, user_id, room_id, user, db)
    except WebSocketDisconnect:
        logger.info(f"用户 {user_id} WebSocket 断开")
    except Exception as e:
        logger.error(f"WebSocket 错误 (user={user_id}): {e}")
    finally:
        was_connected = manager.disconnect(user_id, room_id)
        if was_connected:
            # 广播用户退出
            await manager.broadcast_to_room(
                {
                    "type": "user_left",
                    "user_id": user_id,
                    "username": user.username,
                    "nickname": user.nickname,
                },
                room_id,
            )
            await manager.broadcast_system_to_room(room_id, f"{user.nickname} 离开了聊天室")


async def handle_ws_message(
    raw_data: str, user_id: int, room_id: int, user: User, db: Session
):
    """处理收到的 WebSocket 消息"""
    try:
        data = json.loads(raw_data)
    except json.JSONDecodeError:
        await manager.send_personal_message(
            {"type": "error", "message": "消息格式错误，需要有效的 JSON"},
            user_id,
        )
        return

    msg_type = data.get("type", "")

    if msg_type == "ping":
        # 心跳回应
        manager.update_pong(user_id)
        await manager.send_personal_message({"type": "pong"}, user_id)

    elif msg_type == "typing":
        # 输入中状态
        await manager.broadcast_to_room(
            {
                "type": "typing",
                "user_id": user_id,
                "username": user.username,
                "nickname": user.nickname,
                "room_id": room_id,
            },
            room_id,
            exclude_user=user_id,
        )

    elif msg_type == "stop_typing":
        # 停止输入
        await manager.broadcast_to_room(
            {
                "type": "stop_typing",
                "user_id": user_id,
                "room_id": room_id,
            },
            room_id,
            exclude_user=user_id,
        )

    elif msg_type == "read":
        # 已读回执
        message_id = data.get("message_id", 0)
        await manager.broadcast_to_room(
            {
                "type": "read",
                "user_id": user_id,
                "username": user.username,
                "nickname": user.nickname,
                "message_id": message_id,
                "room_id": room_id,
            },
            room_id,
            exclude_user=user_id,
        )

    elif msg_type == "new_message":
        # 发送新消息
        await handle_new_message(data, user_id, room_id, user, db)

    elif msg_type == "edit_message":
        # 编辑消息（通过 WebSocket 触发的编辑）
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
        import json as json_mod
        history = msg.get_edit_history_list()
        history.append({
            "content": msg.content,
            "edited_at": datetime.now(timezone.utc).isoformat(),
        })
        msg.content = new_content
        msg.edit_history = json_mod.dumps(history, ensure_ascii=False)
        db.commit()
        await manager.broadcast_to_room(
            {
                "type": "message_edited",
                "message_id": message_id,
                "content": new_content,
                "room_id": room_id,
                "sender_id": user_id,
            },
            room_id,
        )

    elif msg_type == "delete_message":
        # 删除消息
        message_id = data.get("message_id", 0)
        msg = get_message(db, message_id)
        if not msg:
            await manager.send_personal_message(
                {"type": "error", "message": "消息不存在"}, user_id
            )
            return
        if msg.sender_id != user_id and user.role != "admin":
            await manager.send_personal_message(
                {"type": "error", "message": "无权删除此消息"}, user_id
            )
            return
        msg.is_deleted = True
        db.commit()
        await manager.broadcast_to_room(
            {
                "type": "message_deleted",
                "message_id": message_id,
                "room_id": room_id,
            },
            room_id,
        )

    elif msg_type == "pin_message":
        # 置顶/取消置顶消息（仅管理员或房主）
        if user.role not in ("admin", "owner"):
            room = get_room(db, room_id)
            if not room or room.owner_id != user_id:
                await manager.send_personal_message(
                    {"type": "error", "message": "无权操作置顶"}, user_id
                )
                return
        message_id = data.get("message_id", 0)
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
            },
            room_id,
        )

    else:
        # 未知消息类型
        await manager.send_personal_message(
            {"type": "error", "message": f"未知消息类型: {msg_type}"},
            user_id,
        )


async def handle_new_message(
    data: dict, user_id: int, room_id: int, user: User, db: Session
):
    """处理新消息发送"""
    content = data.get("content", "")
    msg_type = data.get("msg_type", "text")
    reply_to = data.get("reply_to", 0)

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

    if reply_to:
        replied_msg = get_message(db, reply_to)
        if not replied_msg or replied_msg.room_id != room_id:
            await manager.send_personal_message(
                {"type": "error", "message": "回复的消息不存在或不在当前房间"}, user_id
            )
            return

    # 保存消息到数据库
    msg = create_message(
        db=db,
        room_id=room_id,
        sender_id=user_id,
        msg_type=msg_type,
        content=content,
        reply_to=reply_to,
    )

    # 广播消息
    await manager.broadcast_to_room(
        {
            "type": "new_message",
            "message": {
                "id": msg.id,
                "room_id": msg.room_id,
                "sender_id": msg.sender_id,
                "sender_name": user.nickname,
                "sender_avatar": user.avatar,
                "msg_type": msg.msg_type,
                "content": msg.content,
                "reply_to": msg.reply_to,
                "is_pinned": msg.is_pinned,
                "attachments": [],
                "created_at": msg.created_at.isoformat() if hasattr(msg.created_at, 'isoformat') else str(msg.created_at),
                "updated_at": msg.updated_at.isoformat() if hasattr(msg.updated_at, 'isoformat') else str(msg.updated_at),
            },
        },
        room_id,
    )
