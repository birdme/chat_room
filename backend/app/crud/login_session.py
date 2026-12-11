"""
登录会话 CRUD 操作
"""
from typing import List, Optional
from datetime import datetime, timezone, timedelta
from ipaddress import IPv6Address, ip_address

from sqlalchemy.orm import Session

from app.models.login_session import LoginSession
from app.core.config import settings


def normalize_terminal_ip(ip: str) -> str:
    """归一化 IP，避免同一本机 IPv4/IPv6/回环地址被当成不同终端。"""
    if not ip:
        return "unknown"
    value = ip.strip()
    if value.lower() == "localhost":
        return "127.0.0.1"
    try:
        parsed = ip_address(value)
        if isinstance(parsed, IPv6Address) and parsed.ipv4_mapped is not None:
            parsed = parsed.ipv4_mapped
        if parsed.is_loopback:
            return "127.0.0.1"
        return parsed.compressed
    except ValueError:
        return value.lower()


def terminal_key(session: LoginSession) -> tuple:
    """终端身份：客户端 IP + 终端类型。"""
    return (
        normalize_terminal_ip(session.ip or ""),
        (session.terminal_type or "unknown").strip().lower() or "unknown",
    )


def create_login_session(
    db: Session,
    user_id: int,
    username: str,
    nickname: str = "",
    ip: str = "",
    terminal_type: str = "pc",
) -> LoginSession:
    """创建登录会话；同一终端重复登录时使旧会话失效"""
    ip_key = normalize_terminal_ip(ip)
    terminal_type_key = (terminal_type or "unknown").strip().lower() or "unknown"
    same_terminal_sessions = (
        db.query(LoginSession)
        .filter(LoginSession.user_id == user_id, LoginSession.is_active.is_(True))
        .all()
    )
    for row in same_terminal_sessions:
        if terminal_key(row) == (ip_key, terminal_type_key):
            row.is_active = False
    session = LoginSession(
        user_id=user_id,
        username=username,
        nickname=nickname,
        ip=ip_key,
        terminal_type=terminal_type_key,
        is_active=True,
        expires_at=datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_active_sessions(db: Session) -> List[LoginSession]:
    """获取所有活跃会话（保留每个用户全部终端）"""
    _deactivate_expired_sessions(db)
    return (
        db.query(LoginSession)
        .filter(LoginSession.is_active.is_(True))
        .order_by(LoginSession.created_at.desc())
        .all()
    )


def get_active_sessions_by_user(db: Session, user_id: int) -> List[LoginSession]:
    """获取某用户的活跃会话，并顺带清理已过期会话"""
    _deactivate_expired_sessions(db, user_id=user_id)
    return (
        db.query(LoginSession)
        .filter(LoginSession.user_id == user_id, LoginSession.is_active.is_(True))
        .all()
    )


def _deactivate_expired_sessions(db: Session, user_id: Optional[int] = None) -> int:
    """将已过期但仍标记活跃的会话置为离线"""
    now = datetime.utcnow()
    query = db.query(LoginSession).filter(
        LoginSession.is_active.is_(True),
        LoginSession.expires_at.isnot(None),
        LoginSession.expires_at < now,
    )
    if user_id is not None:
        query = query.filter(LoginSession.user_id == user_id)
    rows = query.all()
    for row in rows:
        row.is_active = False
    if rows:
        db.commit()
    return len(rows)


def _as_naive_utc(value: Optional[datetime]) -> Optional[datetime]:
    """数据库 DateTime 列可能是 naive/aware，统一转换为 naive UTC。"""
    if value is None:
        return None
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def sync_sessions_with_connections(
    db: Session,
    online_user_ids: set[int],
    offline_grace_seconds: int = 70,
) -> int:
    """同步数据库会话与实时 WS 管理器。

    没有活跃 WebSocket 且超过宽限期的用户，其数据库会话会被置为离线。
    宽限期必须大于心跳超时时间，覆盖客户端短暂断线后自动重连。
    """
    now = datetime.utcnow().replace(tzinfo=None)
    stale_rows = (
        db.query(LoginSession)
        .filter(
            LoginSession.is_active.is_(True),
            LoginSession.user_id.notin_(online_user_ids),
        )
        .all()
    )
    stale_count = 0
    for row in stale_rows:
        created_at = _as_naive_utc(row.created_at)
        expires_at = _as_naive_utc(row.expires_at)
        # 服务重启时没有任何实时连接：历史会话立即视为离线。
        # 正常运行时：超过宽限期仍未重新建立 WebSocket 才离线。
        beyond_grace = created_at is None or (now - created_at).total_seconds() >= offline_grace_seconds
        expired = expires_at is not None and expires_at < now
        if not online_user_ids or (beyond_grace and expired is False) or expired:
            row.is_active = False
            stale_count += 1
    if stale_count:
        db.commit()
    return stale_count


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
