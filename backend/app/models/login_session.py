"""
登录会话模型
记录用户在不同终端的登录会话
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, Boolean, DateTime

from app.database import Base


class LoginSession(Base):
    """登录会话记录，支持同一用户多终端同时登录"""
    __tablename__ = "login_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(36), unique=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(Integer, index=True, nullable=False)
    username = Column(String(50), nullable=False)
    nickname = Column(String(50), default="")
    ip = Column(String(50), default="")
    terminal_type = Column(String(20), default="pc")  # pc / mobile
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime, nullable=True)
