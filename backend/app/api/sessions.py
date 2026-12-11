"""
登录会话 API 路由
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.security import get_current_active_user, get_current_session_id
from app.models.user import User
from app.crud.login_session import (
    get_active_sessions,
    get_active_sessions_by_user,
    deactivate_user_sessions,
)
from app.websocket.manager import manager

router = APIRouter(prefix="/api/sessions", tags=["会话"])


@router.get("/active")
def get_active_sessions_api(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    获取所有活跃会话列表（含用户信息与终端数）
    默认按用户粒度返回；同一用户多个终端时，仅返回终端数。
    展开用户后可按用户查询终端详情，终端信息包含类型和 IP。
    """
    sessions = get_active_sessions(db)
    result = []
    for s in sessions:
        user = next((item for item in result if item["user_id"] == s.user_id), None)
        if user is None:
            user = {
                "user_id": s.user_id,
                "username": s.username,
                "nickname": s.nickname,
                "is_online": True,
                "terminal_count": 1,
            }
            result.append(user)
        else:
            user["terminal_count"] += 1
    return result


@router.get("/active/{user_id}/terminals")
def get_user_terminals_api(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    获取指定用户的活跃终端详情。
    每个终端包含类型和 IP；查看他人终端时 IP 脱敏。
    """
    sessions = get_active_sessions_by_user(db, user_id)
    if not sessions:
        raise HTTPException(status_code=404, detail="用户当前无活跃会话")

    is_self = user_id == current_user.id
    return [
        {
            "session_id": s.session_id if is_self else "",
            "user_id": s.user_id,
            "username": s.username,
            "nickname": s.nickname,
            "ip": s.ip if is_self else _mask_ip(s.ip),
            "terminal_type": s.terminal_type,
            "is_online": s.is_active,
            "connected_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in sessions
    ]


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
    session_id: Optional[str] = Depends(get_current_session_id),
):
    """退出当前终端；未携带 session_id 时保持旧行为退出全部终端"""
    if session_id:
        from app.crud.login_session import deactivate_session
        deactivate_session(db, session_id)
    else:
        deactivate_user_sessions(db, current_user.id)
    # 同时断开匹配的 WebSocket 连接
    # 异步关闭，避免阻塞 HTTP 响应
    import asyncio
    async def _close_user_connections():
        conns = list(manager.active_connections.get(current_user.id, []))
        for conn in conns:
            if session_id and conn.get("session_id") != session_id:
                continue
            try:
                await conn["ws"].close(code=1001, reason="用户已退出登录")
            except Exception:
                pass
            manager.disconnect(current_user.id, conn_id=conn.get("conn_id"))
    try:
        asyncio.create_task(_close_user_connections())
    except Exception:
        pass
    return {"message": "已退出登录"}
