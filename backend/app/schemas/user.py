from typing import Optional, Any
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, model_validator


class UserCreate(BaseModel):
    """创建用户请求"""
    username: str = Field(..., min_length=3, max_length=100, description="用户名（邮箱）")
    password: str = Field(..., min_length=6, max_length=128, description="密码")
    nickname: Optional[str] = Field(None, min_length=1, max_length=50, description="昵称")
    email: Optional[EmailStr] = Field(None, max_length=100, description="邮箱")
    avatar: Optional[str] = Field(None, description="头像URL")


class UserUpdate(BaseModel):
    """更新用户请求"""
    username: Optional[str] = Field(None, min_length=3, max_length=50, description="用户名")
    email: Optional[EmailStr] = Field(None, max_length=100, description="邮箱")
    password: Optional[str] = Field(None, min_length=6, max_length=128, description="密码")
    old_password: Optional[str] = Field(None, min_length=1, max_length=128, description="当前密码（修改密码时必填）")
    nickname: Optional[str] = Field(None, min_length=1, max_length=50, description="昵称")
    avatar: Optional[str] = Field(None, description="头像URL")


class UserLogin(BaseModel):
    """用户登录请求"""
    username: Optional[str] = Field(
        None,
        min_length=1,
        max_length=100,
        description="兼容字段，不参与登录查找；保持 API 可拒绝历史请求中的 username",
        deprecated=True,
    )
    password: str
    email: EmailStr = Field(..., max_length=100, description="登录邮箱")

    @model_validator(mode="after")
    def check_identifier(self):
        if self.email is None:
            raise ValueError("email 为必填")
        if self.username is not None and self.username != self.email:
            raise ValueError("username 与 email 不一致，请使用邮箱登录")
        return self


class UserResponse(BaseModel):
    """用户信息响应"""
    id: int
    username: str
    nickname: str
    email: Optional[str] = None
    avatar: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}

    @classmethod
    def model_validate(cls, obj: Any) -> "UserResponse":
        # model_validate 常在 SQLAlchemy 对象上被调用；不要原地修改 ORM 状态。
        # 原先直接把 datetime 赋给 DateTime 列，会把后续 UPDATE 里的时间变成
        # ISO 字符串，导致 SQLite 报“只接受 datetime/date”。
        return super().model_validate(obj)


class TokenResponse(BaseModel):
    """令牌响应"""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
    expires_in: int = 0


class MessageCreate(BaseModel):
    """创建消息请求"""
    content: str = Field(..., min_length=1, max_length=10000, description="消息内容")


class MessageUpdate(BaseModel):
    """编辑消息请求"""
    content: str = Field(..., min_length=1, max_length=10000, description="编辑后的内容")


class Token(BaseModel):
    """令牌"""
    access_token: str
    token_type: str = "bearer"
