"""
聊天记录清理与到期提醒服务

核心设计要求：
- 聊天记录保留 `retention_days` 天后自动清理（默认 2 天）
- 到期前 `warn_before_expire_minutes` 分钟推送 `retention_warning` 提醒
- 清理后推送 `cleanup_notification` 通知

检查间隔由 config `CLEANUP_CHECK_INTERVAL_HOURS` 控制（默认 2 小时）。
"""

import asyncio
import logging
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from app.core.config import settings
from app.utils.file_utils import MESSAGES_DIR, list_message_files
from app.services.chat_record_service import ChatRecordService

logger = logging.getLogger(__name__)


def _parse_file_name(filename: str) -> Optional[Tuple[str, Optional[int], Optional[int]]]:
    """解析 JSONL 文件名，返回 (chat_type, id1, id2)

    - room_123.json -> ('room', 123, None)
    - private_1-2.json -> ('private', 1, 2)
    - 其他 -> None
    """
    base = os.path.basename(filename)
    name = base[:-5] if base.endswith(".json") else base  # 去掉 .json

    room_match = re.match(r"^room_(\d+)$", name)
    if room_match:
        return ("room", int(room_match.group(1)), None)

    private_match = re.match(r"^private_(\d+)-(\d+)$", name)
    if private_match:
        return ("private", int(private_match.group(1)), int(private_match.group(2)))

    return None


def _get_latest_timestamp(records: List[Dict]) -> Optional[float]:
    """从记录列表（倒序）中获取最新消息的 ts"""
    if not records:
        return None
    # read_messages_reverse 返回倒序（最新在前），第一条就是最新
    ts = records[0].get("ts") or 0
    if ts and ts > 1e12:
        ts = ts / 1000
    return float(ts) if ts else None


def _notify_user(
    user_id: int,
    sub_type: str,
    chat_type: str,
    chat_id: Optional[int],
    content: str,
    retention_days: int,
    expires_at: str = "",
):
    """通过 WebSocket 管理器向用户发送系统消息"""
    from app.websocket.manager import manager
    import asyncio

    message = {
        "type": "system_notice",
        "sub_type": sub_type,
        "chat_type": chat_type,
        "chat_id": chat_id,
        "chat_name": f"{'聊天室' if chat_type == 'room' else '私聊'}",
        "content": content,
        "retention_days": retention_days,
        "expires_at": expires_at,
    }

    # 尝试发送（异步）；如果不在 async 上下文中则忽略
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.create_task(manager.send_personal_message(message, user_id))
    except (RuntimeError, asyncio.CancelledError):
        pass


