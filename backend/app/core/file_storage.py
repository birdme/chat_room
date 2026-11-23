"""
文件存储模块（已弃用）

⚠️ 此模块仅保留向后兼容。新代码请使用 app.services.file_service.FileService，
它提供了更完整的文件上传/下载/权限控制能力，且已支持流式写入。

本模块与 FileService 功能重叠（Issue #49），后续将逐步移除。
"""
import warnings
warnings.warn(
    "app.core.file_storage 已弃用，请改用 app.services.file_service.FileService",
    DeprecationWarning,
    stacklevel=2,
)

import os
import uuid
from pathlib import Path
from typing import Optional

from app.core.config import settings


def get_upload_dir(sub_dir: str = "") -> str:
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    if sub_dir:
        target = upload_dir / sub_dir
        target.mkdir(parents=True, exist_ok=True)
        return str(target)
    return str(upload_dir)


def save_upload_file(file_bytes: bytes, original_filename: str, sub_dir: str = "") -> dict:
    upload_path = get_upload_dir(sub_dir)
    ext = os.path.splitext(original_filename)[1]
    saved_name = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(upload_path, saved_name)
    with open(file_path, "wb") as f:
        f.write(file_bytes)
    relative_path = os.path.join(sub_dir, saved_name) if sub_dir else saved_name
    return {
        "saved_name": saved_name,
        "file_path": file_path,
        "relative_path": relative_path,
    }


def delete_file(relative_path: str) -> bool:
    full_path = os.path.join(settings.UPLOAD_DIR, relative_path)
    if os.path.exists(full_path):
        os.remove(full_path)
        return True
    return False


def get_file_url(relative_path: str) -> str:
    return f"{settings.STATIC_URL_PREFIX}/{relative_path.replace(os.sep, '/')}"
