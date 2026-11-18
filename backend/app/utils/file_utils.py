"""
File utility functions for chat room file operations.

Provides message file (JSONL format) path construction, read/write/append.
"""

import os
import json
import uuid
from typing import Optional, List, Dict, Any, Generator


_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
DATA_ROOT = os.path.join(_BACKEND_DIR, "data")
MESSAGES_DIR = os.path.join(DATA_ROOT, "messages")
UPLOADS_DIR = os.path.join(DATA_ROOT, "uploads")
EXPORTS_DIR = os.path.join(DATA_ROOT, "exports")
CHUNK_DIR = os.path.join(DATA_ROOT, "chunks")


def ensure_dirs():
    for d in (DATA_ROOT, MESSAGES_DIR, UPLOADS_DIR, EXPORTS_DIR, CHUNK_DIR):
        os.makedirs(d, exist_ok=True)


def room_message_path(room_id: int) -> str:
    return os.path.join(MESSAGES_DIR, f"room_{room_id}.json")


def private_message_path(uid1: int, uid2: int) -> str:
    a, b = sorted([uid1, uid2])
    return os.path.join(MESSAGES_DIR, f"private_{a}-{b}.json")


def safe_filename(original: str) -> str:
    ext = os.path.splitext(original)[1].lower()
    return f"{uuid.uuid4().hex}{ext}"


def upload_path(original_filename: str) -> str:
    return os.path.join(UPLOADS_DIR, safe_filename(original_filename))


def export_path(filename: str) -> str:
    return os.path.join(EXPORTS_DIR, filename)


def append_message(file_path: str, message: Dict[str, Any]) -> bool:
    try:
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        line = json.dumps(message, ensure_ascii=False) + "\n"
        with open(file_path, "a", encoding="utf-8") as f:
            f.write(line)
        return True
    except OSError as e:
        print(f"[file_utils] write failed {file_path}: {e}")
        return False


def read_messages_reverse(file_path: str, max_lines: int = 0) -> List[Dict[str, Any]]:
    if not os.path.exists(file_path):
        return []
    messages: List[Dict[str, Any]] = []
    try:
        with open(file_path, "rb") as f:
            f.seek(0, os.SEEK_END)
            pos = f.tell()
            buf = b""
            while pos > 0:
                pos -= 1
                f.seek(pos)
                byte = f.read(1)
                if byte == b"\n" and buf:
                    line = buf[::-1].decode("utf-8", errors="replace").strip()
                    buf = b""
                    if line:
                        try:
                            messages.append(json.loads(line))
                            if max_lines > 0 and len(messages) >= max_lines:
                                return messages
                        except json.JSONDecodeError:
                            continue
                else:
                    buf += byte
            if buf:
                line = buf[::-1].decode("utf-8", errors="replace").strip()
                if line:
                    try:
                        messages.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    except OSError as e:
        print(f"[file_utils] read failed {file_path}: {e}")
    return messages


def read_messages_by_time(
    file_path: str,
    start_time: Optional[float] = None,
    end_time: Optional[float] = None,
    max_lines: int = 0,
) -> List[Dict[str, Any]]:
    messages = read_messages_reverse(file_path, max_lines=max_lines)
    result = []
    for msg in messages:
        ts = msg.get("ts", 0) or msg.get("created_at", 0)
        if ts > 1e12:
            ts = ts / 1000
        if start_time is not None and ts < start_time:
            continue
        if end_time is not None and ts > end_time:
            continue
        result.append(msg)
    return result


def count_message_lines(file_path: str) -> int:
    if not os.path.exists(file_path):
        return 0
    try:
        with open(file_path, "rb") as f:
            return sum(1 for _ in f)
    except OSError:
        return 0


def delete_message_file(file_path: str) -> bool:
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            return True
        return False
    except OSError as e:
        print(f"[file_utils] delete failed {file_path}: {e}")
        return False


def get_file_size_mb(file_path: str) -> float:
    try:
        return os.path.getsize(file_path) / 1048576
    except OSError:
        return 0.0


def list_message_files(target: Optional[str] = None) -> Generator[str, None, None]:
    target = target or MESSAGES_DIR
    if not os.path.exists(target):
        return
    for f in os.listdir(target):
        if f.endswith(".json"):
            yield os.path.join(target, f)


def check_disk_space(min_free_mb: int = 500) -> bool:
    try:
        import shutil
        usage = shutil.disk_usage(DATA_ROOT)
        return usage.free / 1048576 >= min_free_mb
    except Exception:
        return True


def file_exists(file_path: str) -> bool:
    return os.path.exists(file_path)
