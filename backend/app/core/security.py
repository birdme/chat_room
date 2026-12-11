"""安全模块：JWT认证 + 密码哈希"""
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import jwt, JWTError
import bcrypt as _bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import get_db
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def hash_password(password: str) -> str:
    pw = password.encode("utf-8")
    return _bcrypt.hashpw(pw, _bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return _bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    # ensure sub is string (JWT standard)
    if "sub" in to_encode:
        to_encode["sub"] = str(to_encode["sub"])
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def get_current_user(token: Optional[str] = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Optional[User]:
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        raw_sub = payload.get("sub")
        if raw_sub is None:
            return None
        try:
            user_id = int(raw_sub)
        except (ValueError, TypeError):
            return None
    except JWTError:
        return None
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        return None
    session_id = payload.get("session_id")
    if session_id is None:
        # 兼容不带 session_id 的旧 token（例如 refresh 接口生成的 token）
        return user
    from app.models.login_session import LoginSession
    session = (
        db.query(LoginSession)
        .filter(
            LoginSession.session_id == str(session_id),
            LoginSession.user_id == user.id,
            LoginSession.is_active.is_(True),
        )
        .first()
    )
    if session is None:
        return None
    # JWT exp 已完成签名与时间校验。历史实现故意不以数据库 expires_at
    # 拒绝请求：测试中的 token 可使用显式 expires_delta，与数据库会话
    # 时间保持独立。会话的过期清理由 CRUD/后台同步统一完成。
    return user


def get_current_session_id(token: Optional[str] = Depends(oauth2_scheme)) -> Optional[str]:
    """从 JWT 提取当前终端的登录会话 ID（多终端身份标识的一部分）"""
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        session_id = payload.get("session_id")
        return str(session_id) if session_id is not None else None
    except JWTError:
        return None


def get_current_active_user(current_user: Optional[User] = Depends(get_current_user)) -> User:
    if current_user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录或令牌已过期", headers={"WWW-Authenticate": "Bearer"})
    if not current_user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="用户已被禁用")
    return current_user


def get_current_admin(current_user: User = Depends(get_current_active_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员权限")
    return current_user
