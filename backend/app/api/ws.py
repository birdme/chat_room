"""
WebSocket 路由（薄层）
只负责认证、连接建立/断开，业务逻辑委托给 websocket.handlers

注意：此处直接引用少量 CRUD 查询是刻意的——WebSocket 是实时连接层，
仅做轻量级的连接验证（token、成员/参与者检查），不承载完整业务逻辑。
业务消息的发送/删除/置顶等操作统一走 MessageService（见 websocket.handlers）。
"""
import logging
import asyncio
import json
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.orm import Session
from jose import jwt, JWTError

from app.database import get_db
from app.core.config import settings
from app.websocket.manager import manager
from app.websocket.handlers import handle_message
from app.crud.room import get_room
from app.crud.private_chat import get_private_chat
from app.crud.login_session import (
    as_naive_utc,
    get_session_by_session_id,
    mark_session_disconnected,
    update_session_last_seen,
    utc_now,
    update_session_active,
)
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ws", tags=["WebSocket"])


async def verify_token(token: str) -> Optional[dict]:
    """验证 JWT Token，返回 payload 或 None"""
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        return None


@router.websocket("/room/{room_id}")
async def websocket_room_endpoint(
    websocket: WebSocket,
    room_id: int,
    token: str = Query(...),
    db: Session = Depends(get_db),
):
    """聊天室 WebSocket 端点"""
    await _handle_ws_connection(websocket, room_id=room_id, token=token, db=db)


@router.websocket("/notifications")
async def websocket_notifications_endpoint(
    websocket: WebSocket,
    token: str = Query(...),
    db: Session = Depends(get_db),
):
    """全局通知 WebSocket 端点（每个登录用户连接）"""
    await _handle_notification_connection(websocket, token=token, db=db)


@router.websocket("/private/{private_chat_id}")
async def websocket_private_endpoint(
    websocket: WebSocket,
    private_chat_id: int,
    token: str = Query(...),
    db: Session = Depends(get_db),
):
    """私聊 WebSocket 端点"""
    await _handle_ws_connection(websocket, private_chat_id=private_chat_id, token=token, db=db)


@router.websocket("/{room_id}")
async def websocket_endpoint_legacy(
    websocket: WebSocket,
    room_id: int,
    token: str = Query(...),
    db: Session = Depends(get_db),
):
    """兼容旧版前端的聊天室 WebSocket 端点"""
    await _handle_ws_connection(websocket, room_id=room_id, token=token, db=db)


async def _handle_notification_connection(
    websocket: WebSocket,
    db: Session,
    token: str,
):
    """全局通知连接，不绑定房间或私聊"""
    payload = await verify_token(token)
    if payload is None:
        await websocket.close(code=4001, reason="无效的 Token")
        return

    raw_user_id = payload.get("sub")
    if raw_user_id is None:
        await websocket.close(code=4001, reason="Token 中缺少用户信息")
        return

    try:
        user_id = int(raw_user_id)
    except (ValueError, TypeError):
        await websocket.close(code=4001, reason="Token 中用户信息格式错误")
        return

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        await websocket.close(code=4001, reason="用户不存在")
        return

    session_id = payload.get("session_id")

    # 通知通道也是登录在线状态的兜底连接；连接建立时应恢复对应会话。
    if session_id:
        try:
            session_valid = _validate_ws_session(
                db,
                websocket,
                session_id,
                payload,
                user_id,
            )
            if not session_valid:
                return
        except Exception as e:
            await websocket.close(code=4001, reason="登录会话状态校验失败")
            logger.warning(f"更新会话 {session_id} 活跃状态失败: {e}")
            return

    await manager.connect(
        websocket=websocket,
        user_id=user_id,
        room_id=None,
        private_chat_id=None,
        username=user.username,
        nickname=user.nickname,
        client_info={"ip": websocket.client.host if websocket.client else "unknown"},
        session_id=session_id,
    )

    # 只向当前连接发送欢迎消息。不能用 send_personal_message，
    # 否则会把本条连接的 conn_id 广播给该用户的其他终端。
    await websocket.send_text(
        json.dumps(
            {
                "type": "connected",
                "channel": "notifications",
                "user_id": user_id,
                "nickname": user.nickname,
                "conn_id": id(websocket),
            },
            ensure_ascii=False,
        )
    )

    try:
        while True:
            raw_data = await websocket.receive_text()
            if session_id:
                try:
                    update_session_last_seen(db, session_id)
                except Exception as exc:
                    logger.warning(
                        f"更新会话 {session_id} 最近在线时间失败: {exc}"
                    )
            scope = {
                "user_id": user_id,
                "conn_id": id(websocket),
            }
            await handle_message(raw_data, user_id, scope, db)
    except WebSocketDisconnect:
        logger.info(f"用户 {user_id} 通知通道断开")
    except Exception as e:
        logger.error(f"通知通道错误 (user={user_id}): {e}", exc_info=True)
    finally:
        manager.disconnect(user_id, conn_id=id(websocket))
        # 通知通道是登录在线状态的兜底连接；当用户没有任何 WS 连接时，
        # 记录最后断开时间，后台任务按宽限期判定离线。
        _set_session_offline_if_no_ws(db, session_id, user_id)


