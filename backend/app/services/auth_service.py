"""
认证服务层
"""
from typing import Optional
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token
from app.crud import (
    create_user, authenticate_user, get_user_by_username,
    get_user_by_email, update_user, update_last_login,
    create_login_session,
)
from app.crud.login_session import renew_login_session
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
    def _create_session_and_token(
        db: Session,
        user: User,
        client_info: Optional[dict] = None,
    ) -> tuple:
        """创建登录会话并生成携带 session_id 的 token"""
        login_session = create_login_session(
            db,
            user_id=user.id,
            username=user.username,
            nickname=user.nickname,
            ip=client_info.get("ip", "") if client_info else "",
            terminal_type=client_info.get("terminal_type", "pc") if client_info else "pc",
        )
        token = create_access_token(data={
            "sub": str(user.id),
            "session_id": login_session.session_id,
        })
        return token, settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60

    @staticmethod
    def register(db: Session, data: UserCreate,
                 client_info: Optional[dict] = None) -> AuthResult:
        email = data.email or data.username
        existing = get_user_by_username(db, data.username)
        if existing:
            return AuthResult(success=False, message="邮箱已被注册", error_code="AUTH_001")
        if email and get_user_by_email(db, email):
            return AuthResult(success=False, message="邮箱已被注册", error_code="AUTH_001")
        nickname = data.nickname or email.split("@", 1)[0]
        try:
            user = create_user(db, username=data.username, password=data.password,
                               nickname=nickname, email=email or "",
                               avatar=data.avatar or "")
        except Exception as e:
            return AuthResult(success=False, message=f"注册失败: {str(e)}", error_code="AUTH_001")
        token, expires_in = AuthService._create_session_and_token(db, user, client_info)
        return AuthResult(success=True, message="注册成功", access_token=token,
                          expires_in=expires_in, user=user)

    @staticmethod
    def login(db: Session, data: UserLogin, client_info: Optional[dict] = None) -> AuthResult:
        user = authenticate_user(db, username=data.username, email=data.email, password=data.password)
        if not user:
            return AuthResult(success=False, message="邮箱或密码错误", error_code="AUTH_002")
        if not user.is_active:
            return AuthResult(success=False, message="账号已被禁用", error_code="AUTH_002")
        update_last_login(db, user.id)
        token, expires_in = AuthService._create_session_and_token(db, user, client_info)
        return AuthResult(success=True, message="登录成功", access_token=token,
                          expires_in=expires_in, user=user)

    @staticmethod
    def refresh_token(db: Session, user: User, session_id: Optional[str] = None) -> AuthResult:
        """刷新当前登录会话对应的 token。

        传入 session_id（当前 token 中携带的值）时，会同时延长数据库会话；
        不传时拒绝刷新，避免生成无法关联会话、无法按终端登出的游离 token。
        """
        if not session_id:
            return AuthResult(
                success=False,
                message="Token 中缺少登录会话，无法刷新",
                error_code="AUTH_002",
            )
        login_session = renew_login_session(db, session_id, user.id)
        if login_session is None:
            return AuthResult(
                success=False,
                message="登录会话已失效或不存在",
                error_code="AUTH_002",
                user=user,
            )
        token = create_access_token(data={
            "sub": str(user.id),
            "session_id": login_session.session_id,
        })
        return AuthResult(success=True, message="Token刷新成功", access_token=token,
                          expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60, user=user)

    @staticmethod
    def get_profile(user: User) -> UserResponse:
        return UserResponse.model_validate(user)

    @staticmethod
    def update_profile(db: Session, user_id: int, data: UserUpdate) -> Optional[User]:
        # 安全校验：如果尝试修改密码，必须提供 old_password 且校验通过
        if data.password:
            if not data.old_password:
                raise ValueError("修改密码时必须提供当前密码（old_password）")
            from app.core.security import verify_password
            from app.crud import get_user
            user = get_user(db, user_id)
            if not user:
                return None
            if not verify_password(data.old_password, user.password_hash):
                raise ValueError("当前密码不正确")
        kwargs = data.model_dump(exclude_unset=True)
        # 不把 old_password 传给 update_user（它不认识这个字段）
        kwargs.pop("old_password", None)
        return update_user(db, user_id, **kwargs)
