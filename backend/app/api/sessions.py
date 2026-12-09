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
from app.websocket.manager import manager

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
        # 对自己（当前登录用户）的会话显示完整 IP，其他用户匿名化
        if s.user_id == current_user.id:
            display_ip = s.ip
            display_session_id = s.session_id  # 自己可看到完整 session_id 用于调试
        else:
            display_ip = _mask_ip(s.ip)
            display_session_id = ""
        result.append({
            "session_id": display_session_id,
            "user_id": s.user_id,
            "username": s.username,
            "nickname": s.nickname,
            "ip": display_ip,
            "terminal_type": s.terminal_type,
            "is_online": s.is_active,
            "connected_at": s.created_at.isoformat() if s.created_at else None,
        })
    return result


def _mask_ip(ip: str) -> str:
    """匿名化 IP 地址，只显示前两段网段"""
    if not ip or ip == "unknown":
        return "unknown"
    parts = ip.split(".")
    if len(parts) == 4:
        return f"{parts[0]}.{parts[1]}.*.*"
    # IPv6 或其他格式直接隐藏
    return "***"


@router.post("/logout")
async def logout(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """退出登录，使当前用户的活跃会话失效"""
    deactivate_user_sessions(db, current_user.id)
    # 同时断开该用户的所有 WebSocket 连接
    # 异步关闭，避免阻塞 HTTP 响应
    import asyncio
    async def _close_user_connections():
        conns = manager.active_connections.get(current_user.id, [])
        for conn in conns:
            try:
                await conn["ws"].close(code=1001, reason="用户已退出登录")
            except Exception:
                pass
        manager.active_connections.pop(current_user.id, None)
    try:
        asyncio.create_task(_close_user_connections())
    except Exception:
        pass
    return {"message": "已退出登录"}
