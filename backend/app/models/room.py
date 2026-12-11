"""
聊天室模型
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Table, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base
from app.core.config import settings
from app.utils.time import utc_now


room_members = Table(
    "room_members",
    Base.metadata,
    Column("room_id", Integer, ForeignKey("rooms.id"), primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id"), primary_key=True),
    Column("joined_at", DateTime, default=utc_now),
    Column("role", String(20), default="member"),
)


ROOM_ROLE_FOUNDER = "founder"
ROOM_ROLE_ADMIN = "admin"
ROOM_ROLE_MEMBER = "member"
ROOM_ROLES = (ROOM_ROLE_FOUNDER, ROOM_ROLE_ADMIN, ROOM_ROLE_MEMBER)


class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, default="")
    type = Column(String(20), default="group")
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    max_members = Column(Integer, default=settings.DEFAULT_MAX_MEMBERS)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    owner = relationship("User", foreign_keys=[owner_id])
    members = relationship("User", secondary=room_members, back_populates="rooms", lazy="dynamic")
    messages = relationship("Message", back_populates="room", lazy="dynamic")
