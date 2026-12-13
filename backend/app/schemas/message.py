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
    # /static/ 下的相对访问路径，供前端直接预览图片；不含鉴权信息。
    url: str = ""
    created_at: str

    model_config = {"from_attributes": True}

    @classmethod
    def model_validate(cls, obj: Any) -> "AttachmentResponse":
        data = {}
        for key in ("id", "message_id", "filename", "original_name",
                    "file_size", "mime_type", "created_at"):
            data[key] = getattr(obj, key, None)
        file_path = getattr(obj, "file_path", None)
        if file_path:
            data["url"] = "/static/" + str(file_path).replace("\\", "/").lstrip("/")
        if isinstance(data.get("created_at"), datetime):
            data["created_at"] = data["created_at"].isoformat()
        return super().model_validate(data)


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


class MessageSearch(BaseModel):
    room_id: int
    keyword: Optional[str] = ""
    sender_id: Optional[int] = None
    msg_type: Optional[str] = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=200)
