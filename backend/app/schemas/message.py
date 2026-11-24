from typing import Optional, List, Any
from datetime import datetime
from pydantic import BaseModel, Field


class AttachmentResponse(BaseModel):
    id: int
    message_id: int
    filename: str
    original_name: str
    file_size: int
    mime_type: str
    created_at: str

    model_config = {"from_attributes": True}

    @classmethod
    def model_validate(cls, obj: Any) -> "AttachmentResponse":
        if hasattr(obj, "created_at") and isinstance(obj.created_at, datetime):
            obj.created_at = obj.created_at.isoformat()
        return super().model_validate(obj)


class MessageCreate(BaseModel):
    room_id: Optional[int] = Field(None, description="聊天室ID")
    private_chat_id: Optional[int] = Field(None, description="私聊会话ID")
    msg_type: Optional[str] = Field(default="text", pattern=r"^(text|image|file|system|notice)$")
    content: Optional[str] = Field(default="", description="内容")
    reply_to: Optional[int] = Field(default=0, description="回复的消息ID")


class MessageResponse(BaseModel):
    id: int
    room_id: Optional[int] = None
    private_chat_id: Optional[int] = None
    sender_id: int
    sender_name: str = ""
    sender_avatar: str = ""
    msg_type: str
    content: str
    reply_to: int
    is_pinned: bool
    attachments: List[AttachmentResponse] = []
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}

    @classmethod
    def model_validate(cls, obj: Any) -> "MessageResponse":
        if hasattr(obj, "created_at") and isinstance(obj.created_at, datetime):
            obj.created_at = obj.created_at.isoformat()
        if hasattr(obj, "updated_at") and isinstance(obj.updated_at, datetime):
            obj.updated_at = obj.updated_at.isoformat()
        return super().model_validate(obj)


class MessageSearch(BaseModel):
    room_id: int
    keyword: Optional[str] = ""
    sender_id: Optional[int] = None
    msg_type: Optional[str] = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)
