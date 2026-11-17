"""
消息服务层
"""
import json
import os
from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import Session

from app.core.config import settings
from app.crud import (
    get_room, is_room_member, get_user,
    create_message, get_message, get_room_messages,
    search_messages, delete_message as crud_delete_message,
    pin_message as crud_pin_message, create_attachment,
)
from app.models.message import Message
from app.models.user import User
from app.schemas.message import MessageCreate, MessageResponse, AttachmentResponse


class MessageServiceError(Exception):
    def __init__(self, message: str, error_code: str = ""):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


class MessageService:
    """消息服务"""

    @staticmethod
    def send_message(db: Session, data: MessageCreate, sender: User) -> MessageResponse:
        room = get_room(db, data.room_id)
        if not room or not room.is_active:
            raise MessageServiceError("聊天室不存在或已关闭", "MSG_001")
        if not is_room_member(db, data.room_id, sender.id):
            raise MessageServiceError("你不是该聊天室成员", "MSG_002")

        msg = create_message(db, room_id=data.room_id, sender_id=sender.id,
                             msg_type=data.msg_type or "text",
                             content=data.content or "",
                             reply_to=data.reply_to or 0)

        # 如果是文件类型，将消息写入对应聊天室的 JSON 文件
        if data.msg_type in ("file", "image"):
            MessageService._write_to_text_file(db, msg, sender)

        return MessageService._to_response(msg, sender)

    @staticmethod
    def get_messages(db: Session, room_id: int, user: User,
                     skip: int = 0, limit: int = 100) -> List[MessageResponse]:
        room = get_room(db, room_id)
        if not room or not room.is_active:
            raise MessageServiceError("聊天室不存在或已关闭", "MSG_001")
        if not is_room_member(db, room_id, user.id):
            raise MessageServiceError("你不是该聊天室成员", "MSG_002")
        messages = get_room_messages(db, room_id, skip=skip, limit=limit)
        return [MessageService._to_response(m) for m in messages]

    @staticmethod
    def search(db: Session, room_id: int, user: User, keyword: str = "",
               sender_id: Optional[int] = None, msg_type: Optional[str] = None,
               page: int = 1, page_size: int = 50) -> tuple:
        room = get_room(db, room_id)
        if not room or not room.is_active:
            raise MessageServiceError("聊天室不存在或已关闭", "MSG_001")
        if not is_room_member(db, room_id, user.id):
            raise MessageServiceError("你不是该聊天室成员", "MSG_002")
        skip = (page - 1) * page_size
        messages = search_messages(db, room_id, keyword=keyword,
                                   sender_id=sender_id, msg_type=msg_type,
                                   skip=skip, limit=page_size)
        total = len(messages)
        results = [MessageService._to_response(m) for m in messages]
        return results, total

    @staticmethod
    def delete_message(db: Session, message_id: int, user: User) -> bool:
        msg = get_message(db, message_id)
        if not msg:
            raise MessageServiceError("消息不存在", "MSG_003")
        if msg.sender_id != user.id and user.role != "admin":
            raise MessageServiceError("无权删除此消息", "MSG_004")
        return crud_delete_message(db, message_id)

    @staticmethod
    def pin_message(db: Session, message_id: int, user: User) -> bool:
        msg = get_message(db, message_id)
        if not msg:
            raise MessageServiceError("消息不存在", "MSG_003")
        room = get_room(db, msg.room_id)
        if not room:
            raise MessageServiceError("聊天室不存在", "MSG_001")
        if room.owner_id != user.id and user.role != "admin":
            raise MessageServiceError("无权置顶消息", "MSG_004")
        return crud_pin_message(db, message_id)

    @staticmethod
    def _write_to_text_file(db: Session, msg: Message, sender: User):
        """将文件/图片消息写入聊天室对应的文本文件"""
        try:
            msg_dir = os.path.join(settings.UPLOAD_DIR, "messages", str(msg.room_id))
            os.makedirs(msg_dir, exist_ok=True)
            file_path = os.path.join(msg_dir, f"{msg.id:06d}.json")
            entry = {
                "id": msg.id,
                "room_id": msg.room_id,
                "sender_id": msg.sender_id,
                "sender_name": sender.nickname,
                "msg_type": msg.msg_type,
                "content": msg.content,
                "reply_to": msg.reply_to,
                "created_at": msg.created_at.isoformat() if msg.created_at else datetime.now().isoformat(),
            }
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(entry, f, ensure_ascii=False, indent=2)
        except Exception:
            pass  # 非关键逻辑，不阻塞消息发送

    @staticmethod
    def _to_response(msg: Message, sender: Optional[User] = None) -> MessageResponse:
        if sender is None and msg.sender:
            sender = msg.sender
        resp = MessageResponse.model_validate(msg)
        if sender:
            resp.sender_name = sender.nickname or sender.username
            resp.sender_avatar = sender.avatar or ""
        if msg.attachments:
            resp.attachments = [AttachmentResponse.model_validate(a) for a in msg.attachments]
        return resp
