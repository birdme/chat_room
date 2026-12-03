"""
登录会话 CRUD 操作
"""
from typing import List, Optional
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.login_session import LoginSession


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
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_active_sessions(db: Session) -> List[LoginSession]:
    """获取所有活跃会话"""
    return (
        db.query(LoginSession)
        .filter(LoginSession.is_active.is_(True))
        .order_by(LoginSession.created_at.desc())
        .all()
    )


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