async def _handle_ws_connection(
    websocket: WebSocket,
    db: Session,
    token: str,
    room_id: Optional[int] = None,
    private_chat_id: Optional[int] = None,
):
    """通用的 WebSocket 连接处理"""
    # 1. 验证 token
    payload = await verify_token(token)
    if payload is None:
        await websocket.close(code=4001, reason="无效的 Token")
        return

    user_id: int = payload.get("sub")
    if user_id is None:
        await websocket.close(code=4001, reason="Token 中缺少用户信息")
        return
    try:
        user_id = int(user_id)
    except (ValueError, TypeError):
        await websocket.close(code=4001, reason="Token 中用户信息格式错误")
        return

    # 获取 session_id（若 token 中有）
    session_id = payload.get("session_id")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        await websocket.close(code=4001, reason="用户不存在")
        return

    # 2. 验证房间/私聊
    if room_id is not None:
        room = get_room(db, room_id)
        if not room:
            await websocket.close(code=4004, reason="房间不存在")
            return
        from app.crud.room import is_room_member
        if not is_room_member(db, room_id, user_id):
            await websocket.close(code=4003, reason="你不是房间成员")
            return
        # 如果用户已在其他房间，先断开旧连接
        old_room = manager.get_user_room(user_id)
        if old_room is not None and old_room != room_id:
            logger.info(f"用户 {user_id} 从房间 {old_room} 移至 {room_id}")
            manager.disconnect(user_id, room_id=old_room)

    elif private_chat_id is not None:
        chat = get_private_chat(db, private_chat_id)
        if not chat:
            await websocket.close(code=4004, reason="私聊会话不存在")
            return
        from app.crud.private_chat import is_private_chat_participant
        if not is_private_chat_participant(db, private_chat_id, user_id):
            await websocket.close(code=4003, reason="你不是该私聊的参与者")
            return

    # 3. 建立连接
    # 更新登录会话为活跃（如果有 session_id）
    if session_id:
        try:
            session_valid = _validate_ws_session(
                db,
                websocket,
                session_id,
                payload,
                user_id,
            )
            if not session_valid:
                return
        except Exception as e:
            await websocket.close(code=4001, reason="登录会话状态校验失败")
            logger.warning(f"更新会话 {session_id} 活跃状态失败: {e}")
            return

    await manager.connect(
        websocket=websocket,
        user_id=user_id,
        room_id=room_id,
        private_chat_id=private_chat_id,
        username=user.username,
        nickname=user.nickname,
        client_info={"ip": websocket.client.host if websocket.client else "unknown"},
        session_id=session_id,
    )

    scope = {
        "user_id": user_id,
        "room_id": room_id,
        "private_chat_id": private_chat_id,
        "username": user.username,
        "nickname": user.nickname,
        "conn_id": id(websocket),
    }

    # 发送欢迎消息
    welcome = {
        "type": "connected",
        "user_id": user_id,
        "nickname": user.nickname,
        "room_id": room_id,
        "private_chat_id": private_chat_id,
        "conn_id": id(websocket),
        "online_count": manager.get_room_connections(room_id) if room_id else 0,
    }
    # 欢迎消息必须只发给当前连接；send_personal_message 会发给该用户全部
    # 连接，可能把当前连接的 conn_id 写进同一终端其他连接的 scope。
    await websocket.send_text(json.dumps(welcome, ensure_ascii=False))

    try:
        while True:
            raw_data = await websocket.receive_text()
            await handle_message(raw_data, user_id, scope, db)
    except WebSocketDisconnect:
        logger.info(f"用户 {user_id} WebSocket 断开")
    except Exception as e:
        logger.error(f"WebSocket 错误 (user={user_id}): {e}", exc_info=True)
    finally:
        # conn_id 用于精确匹配当前 WS 连接
        manager.disconnect(
            user_id,
            room_id=room_id,
            private_chat_id=private_chat_id,
            conn_id=id(websocket),
        )
        # 房间/私聊连接断开时，只判断当前登录会话是否仍有其他 WS。
        # 不能把“用户任意终端仍在线”当作当前终端在线。
        _set_session_offline_if_no_ws(db, session_id, user_id)


def _set_session_offline_if_no_ws(db: Session, session_id: Optional[str], user_id: int) -> None:
    """用户所有 WebSocket 连接都断开时，进入离线判定宽限期。

    具体是否置为离线由后台同步任务按 OFFLINE_GRACE_SECONDS 统一判定。
    """
    if not session_id or manager.has_session_connection(user_id, session_id):
        return
    try:
        if mark_session_disconnected(db, session_id):
            logger.info(f"用户 {user_id} 的 WebSocket 连接已全部断开，进入离线宽限期")
    except Exception as e:
        logger.warning(f"记录会话 {session_id} 最后断开时间失败: {e}")


def _validate_ws_session(
    db: Session,
    websocket: WebSocket,
    session_id: str,
    payload: dict,
    user_id: int,
) -> bool:
    """在恢复登录会话前验证 token 是否仍与该会话同步。"""
    token_user_id = payload.get("sub")
    try:
        token_user_id = int(token_user_id)
    except (ValueError, TypeError):
        token_user_id = None
    if token_user_id != user_id:
        logger.warning(f"WebSocket 会话 {session_id} 与 token 用户不匹配")
        asyncio.create_task(websocket.close(code=4001, reason="会话与 Token 不匹配"))
        return False

    session = get_session_by_session_id(db, session_id)
    if session is None or session.user_id != user_id or not session.is_active:
        logger.warning(f"登录会话 {session_id} 不存在、用户不匹配或已登出，拒绝 WebSocket 连接")
        asyncio.create_task(websocket.close(code=4001, reason="登录会话已失效"))
        return False

    session_expires_at = as_naive_utc(session.expires_at)
    if session_expires_at is not None and session_expires_at <= utc_now():
        logger.warning(f"登录会话 {session_id} 已过期，拒绝 WebSocket 连接")
        asyncio.create_task(websocket.close(code=4001, reason="登录会话已过期"))
        return False

    if not update_session_active(db, session_id, user_id=user_id, is_active=True):
        logger.warning(f"登录会话 {session_id} 更新失败，拒绝 WebSocket 连接")
        asyncio.create_task(websocket.close(code=4001, reason="登录会话已失效"))
        return False
    return True
