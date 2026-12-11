from typing import Optional, List, Any
from datetime import datetime
from pydantic import BaseModel, Field


class RoomCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="聊天室名称")
    description: Optional[str] = Field(default="", description="简介")
    type: Optional[str] = Field(default="group", pattern=r"^(group|private)$")
    max_members: Optional[int] = Field(default=200, ge=1, le=10000)


class RoomUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    max_members: Optional[int] = Field(None, ge=1, le=10000)
    is_active: Optional[bool] = None


class RoomInviteCreate(BaseModel):
    invitee_id: int = Field(..., gt=0)


class RoomInviteResponse(BaseModel):
    id: int
    room_id: int
    inviter_id: int
    invitee_id: int
    status: str
    room_name: str = ""
    inviter_name: str = ""

    model_config = {"from_attributes": True}


class RoomMemberResponse(BaseModel):
    id: int
    username: str
    nickname: str
    avatar: str
    role: str

    model_config = {"from_attributes": True}


class RoomResponse(BaseModel):
    id: int
    name: str
    description: str
    type: str
    owner_id: int
    max_members: int
    is_active: bool
    member_count: int = 0
    online_count: int = 0
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}

    @classmethod
    def model_validate(cls, obj: Any) -> "RoomResponse":
        if hasattr(obj, "created_at") and isinstance(obj.created_at, datetime):
            obj.created_at = obj.created_at.isoformat()
        if hasattr(obj, "updated_at") and isinstance(obj.updated_at, datetime):
            obj.updated_at = obj.updated_at.isoformat()
        return super().model_validate(obj)
