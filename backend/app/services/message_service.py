"""
消息服务层
"""
from typing import Optional, List
from datetime import datetime
from sqlalchemy.orm import Session

from app.crud import (
    get_room, is_room_member,
    is_room_admin,
    create_message, get_message, get_room_messages, get_private_messages,
    search_messages, delete_message as crud_delete_message,
    pin_message as crud_pin_message,
    get_private_chat, is_private_chat_participant,
)
from app.models.message import Message
from app.models.user import User
from app.schemas.message import MessageCreate, MessageResponse, AttachmentResponse
from app.services.chat_record_service import ChatRecordService


class MessageServiceError(Exception):
    """消息服务异常"""
    def __init__(self, message: str, error_code: str = ""):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


class MessageService:
    """消息服务"""

    @staticmethod
    def send_message(db: Session, data: MessageCreate, sender: User) -> MessageResponse:
        private_chat_user1_id = None
        private_chat_user2_id = None

        if data.room_id:
            room = get_room(db, data.room_id)
            if not room or not room.is_active:
                raise MessageServiceError("聊天室不存在或已关闭", "MSG_001")
            if not is_room_member(db, data.room_id, sender.id):
                raise MessageServiceError("你不是该聊天室成员", "MSG_002")
        elif data.private_chat_id:
            chat = get_private_chat(db, data.private_chat_id)
            if not chat:
                raise MessageServiceError("私聊会话不存在", "MSG_005")
            if not is_private_chat_participant(db, data.private_chat_id, sender.id):
                raise MessageServiceError("你不是该私聊的参与者", "MSG_002")
            private_chat_user1_id = chat.user1_id
            private_chat_user2_id = chat.user2_id
        else:
            raise MessageServiceError("必须指定聊天室或私聊会话", "MSG_005")

        msg = create_message(db, room_id=data.room_id,
                             private_chat_id=data.private_chat_id,
                             sender_id=sender.id,
                             msg_type=data.msg_type or "text",
                             content=data.content or "",
                             reply_to=data.reply_to or 0)

        # 核心设计要求：同步写入 JSONL 聊天记录文件
        sender_name = sender.nickname or sender.username
        attachments = []
        if msg.attachments:
            attachments = [{
                "filename": a.filename,
                "original_name": a.original_name,
                "file_path": a.file_path,
                "file_size": a.file_size,
                "mime_type": a.mime_type,
            } for a in msg.attachments]

        if data.room_id:
            ChatRecordService.append_room_message(
                message_id=msg.id,
                sender_id=sender.id,
                sender_name=sender_name,
                content=data.content or "",
                msg_type=data.msg_type or "text",
                room_id=data.room_id,
                reply_to=data.reply_to or 0,
                attachments=attachments,
            )
        elif data.private_chat_id and private_chat_user1_id and private_chat_user2_id:
            ChatRecordService.append_private_message(
                message_id=msg.id,
                sender_id=sender.id,
                sender_name=sender_name,
                content=data.content or "",
                msg_type=data.msg_type or "text",
                chat_user1_id=private_chat_user1_id,
                chat_user2_id=private_chat_user2_id,
                private_chat_id=data.private_chat_id,
                reply_to=data.reply_to or 0,
                attachments=attachments,
            )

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
    def get_private_messages(db: Session, private_chat_id: int, user: User,
                             skip: int = 0, limit: int = 100) -> List[MessageResponse]:
        """获取私聊历史消息"""
        chat = get_private_chat(db, private_chat_id)
        if not chat:
            raise MessageServiceError("私聊会话不存在", "MSG_005")
        if not is_private_chat_participant(db, private_chat_id, user.id):
            raise MessageServiceError("你不是该私聊的参与者", "MSG_002")
        messages = get_private_messages(db, private_chat_id, skip=skip, limit=limit)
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
        if msg.sender_id != user.id and not (
            msg.room_id and is_room_admin(db, msg.room_id, user.id)
        ):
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
        if not is_room_admin(db, room.id, user.id):
            raise MessageServiceError("无权置顶消息", "MSG_004")
        return crud_pin_message(db, message_id)

    @staticmethod
    def _to_response(msg: Message, sender: Optional[User] = None) -> MessageResponse:
        if sender is None and msg.sender:
            sender = msg.sender

        def _dt_str(v):
            if isinstance(v, datetime):
                return v.isoformat()
            return v if v else ""

        return MessageResponse(
            id=msg.id,
            room_id=getattr(msg, "room_id", None),
            private_chat_id=getattr(msg, "private_chat_id", None),
            sender_id=msg.sender_id,
            sender_name=sender.nickname or sender.username if sender else f"用户{msg.sender_id}",
            sender_avatar=sender.avatar or "" if sender and sender.avatar else "",
            msg_type=msg.msg_type or "text",
            content=msg.content or "",
            reply_to=getattr(msg, "reply_to", 0) or 0,
            is_pinned=getattr(msg, "is_pinned", False) or False,
            created_at=_dt_str(msg.created_at),
            updated_at=_dt_str(getattr(msg, "updated_at", "")),
            attachments=[AttachmentResponse.model_validate(a) for a in msg.attachments] if msg.attachments else [],
        )
