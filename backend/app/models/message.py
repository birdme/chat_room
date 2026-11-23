import json
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, Index
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.database import Base


class MessageType:
    TEXT = "text"
    IMAGE = "image"
    FILE = "file"
    SYSTEM = "system"
    NOTICE = "notice"


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_room_created", "room_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(Integer, ForeignKey("rooms.id"), index=True, nullable=True)
    private_chat_id = Column(Integer, ForeignKey("private_chats.id"), index=True, nullable=True)
    read_users = Column(Text, default="[]", comment="JSON array of user IDs who have read this message")
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    msg_type = Column(String(20), default=MessageType.TEXT)
    content = Column(Text, default="")
    reply_to = Column(Integer, default=0)
    is_pinned = Column(Boolean, default=False, index=True)
    is_deleted = Column(Boolean, default=False)
    mentions = Column(Text, default="[]", comment="JSON array of mentioned user IDs")
    edit_history = Column(Text, default="[]", comment="JSON array of {content, edited_at}")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    sender = relationship("User", foreign_keys=[sender_id])
    room = relationship("Room", back_populates="messages")
    private_chat = relationship("PrivateChat", back_populates="messages")
    attachments = relationship("Attachment", back_populates="message", lazy="selectin")

    def get_mentions_list(self):
        if not self.mentions:
            return []
        try:
            return json.loads(self.mentions)
        except (json.JSONDecodeError, TypeError):
            return []

    def get_edit_history_list(self):
        if not self.edit_history:
            return []
        try:
            return json.loads(self.edit_history)
        except (json.JSONDecodeError, TypeError):
            return []
