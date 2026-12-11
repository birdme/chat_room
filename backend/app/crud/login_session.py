"""
登录会话 CRUD 操作
"""
from typing import List, Optional
from datetime import datetime, timedelta, timezone
from ipaddress import IPv6Address, ip_address

from sqlalchemy.orm import Session

from app.models.login_session import LoginSession
from app.core.config import settings
from app.utils.time import utc_now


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
    now = utc_now()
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
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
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
    """将已过期但仍标记活跃的会话置为离线。

    Commit 会按 SQLAlchemy 默认策略使 ORM 对象过期。这里不再持有已修改的
    ORM 行，避免调用方在后续属性访问时隐式刷新（并发删除时可能出现
    DetachedInstanceError）。返回值只表示清理数量。
    """
    now = utc_now()
    query = db.query(LoginSession.id).filter(
        LoginSession.is_active.is_(True),
        LoginSession.expires_at.isnot(None),
        LoginSession.expires_at < now,
    )
    if user_id is not None:
        query = query.filter(LoginSession.user_id == user_id)
    row_ids = [row_id for (row_id,) in query.all()]
    if not row_ids:
        return 0

    (
        db.query(LoginSession)
        .filter(LoginSession.id.in_(row_ids))
        .update(
            {LoginSession.is_active: False},
            synchronize_session=False,
        )
    )
    db.commit()
    return len(row_ids)


def as_naive_utc(value: Optional[datetime]) -> Optional[datetime]:
    """数据库 DateTime 列可能是 naive/aware，统一转换为 naive UTC。"""
    if value is None:
        return None
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


# 保留旧名称，避免既有内部调用和测试断裂。
_as_naive_utc = as_naive_utc


def sync_sessions_with_connections(
    db: Session,
    online_session_ids: set[str],
    offline_grace_seconds: Optional[int] = None,
    force_offline: bool = False,
) -> int:
    """同步数据库会话与实时 WS 管理器。

    没有活跃 WebSocket 且超过“最后断开时间”宽限期的登录会话会被置为离线。
    宽限期必须大于心跳超时时间、客户端自动重连间隔和后台同步间隔，覆盖短暂断线。
    force_offline=True 仅用于进程关闭：跳过宽限期，将全部活跃会话置为离线。
    """
    if offline_grace_seconds is None:
        offline_grace_seconds = settings.OFFLINE_GRACE_SECONDS
    now = utc_now()
    query = db.query(LoginSession).filter(LoginSession.is_active.is_(True))
    # 不把空集合传给 notin_，避免依赖 SQLAlchemy 对空集合的编译行为。
    # force_offline 表示应用关闭，无需再排除任何在线会话。
    if online_session_ids and not force_offline:
        query = query.filter(LoginSession.session_id.notin_(online_session_ids))
    stale_rows = query.all()
    stale_count = 0
    for row in stale_rows:
        last_disconnected_at = _as_naive_utc(row.last_disconnected_at)
        last_seen_at = _as_naive_utc(row.last_seen_at)
        expires_at = _as_naive_utc(row.expires_at)
        # 旧数据/异常数据没有断开时间时，用 last_seen_at 兜底。
        grace_reference = last_disconnected_at or last_seen_at
        # 正常运行时：最后断开后超过宽限期仍未重新建立 WebSocket 才离线。
        beyond_grace = force_offline or (
            grace_reference is None
            or (now - grace_reference).total_seconds() >= offline_grace_seconds
        )
        expired = expires_at is not None and expires_at < now
        if expired or beyond_grace:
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


def update_session_active(
    db: Session,
    session_id: str,
    user_id: int,
    is_active: bool = True,
) -> bool:
    """校验归属和有效期后，更新会话活跃状态与最近在线时间。

    同时按 ``session_id`` 和 ``user_id`` 查询，防止伪造 token 将其他用户
    的会话恢复为在线；过期会话会在校验时被同步置为离线。
    """
    row = (
        db.query(LoginSession)
        .filter(
            LoginSession.session_id == session_id,
            LoginSession.user_id == user_id,
        )
        .first()
    )
    if not row:
        return False
    now = utc_now()
    expires_at = as_naive_utc(row.expires_at)
    if is_active and expires_at is not None and expires_at <= now:
        row.is_active = False
        db.commit()
        return False
    if not row.is_active:
        # 已登出或已被过期清理的会话，不能被旧 token 的 WebSocket 重连恢复。
        return False
    row.is_active = is_active
    if is_active:
        row.last_seen_at = now
        row.last_disconnected_at = None
    db.commit()
    return True


def renew_login_session(
    db: Session,
    session_id: str,
    user_id: int,
    expires_delta: Optional[timedelta] = None,
) -> Optional[LoginSession]:
    """刷新登录会话，并让数据库 expires_at 成为 token 生命周期的唯一来源。"""
    row = (
        db.query(LoginSession)
        .filter(
            LoginSession.session_id == session_id,
            LoginSession.user_id == user_id,
        )
        .first()
    )
    if row is None:
        return None
    now = utc_now()
    expires_at = as_naive_utc(row.expires_at)
    if not row.is_active or (expires_at is not None and expires_at <= now):
        if expires_at is not None and expires_at <= now:
            row.is_active = False
            db.commit()
        return None
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    row.expires_at = now + expires_delta
    row.last_seen_at = now
    row.last_disconnected_at = None
    db.commit()
    db.refresh(row)
    return row


def update_session_last_seen(db: Session, session_id: str) -> bool:
    """收到有效 WebSocket 心跳时更新会话最近在线时间"""
    row = (
        db.query(LoginSession)
        .filter(
            LoginSession.session_id == session_id,
            LoginSession.is_active.is_(True),
        )
        .first()
    )
    if not row:
        return False
    row.last_seen_at = utc_now()
    db.commit()
    return True


def mark_session_disconnected(
    db: Session,
    session_id: str,
    user_id: Optional[int] = None,
) -> bool:
    """记录用户全部 WebSocket 连接断开后的离线宽限期起点。"""
    query = db.query(LoginSession).filter(
        LoginSession.session_id == session_id,
        LoginSession.is_active.is_(True),
    )
    if user_id is not None:
        query = query.filter(LoginSession.user_id == user_id)
    row = query.first()
    if not row:
        return False
    row.last_disconnected_at = utc_now()
    db.commit()
    return True


def get_session_by_session_id(db: Session, session_id: str) -> Optional[LoginSession]:
    """根据 session_id 获取会话"""
    return db.query(LoginSession).filter(LoginSession.session_id == session_id).first()
