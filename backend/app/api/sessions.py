"""
登录会话 API 路由
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.config import settings
from app.core.security import get_current_active_user
from app.models.user import User
from app.crud.login_session import (
    get_active_sessions,
    get_active_sessions_by_user,
    deactivate_user_sessions,
    get_session_by_session_id,
    terminal_key,
)
from app.websocket.manager import manager

from jose import jwt, JWTError

router = APIRouter(prefix="/api/sessions", tags=["会话"])


def _token_session_id(request: Request) -> Optional[str]:
    """从 Authorization token 解析 session_id，仅用于当前会话登出校验。"""
    token = request.headers.get("Authorization", "")
    if not token.lower().startswith("bearer "):
        return None
    try:
        payload = jwt.decode(token[7:], settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None
    return payload.get("session_id")


@router.get("/active")
def get_active_sessions_api(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    获取所有活跃会话列表（含用户信息与终端数）
    按用户粒度返回。同一用户存在多个活跃登录会话时，仅返回实际终端数。
    终端按 (IP, 终端类型) 去重，避免同一浏览器反复登录产生重复终端。
    仅由数据库会话状态决定展示结果；WS 同步在应用启动和连接生命周期中处理，
    避免 HTTP 登录会话因暂时没有 WebSocket 连接而被误判离线。
    """
    sessions = get_active_sessions(db)
    result = []
    user_index: dict[int, dict] = {}
    for s in sessions:
        key = terminal_key(s)
        user = user_index.get(s.user_id)
        if user is None:
            user = {
                "user_id": s.user_id,
                "username": s.username,
                "nickname": s.nickname,
                "is_online": True,
                "terminal_count": 1,
                "terminals": [],
                "_terminal_keys": {key},
                "_latest_terminals": {key: s},
            }
            user_index[s.user_id] = user
            result.append(user)
        else:
            latest = user["_latest_terminals"].get(key)
            if latest is not None:
                if (
                    (s.created_at is not None and latest.created_at is None)
                    or (
                        s.created_at is not None
                        and latest.created_at is not None
                        and s.created_at > latest.created_at
                    )
                ):
                    user["_latest_terminals"][key] = s
            else:
                user["_latest_terminals"][key] = s
                user["terminal_count"] += 1
    for user in result:
        is_self = user["user_id"] == current_user.id
        user["terminals"] = [
            {
                "user_id": s.user_id,
                "username": s.username,
                "nickname": s.nickname,
                "ip": s.ip if is_self else _mask_ip(s.ip),
                "terminal_type": s.terminal_type,
                "connected_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in sorted(
                user["_latest_terminals"].values(),
                key=lambda item: item.created_at or datetime.min,
                reverse=True,
            )
        ]
        user.pop("_terminal_keys", None)
        user.pop("_latest_terminals", None)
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
    终端按 (IP, 终端类型) 去重；同一终端保留最新会话。
    仅由数据库会话状态决定展示结果；WS 同步在应用启动和连接生命周期中处理。
    """
    sessions = get_active_sessions_by_user(db, user_id)
    if not sessions:
        raise HTTPException(status_code=404, detail="用户当前无活跃会话")

    is_self = user_id == current_user.id
    latest_by_terminal = {}
    for s in sessions:
        key = terminal_key(s)
        latest = latest_by_terminal.get(key)
        if latest is None or (s.created_at and not latest.created_at):
            latest_by_terminal[key] = s
        elif s.created_at and latest.created_at and s.created_at > latest.created_at:
            latest_by_terminal[key] = s
    sessions = sorted(
        latest_by_terminal.values(),
        key=lambda item: item.created_at or datetime.min,
        reverse=True,
    )

    return [
        {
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
    session_id: Optional[str] = None,
):
    """退出当前终端；未携带 session_id 时保持旧行为退出全部终端"""
    if session_id is not None:
        token_session_id = _token_session_id(request)
        if token_session_id is None:
            raise HTTPException(status_code=401, detail="令牌中缺少会话 ID")
        if str(session_id) != str(token_session_id):
            raise HTTPException(status_code=401, detail="会话 ID 与令牌不匹配")
    # None 表示“退出全部终端”；集合表示精确退出的 session_id。
    target_session_ids: Optional[set[str]]
    if session_id:
        current_session = get_session_by_session_id(db, session_id)
        if current_session and current_session.user_id == current_user.id:
            # session_id 是登录实例的唯一标识。不能按 (IP, terminal_type)
            # 批量失效：同一 IP 下的多个浏览器实例会被归为同一终端。
            current_session.is_active = False
            target_session_ids = {str(session_id)}
            db.commit()
        else:
            # 未知或跨用户 session_id 不得允许登出，避免伪造会话 ID 影响他人
            raise HTTPException(status_code=401, detail="会话不存在或不属于当前用户")
    else:
        deactivate_user_sessions(db, current_user.id)
        target_session_ids = None

    async def _close_user_connections():
        conns = list(manager.active_connections.get(current_user.id, []))
        for conn in conns:
            if (
                target_session_ids is not None
                and conn.get("session_id") not in target_session_ids
            ):
                continue
            try:
                await conn["ws"].close(code=1001, reason="用户已退出登录")
            except Exception:
                pass
            manager.disconnect(current_user.id, conn_id=conn.get("conn_id"))

    # 全部终端登出时 target_session_ids=None，不会过滤任何连接。
    await _close_user_connections()
    return {"message": "已退出登录"}
