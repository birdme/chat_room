"""
登录会话 CRUD 操作
"""
from typing import List, Optional
from datetime import datetime, timezone, timedelta

from sqlalchemy.orm import Session

from app.models.login_session import LoginSession
from app.core.config import settings


def create_login_session(
    db: Session,
    user_id: int,
    username: str,
    nickname: str = "",
    ip: str = "",
    terminal_type: str = "pc",
) -> LoginSession:
    """创建登录会话"""
    session = LoginSession(
        user_id=user_id,
        username=username,
        nickname=nickname,
        ip=ip,
        terminal_type=terminal_type,
        is_active=True,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_active_sessions(db: Session) -> List[LoginSession]:
    """获取所有活跃会话"""
    now = datetime.now(timezone.utc)
    # 先更新过期的会话
    expired = (
        db.query(LoginSession)
        .filter(
            LoginSession.is_active.is_(True),
            LoginSession.expires_at.isnot(None),
            LoginSession.expires_at < now,
        )
        .all()
    )
    for row in expired:
        row.is_active = False
    db.commit()
    results = (
        db.query(LoginSession)
        .filter(LoginSession.is_active.is_(True))
        .order_by(LoginSession.created_at.desc())
        .all()
    )
    # 按 user_id 去重：同一用户保留最新的一条 session
    seen = set()
    deduped = []
    for row in results:
        if row.user_id not in seen:
            seen.add(row.user_id)
            deduped.append(row)
    return deduped


def get_active_sessions_by_user(db: Session, user_id: int) -> List[LoginSession]:
    """获取某用户的活跃会话"""
    return (
        db.query(LoginSession)
        .filter(LoginSession.user_id == user_id, LoginSession.is_active.is_(True))
        .all()
    )


def deactivate_session(db: Session, session_id: str) -> bool:
    """使会话失效"""
    row = db.query(LoginSession).filter(LoginSession.session_id == session_id).first()
    if not row:
        return False
    row.is_active = False
    db.commit()
    return True


def deactivate_user_sessions(db: Session, user_id: int) -> bool:
    """使某用户所有会话失效"""
    rows = (
        db.query(LoginSession)
        .filter(LoginSession.user_id == user_id, LoginSession.is_active.is_(True))
        .all()
    )
    for row in rows:
        row.is_active = False
    db.commit()
    return len(rows) > 0


def update_session_active(db: Session, session_id: str, is_active: bool = True) -> bool:
    """更新会话活跃状态"""
    row = db.query(LoginSession).filter(LoginSession.session_id == session_id).first()
    if not row:
        return False
    row.is_active = is_active
    db.commit()
    return True


def get_session_by_session_id(db: Session, session_id: str) -> Optional[LoginSession]:
    """根据 session_id 获取会话"""
    return db.query(LoginSession).filter(LoginSession.session_id == session_id).first()
