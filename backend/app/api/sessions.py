"""
登录会话 API 路由
"""
from typing import List
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.security import get_current_active_user
from app.models.user import User
from app.crud.login_session import get_active_sessions, deactivate_user_sessions

router = APIRouter(prefix="/api/sessions", tags=["会话"])


@router.get("/active")
def get_active_sessions_api(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    获取所有活跃会话列表（含终端类型、IP、用户信息）
    按会话粒度返回，同一用户可返回多行（不同终端）
    """
    sessions = get_active_sessions(db)
    result = []
    for s in sessions:
        result.append({
            "session_id": s.session_id,
            "user_id": s.user_id,
            "username": s.username,
            "nickname": s.nickname,
            "ip": s.ip,
            "terminal_type": s.terminal_type,
            "is_online": s.is_active,
            "connected_at": s.created_at.isoformat() if s.created_at else None,
        })
    return result


@router.post("/logout")
def logout(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """退出登录，使当前用户的活跃会话失效"""
    deactivate_user_sessions(db, current_user.id)
    return {"message": "已退出登录"}
