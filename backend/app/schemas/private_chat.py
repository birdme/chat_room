"""私聊会话 Schema"""
from typing import Optional
from datetime import datetime

from pydantic import BaseModel


class PrivateChatBase(BaseModel):
    pass


class PrivateChatCreate(BaseModel):
    user2_id: int


class PrivateChatResponse(BaseModel):
    id: int
    user1_id: int
    user2_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PrivateChatWithUserResponse(PrivateChatResponse):
    """带对方用户信息的私聊响应"""
    other_user_id: int
    other_username: str
    other_nickname: Optional[str] = None
    last_message: Optional[str] = None
    last_message_time: Optional[datetime] = None
    unread_count: int = 0
