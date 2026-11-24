"""
文件服务层
"""
import io
import mimetypes
import os
import uuid
from datetime import datetime
from typing import Optional, BinaryIO
from sqlalchemy.orm import Session

from app.core.config import settings
from app.crud import (
    get_room, is_room_member, create_attachment,
    create_message, get_message,
)
from app.models.attachment import Attachment
from app.models.user import User
from app.schemas.message import AttachmentResponse
from app.services.chat_record_service import ChatRecordService


class FileServiceError(Exception):
    def __init__(self, message: str, error_code: str = ""):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


class FileService:
    """文件服务"""

    @staticmethod
    async def upload_file(
        db: Session,
        file: BinaryIO,
        filename: str,
        room_id: int,
        msg_type: str,
        sender: User,
    ) -> AttachmentResponse:
        room = get_room(db, room_id)
        if not room or not room.is_active:
            raise FileServiceError("聊天室不存在或已关闭", "FILE_001")
        if not is_room_member(db, room_id, sender.id):
            raise FileServiceError("你不是该聊天室成员", "FILE_002")

        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in settings.ALLOWED_EXTENSIONS:
            raise FileServiceError(f"不支持的文件类型: .{ext}", "FILE_003")

        # 获取文件大小
        if isinstance(file, io.IOBase):
            file.seek(0, os.SEEK_END)
            file_size = file.tell()
            file.seek(0)
        else:
            file_size = 0

        max_size = settings.MAX_UPLOAD_SIZE
        max_mb = max_size // (1024 * 1024)
        if file_size > max_size:
            raise FileServiceError(f"文件大小超出限制（最大{max_mb}MB）", "FILE_004")

        # 生成唯一文件名
        unique_name = f"{uuid.uuid4().hex}.{ext}"
        date_prefix = datetime.now().strftime("%Y/%m%d")
        relative_dir = os.path.join(settings.UPLOAD_DIR, "files", str(room_id), date_prefix)
        os.makedirs(relative_dir, exist_ok=True)
        save_path = os.path.join(relative_dir, unique_name)

        # 流式写入文件，避免大文件一次性读入内存
        with open(save_path, "wb") as dest:
            while chunk := file.read(1024 * 1024):  # 每次读 1MB
                dest.write(chunk)

        # 自动检测 MIME 类型
        mime_type, _ = mimetypes.guess_type(filename)
        mime_type = mime_type or "application/octet-stream"

        # 创建消息记录
        relative_path = os.path.join("files", str(room_id), date_prefix, unique_name)
        msg = create_message(db, room_id=room_id, sender_id=sender.id,
                             msg_type=msg_type, content=filename)

        # 创建附件记录
        att = create_attachment(
            db, message_id=msg.id, filename=unique_name,
            original_name=filename, file_path=relative_path,
            file_size=file_size, mime_type=mime_type,
        )

        # 核心设计要求：同步写入 JSONL 聊天记录文件
        sender_name = sender.nickname or sender.username
        ChatRecordService.append_room_message(
            message_id=msg.id,
            sender_id=sender.id,
            sender_name=sender_name,
            content=filename,
            msg_type=msg_type,
            room_id=room_id,
            attachments=[{
                "filename": att.filename,
                "original_name": att.original_name,
                "file_path": att.file_path,
                "file_size": att.file_size,
                "mime_type": att.mime_type,
            }],
        )

        return AttachmentResponse.model_validate(att)

    @staticmethod
    def get_file_path(attachment_record) -> Optional[str]:
        """获取文件的绝对路径"""
        path = attachment_record.file_path
        if not path:
            return None
        full_path = os.path.join(settings.UPLOAD_DIR, path)
        if os.path.exists(full_path):
            return full_path
        return None

    @staticmethod
    def get_file_url(db: Session, attachment_id: int, user: User) -> dict:
        """获取文件的下载 URL 和信息"""
        att = db.query(Attachment).filter(Attachment.id == attachment_id).first()
        if not att:
            raise FileServiceError("文件不存在", "FILE_005")

        msg = get_message(db, att.message_id)
        if not msg:
            raise FileServiceError("文件所属消息不存在", "FILE_005")

        if not is_room_member(db, msg.room_id, user.id) and user.role != "admin":
            raise FileServiceError("无权访问此文件", "FILE_002")

        full_path = os.path.join(settings.UPLOAD_DIR, att.file_path)
        exists = os.path.exists(full_path)

        return {
            "id": att.id,
            "original_name": att.original_name,
            "file_size": att.file_size,
            "mime_type": att.mime_type,
            "file_path": att.file_path,
            "exists": exists,
        }
