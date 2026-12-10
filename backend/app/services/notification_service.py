"""
全局通知服务
通过 WebSocket 通知通道向用户推送消息通知
"""
import logging
from typing import Optional



logger = logging.getLogger(__name__)


async def send_message_notification(
    message_data: dict,
    room_id: Optional[int] = None,
    private_chat_id: Optional[int] = None,
    sender_id: Optional[int] = None,
):
    """向相关用户发送新消息通知（通过全局通知通道）"""
    user_ids = []

    if room_id is not None:
        from app.database import SessionLocal
        from app.crud.room import get_room_members
        db = SessionLocal()
        try:
            members = get_room_members(db, room_id)
            user_ids = [m.id for m in members if m.id != sender_id]
        finally:
            db.close()
    elif private_chat_id is not None:
        from app.database import SessionLocal
        from app.crud.private_chat import get_private_chat
        db = SessionLocal()
        try:
            chat = get_private_chat(db, private_chat_id)
            if chat:
                user_ids = [
                    uid for uid in (chat.user1_id, chat.user2_id)
                    if uid != sender_id
                ]
        finally:
            db.close()

    if not user_ids:
        return

    notification = {
        "type": "new_message_notification",
        "message": message_data,
    }
    from app.websocket.manager import manager
    await manager.send_notification(notification, user_ids)
