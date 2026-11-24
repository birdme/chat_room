"""
聊天记录 JSONL 文件存储服务

核心设计要求：聊天记录使用 JSONL 文件存储，不使用数据库。
本模块负责聊天记录文件的写入、读取、清理和导出。

文件命名规则：
- 聊天室：`chat_records/room_{room_id}.json`
- 私聊：`chat_records/private_{小用户ID}-{大用户ID}.json`

每条记录为一行 JSON，格式见 `append_message_record()`。
所有写操作在文件锁保护下执行，防止并发写入冲突。
"""

import json
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.utils.file_lock import FileLock
from app.utils.file_utils import (
    MESSAGES_DIR,
    room_message_path,
    private_message_path,
    read_messages_reverse,
    count_message_lines,
    delete_message_file,
)


class ChatRecordService:
    """聊天记录 JSONL 文件存储服务"""

    @staticmethod
    def _ensure_dir(file_path: str) -> None:
        os.makedirs(os.path.dirname(file_path) or MESSAGES_DIR, exist_ok=True)

    @staticmethod
    def _lock_path_for(file_path: str) -> str:
        """为消息文件生成对应的锁文件路径"""
        return f"{file_path}.lock"

    @staticmethod
    def _append_record(file_path: str, record: Dict[str, Any]) -> bool:
        """在文件锁保护下追加一条 JSON 记录"""
        ChatRecordService._ensure_dir(file_path)
        lock_path = ChatRecordService._lock_path_for(file_path)
        try:
            with FileLock(lock_path, timeout=5.0):
                line = json.dumps(record, ensure_ascii=False) + "\n"
                with open(file_path, "a", encoding="utf-8") as f:
                    f.write(line)
                    f.flush()
                return True
        except Exception as e:
            print(f"[chat_record_service] append failed {file_path}: {e}")
            return False

    @staticmethod
    def _build_record(
        message_id: int,
        sender_id: int,
        sender_name: str,
        content: str,
        msg_type: str = "text",
        room_id: Optional[int] = None,
        private_chat_id: Optional[int] = None,
        reply_to: int = 0,
        attachments: Optional[List[Dict]] = None,
    ) -> Dict[str, Any]:
        """按 v1 设计的 JSONL 记录格式构建消息记录"""
        now = datetime.now(timezone.utc)
        return {
            "msg_id": f"{sender_id}_{int(now.timestamp() * 1000)}",
            "id": message_id,
            "sender_id": sender_id,
            "sender_name": sender_name,
            "content": content,
            "msg_type": msg_type,
            "room_id": room_id,
            "private_chat_id": private_chat_id,
            "reply_to": reply_to,
            "attachments": attachments or [],
            "timestamp": now.isoformat(),
            "ts": now.timestamp(),
        }

    # ---------- 写入 ----------

    @staticmethod
    def append_room_message(
        message_id: int,
        sender_id: int,
        sender_name: str,
        content: str,
        msg_type: str = "text",
        room_id: Optional[int] = None,
        reply_to: int = 0,
        attachments: Optional[List[Dict]] = None,
    ) -> bool:
        """向聊天室 JSONL 文件追加一条消息记录"""
        if not room_id:
            return False
        file_path = room_message_path(room_id)
        record = ChatRecordService._build_record(
            message_id=message_id,
            sender_id=sender_id,
            sender_name=sender_name,
            content=content,
            msg_type=msg_type,
            room_id=room_id,
            reply_to=reply_to,
            attachments=attachments,
        )
        return ChatRecordService._append_record(file_path, record)

    @staticmethod
    def append_private_message(
        message_id: int,
        sender_id: int,
        sender_name: str,
        content: str,
        msg_type: str = "text",
        chat_user1_id: Optional[int] = None,
        chat_user2_id: Optional[int] = None,
        private_chat_id: Optional[int] = None,
        reply_to: int = 0,
        attachments: Optional[List[Dict]] = None,
    ) -> bool:
        """向私聊 JSONL 文件追加一条消息记录"""
        if chat_user1_id is None or chat_user2_id is None:
            return False
        file_path = private_message_path(chat_user1_id, chat_user2_id)
        record = ChatRecordService._build_record(
            message_id=message_id,
            sender_id=sender_id,
            sender_name=sender_name,
            content=content,
            msg_type=msg_type,
            private_chat_id=private_chat_id,
            reply_to=reply_to,
            attachments=attachments,
        )
        return ChatRecordService._append_record(file_path, record)

    # ---------- 读取 ----------

    @staticmethod
    def read_room_messages(room_id: int, max_lines: int = 0) -> List[Dict[str, Any]]:
        """读取聊天室最近消息（倒序，最新在前）"""
        file_path = room_message_path(room_id)
        return read_messages_reverse(file_path, max_lines=max_lines)

    @staticmethod
    def read_private_messages(uid1: int, uid2: int, max_lines: int = 0) -> List[Dict[str, Any]]:
        """读取私聊最近消息（倒序，最新在前）"""
        file_path = private_message_path(uid1, uid2)
        return read_messages_reverse(file_path, max_lines=max_lines)

    @staticmethod
    def count_room_records(room_id: int) -> int:
        """统计聊天室记录行数"""
        return count_message_lines(room_message_path(room_id))

    @staticmethod
    def count_private_records(uid1: int, uid2: int) -> int:
        """统计私聊记录行数"""
        return count_message_lines(private_message_path(uid1, uid2))

    @staticmethod
    def room_message_file_exists(room_id: int) -> bool:
        """聊天室记录文件是否存在"""
        return os.path.exists(room_message_path(room_id))

    @staticmethod
    def private_message_file_exists(uid1: int, uid2: int) -> bool:
        """私聊记录文件是否存在"""
        return os.path.exists(private_message_path(uid1, uid2))

    @staticmethod
    def get_room_file_path(room_id: int) -> str:
        """获取聊天室记录文件路径"""
        return room_message_path(room_id)

    @staticmethod
    def get_private_file_path(uid1: int, uid2: int) -> str:
        """获取私聊记录文件路径"""
        return private_message_path(uid1, uid2)

    # ---------- 清理 ----------

    @staticmethod
    def delete_room_file(room_id: int) -> bool:
        """删除聊天室记录文件"""
        return delete_message_file(room_message_path(room_id))

    @staticmethod
    def delete_private_file(uid1: int, uid2: int) -> bool:
        """删除私聊记录文件"""
        return delete_message_file(private_message_path(uid1, uid2))

    # ---------- 导出 ----------

    @staticmethod
    def _format_record_text(record: Dict[str, Any]) -> str:
        """将单条 JSONL 记录格式化为导出文本行"""
        # 时间格式化：YYYY-MM-DD HH:MM:SS
        ts = record.get("ts") or 0
        if ts > 1e12:
            ts = ts / 1000
        formatted_time = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        sender_name = record.get("sender_name") or f"用户{record.get('sender_id', '?')}"
        content = record.get("content") or ""
        msg_type = record.get("msg_type") or "text"

        if msg_type in ("file", "image"):
            atts = record.get("attachments") or []
            if atts:
                att = atts[0]
                size = att.get("file_size") or 0
                original = att.get("original_name") or record.get("content") or "文件"
                return f"[{formatted_time}] {sender_name}: [文件] {original} ({size} bytes)"
            return f"[{formatted_time}] {sender_name}: [文件] {content}"

        return f"[{formatted_time}] {sender_name}: {content}"

    @staticmethod
    def _build_export_text(
        records: List[Dict[str, Any]],
        title: Optional[str] = None,
    ) -> str:
        """将记录列表格式化为导出文本（含头部声明）"""
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        lines = [f"此文件由用户于{now}导出，服务器不保留历史记录"]
        if title:
            lines.insert(0, title)
        for record in records:
            formatted = ChatRecordService._format_record_text(record)
            if formatted:
                lines.append(formatted)
        # 换行符 CRLF
        return "\r\n".join(lines) + "\r\n"

    @staticmethod
    def export_room_messages(room_id: int) -> str:
        """导出聊天室记录文本（倒序，最新在前）"""
        records = ChatRecordService.read_room_messages(room_id)
        title = f"聊天室记录 (room={room_id})"
        return ChatRecordService._build_export_text(records, title=title)

    @staticmethod
    def export_private_messages(uid1: int, uid2: int) -> str:
        """导出私聊记录文本（倒序，最新在前）"""
        records = ChatRecordService.read_private_messages(uid1, uid2)
        title = f"私聊记录 ({uid1}-{uid2})"
        return ChatRecordService._build_export_text(records, title=title)
