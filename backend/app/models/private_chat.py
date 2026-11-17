"""
私聊模型
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.database import Base


class PrivateChat(Base):
    """私聊会话模型"""
    __tablename__ = "private_chats"

    id = Column(Integer, primary_key=True, index=True)
    user1_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    user2_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    user1 = relationship("User", foreign_keys=[user1_id], back_populates="private_chats_initiated")
    user2 = relationship("User", foreign_keys=[user2_id], back_populates="private_chats_received")
    messages = relationship("Message", back_populates="private_chat", lazy="dynamic")
