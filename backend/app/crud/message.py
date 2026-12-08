"""
消息 CRUD
"""
from typing import Optional, List
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import desc

from app.models.message import Message
from app.models.attachment import Attachment


def create_message(db: Session, room_id: Optional[int] = None, sender_id: int = 0,
                   private_chat_id: Optional[int] = None,
                   msg_type: str = "text", content: str = "",
                   reply_to: int = 0) -> Message:
    msg = Message(
        room_id=room_id,
        private_chat_id=private_chat_id,
        sender_id=sender_id,
        msg_type=msg_type,
        content=content,
        reply_to=reply_to,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def get_message(db: Session, message_id: int) -> Optional[Message]:
    return (
        db.query(Message)
        .options(joinedload(Message.sender))
        .filter(Message.id == message_id)
        .first()
    )


def get_room_messages(db: Session, room_id: int, skip: int = 0,
                      limit: int = 100) -> List[Message]:
    return (
        db.query(Message)
        .options(joinedload(Message.sender))
        .filter(Message.room_id == room_id, Message.is_deleted.is_(False))
        .order_by(desc(Message.created_at))
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_private_messages(db: Session, private_chat_id: int, skip: int = 0,
                         limit: int = 100) -> List[Message]:
    """获取私聊历史消息"""
    return (
        db.query(Message)
        .options(joinedload(Message.sender))
        .filter(
            Message.private_chat_id == private_chat_id,
            Message.is_deleted.is_(False),
        )
        .order_by(desc(Message.created_at))
        .offset(skip)
        .limit(limit)
        .all()
    )


def search_messages(db: Session, room_id: int, keyword: str = "",
                    sender_id: Optional[int] = None,
                    msg_type: Optional[str] = None,
                    skip: int = 0, limit: int = 50) -> List[Message]:
    query = (
        db.query(Message)
        .options(joinedload(Message.sender))
        .filter(Message.room_id == room_id, Message.is_deleted.is_(False))
    )
    if keyword:
        query = query.filter(Message.content.contains(keyword))
    if sender_id:
        query = query.filter(Message.sender_id == sender_id)
    if msg_type:
        query = query.filter(Message.msg_type == msg_type)
    return query.order_by(desc(Message.created_at)).offset(skip).limit(limit).all()


def delete_message(db: Session, message_id: int) -> bool:
    msg = db.query(Message).filter(Message.id == message_id).first()
    if not msg:
        return False
    msg.is_deleted = True
    db.commit()
    return True


def pin_message(db: Session, message_id: int) -> bool:
    msg = db.query(Message).filter(Message.id == message_id).first()
    if not msg:
        return False
    msg.is_pinned = not msg.is_pinned
    db.commit()
    return True


def create_attachment(db: Session, message_id: int, filename: str,
                      original_name: str, file_path: str,
                      file_size: int = 0, mime_type: str = "") -> Attachment:
    att = Attachment(
        message_id=message_id,
        filename=filename,
        original_name=original_name,
        file_path=file_path,
        file_size=file_size,
        mime_type=mime_type,
    )
    db.add(att)
    db.commit()
    db.refresh(att)
    return att
