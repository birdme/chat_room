"""
认证服务层
"""
from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.crud import (
    create_user, authenticate_user, get_user, get_user_by_username,
    update_user, update_last_login, get_users,
)
from app.models.user import User
from app.schemas.user import UserCreate, UserLogin, UserUpdate, UserResponse, TokenResponse


class AuthResult:
    """认证结果"""
    def __init__(self, success: bool = False, message: str = "",
                 access_token: str = "", expires_in: int = 0,
                 user: Optional[User] = None, error_code: str = ""):
        self.success = success
        self.message = message
        self.access_token = access_token
        self.expires_in = expires_in
        self.user = user
        self.error_code = error_code


class AuthService:
    """认证服务"""

    @staticmethod
    def register(db: Session, data: UserCreate) -> AuthResult:
        existing = get_user_by_username(db, data.username)
        if existing:
            return AuthResult(success=False, message="用户名已存在", error_code="AUTH_001")
        if data.email:
            from app.crud.user import get_user_by_email
            if get_user_by_email(db, data.email):
                return AuthResult(success=False, message="邮箱已被注册", error_code="AUTH_001")
        try:
            user = create_user(db, username=data.username, password=data.password,
                               nickname=data.nickname, email=data.email or "",
                               avatar=data.avatar or "")
        except Exception as e:
            return AuthResult(success=False, message=f"注册失败: {str(e)}", error_code="AUTH_001")
        token = create_access_token(data={"sub": str(user.id)})
        return AuthResult(success=True, message="注册成功", access_token=token,
                          expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60, user=user)

    @staticmethod
    def login(db: Session, data: UserLogin, client_info: Optional[str] = None) -> AuthResult:
        user = authenticate_user(db, username=data.username, email=data.email, password=data.password)
        if not user:
            return AuthResult(success=False, message="用户名/邮箱或密码错误", error_code="AUTH_002")
        if not user.is_active:
            return AuthResult(success=False, message="账号已被禁用", error_code="AUTH_002")
        update_last_login(db, user.id)
        token = create_access_token(data={"sub": str(user.id)})
        return AuthResult(success=True, message="登录成功", access_token=token,
                          expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60, user=user)

    @staticmethod
    def refresh_token(user: User) -> AuthResult:
        token = create_access_token(data={"sub": str(user.id)})
        return AuthResult(success=True, message="Token刷新成功", access_token=token,
                          expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60, user=user)

    @staticmethod
    def get_profile(user: User) -> UserResponse:
        return UserResponse.model_validate(user)

    @staticmethod
    def update_profile(db: Session, user_id: int, data: UserUpdate) -> Optional[User]:
        kwargs = data.model_dump(exclude_unset=True)
        return update_user(db, user_id, **kwargs)
