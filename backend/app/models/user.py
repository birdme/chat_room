"""
用户模型
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    nickname = Column(String(50), nullable=False)
    avatar = Column(String(255), default="")
    email = Column(String(100), default="")
    role = Column(String(20), default="user")
    is_active = Column(Boolean, default=True)
    last_login = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    messages = relationship("Message", back_populates="sender", lazy="dynamic")
    rooms = relationship("Room", secondary="room_members", back_populates="members")
    private_chats_initiated = relationship("PrivateChat", foreign_keys="PrivateChat.user1_id", back_populates="user1", lazy="dynamic")
    private_chats_received = relationship("PrivateChat", foreign_keys="PrivateChat.user2_id", back_populates="user2", lazy="dynamic")