class CleanupService:
    """聊天记录清理与提醒服务"""

    @staticmethod
    def get_message_files() -> List[str]:
        """获取所有聊天记录 JSONL 文件路径"""
        if not MESSAGES_DIR or not os.path.isdir(MESSAGES_DIR):
            return []
        return list(list_message_files(MESSAGES_DIR))

    @staticmethod
    def analyze_files() -> List[Dict]:
        """分析所有聊天文件，返回清理/提醒信息列表"""
        result = []
        now = datetime.now(timezone.utc)
        retention_days = settings.RETENTION_DAYS
        warn_minutes = settings.WARN_BEFORE_EXPIRE_MINUTES

        for file_path in CleanupService.get_message_files():
            parsed = _parse_file_name(file_path)
            if not parsed:
                continue
            chat_type, id1, id2 = parsed

            # 读取最新记录
            if chat_type == "room":
                records = ChatRecordService.read_room_messages(id1, max_lines=1)
            else:
                records = ChatRecordService.read_private_messages(id1, id2, max_lines=1)

            latest_ts = _get_latest_timestamp(records)
            if not latest_ts:
                # 空文件或损坏，标记为待清理
                result.append({
                    "file_path": file_path,
                    "chat_type": chat_type,
                    "chat_id": id1,
                    "user_ids": [id1, id2] if chat_type == "private" else None,
                    "status": "empty",
                    "latest_ts": None,
                    "expired": True,
                    "expires_in_minutes": 0,
                })
                continue

            latest_dt = datetime.fromtimestamp(latest_ts, tz=timezone.utc)
            expires_at = latest_dt + timedelta(days=retention_days)
            remaining = (expires_at - now).total_seconds()
            remaining_minutes = remaining / 60
            expired = remaining <= 0

            result.append({
                "file_path": file_path,
                "chat_type": chat_type,
                "chat_id": id1,
                "user_ids": [id1, id2] if chat_type == "private" else None,
                "status": "expired" if expired else "active",
                "latest_ts": latest_ts,
                "expired": expired,
                "expires_in_minutes": int(remaining_minutes),
                "expires_at": expires_at.isoformat(),
            })

        return result

    @staticmethod
    def send_retention_warnings(analyses: List[Dict]) -> List[str]:
        """发送到期提醒（retention_warning），返回已提醒的文件列表"""
        warned = []
        warn_minutes = settings.WARN_BEFORE_EXPIRE_MINUTES
        retention_days = settings.RETENTION_DAYS

        for item in analyses:
            if item.get("status") != "active":
                continue
            remaining = item.get("expires_in_minutes", 0)
            if 0 < remaining <= warn_minutes:
                chat_type = item["chat_type"]
                chat_id = item["chat_id"]
                expires_at = item.get("expires_at", "")
                content = (
                    f"当前聊天记录将在 {int(remaining)} 分钟后过期，"
                    f"请及时导出需要保存的内容 > 导出聊天记录"
                )

                user_ids: List[int] = []
                if chat_type == "room":
                    # 从数据库获取房间在线用户（后续可扩展为所有成员）
                    from app.database import SessionLocal
                    from app.crud.room import get_room_members
                    try:
                        db = SessionLocal()
                        members = get_room_members(db, chat_id)
                        user_ids = [m.id for m in members]
                        db.close()
                    except Exception as e:
                        logger.warning(f"获取房间成员失败: {e}")
                else:
                    user_ids = item.get("user_ids") or []

                for uid in user_ids:
                    _notify_user(
                        user_id=uid,
                        sub_type="retention_warning",
                        chat_type=chat_type,
                        chat_id=chat_id,
                        content=content,
                        retention_days=retention_days,
                        expires_at=expires_at,
                    )
                warned.append(item["file_path"])
                logger.info(f"[cleanup] 到期提醒: {item['file_path']} (剩余 {remaining:.0f} 分钟)")

        return warned

    @staticmethod
    def cleanup_expired(analyses: List[Dict]) -> List[str]:
        """清理过期聊天记录，返回已删除的文件列表"""
        deleted = []
        retention_days = settings.RETENTION_DAYS

        for item in analyses:
            if not item.get("expired"):
                continue

            chat_type = item["chat_type"]
            chat_id = item["chat_id"]
            user_ids = item.get("user_ids") or []
            file_path = item["file_path"]

            # 补充获取用户列表
            if chat_type == "room" and not user_ids:
                try:
                    from app.database import SessionLocal
                    from app.crud.room import get_room_members
                    db = SessionLocal()
                    members = get_room_members(db, chat_id)
                    user_ids = [m.id for m in members]
                    db.close()
                except Exception as e:
                    logger.warning(f"[cleanup] 获取房间成员失败: {e}")

            # 删除文件
            try:
                if chat_type == "room":
                    ok = ChatRecordService.delete_room_file(chat_id)
                else:
                    if len(user_ids) >= 2:
                        uid1, uid2 = user_ids[0], user_ids[1]
                    else:
                        # 解析文件名中的两个 ID
                        parsed = _parse_file_name(file_path)
                        if parsed and parsed[0] == "private":
                            uid1, uid2 = parsed[1], parsed[2] or chat_id
                        else:
                            uid1, uid2 = chat_id, chat_id
                    ok = ChatRecordService.delete_private_file(uid1, uid2)

                if ok:
                    deleted.append(file_path)
                    logger.info(f"[cleanup] 已删除过期记录: {file_path}")

                    # 发送清理通知
                    content = (
                        f"当前聊天记录因已超过保留期限（{retention_days} 天）已被自动清理"
                    )
                    for uid in user_ids:
                        _notify_user(
                            user_id=uid,
                            sub_type="cleanup_notification",
                            chat_type=chat_type,
                            chat_id=chat_id,
                            content=content,
                            retention_days=retention_days,
                        )
            except Exception as e:
                logger.error(f"[cleanup] 清理失败 {file_path}: {e}")

        return deleted

    @staticmethod
    def run_cleanup_check() -> Dict:
        """执行一次完整的清理+提醒检查"""
        if not settings.AUTO_CLEANUP_ENABLED:
            return {"enabled": False, "warning_count": 0, "deleted_count": 0}

        analyses = CleanupService.analyze_files()

        # 1. 发送到期提醒
        warned = CleanupService.send_retention_warnings(analyses)

        # 2. 执行清理（仅在凌晨3点或已过凌晨3点时执行；
        #    避免每次检查都删除，否则可能在某些时间段误清理）
        now = datetime.now(timezone.utc)
        # 每天 3:00 后允许执行清理；服务器重启后若已过时间也能捡起来
        is_cleanup_time = now.hour >= settings.CLEANUP_HOUR
        deleted: List[str] = []
        if is_cleanup_time:
            deleted = CleanupService.cleanup_expired(analyses)

        return {
            "enabled": True,
            "scanned": len(analyses),
            "warning_count": len(warned),
            "deleted_count": len(deleted),
            "files_analyzed": [a["file_path"] for a in analyses],
            "is_cleanup_time": is_cleanup_time,
        }

    @staticmethod
    async def run_cleanup_loop() -> None:
        """后台循环：每 CLEANUP_CHECK_INTERVAL_HOURS 小时执行一次检查"""
        interval_hours = settings.CLEANUP_CHECK_INTERVAL_HOURS
        logger.info(f"[cleanup] 清理检查启动：每 {interval_hours} 小时执行一次")
        while True:
            try:
                result = CleanupService.run_cleanup_check()
                logger.info(f"[cleanup] 检查完成: {result}")
            except Exception as e:
                logger.error(f"[cleanup] 检查失败: {e}", exc_info=True)
            await asyncio.sleep(interval_hours * 3600)
