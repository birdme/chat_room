"""
用户 CRUD
"""
from typing import Optional, List
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.models.user import User
from app.core.security import hash_password, verify_password


def get_user(db: Session, user_id: int) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()


def get_user_by_username(db: Session, username: str) -> Optional[User]:
    return db.query(User).filter(User.username == username).first()


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """通过邮箱查找用户"""
    return db.query(User).filter(User.email == email).first()


def get_users(db: Session, skip: int = 0, limit: int = 100,
              keyword: str = "") -> List[User]:
    query = db.query(User)
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            User.username.like(like) | User.nickname.like(like)
        )
    return query.offset(skip).limit(limit).all()


def count_users(db: Session, keyword: str = "") -> int:
    """统计符合条件的用户总数"""
    query = db.query(User)
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            User.username.like(like) | User.nickname.like(like)
        )
    return query.count()


def create_user(db: Session, username: str, password: str, nickname: str,
                email: str = "", avatar: str = "") -> User:
    user = User(
        username=username,
        password_hash=hash_password(password),
        nickname=nickname,
        email=email,
        avatar=avatar,
        last_login=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user_id: int, **kwargs) -> Optional[User]:
    user = get_user(db, user_id)
    if not user:
        return None
    if "password" in kwargs:
        kwargs["password_hash"] = hash_password(kwargs.pop("password"))
    for key, value in kwargs.items():
        if value is not None and hasattr(user, key):
            setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return user


def update_last_login(db: Session, user_id: int) -> Optional[User]:
    user = get_user(db, user_id)
    if user:
        user.last_login = datetime.now(timezone.utc)
        db.commit()
        db.refresh(user)
    return user


def authenticate_user(db: Session, username: Optional[str] = None,
                      email: Optional[str] = None, password: str = "") -> Optional[User]:
    """仅按邮箱认证用户；username 不作为登录标识。"""
    # username 仅保留在签名中以避免调用方编译期报错；
    # 身份判定完全由 email 决定，不使用 username 查找。
    if not email:
        return None
    user = get_user_by_email(db, email)
    if username and user and user.username != username:
        # 防御性校验：即使调用方误传 username，也不能绕过邮箱身份。
        return None
    if not user or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user
