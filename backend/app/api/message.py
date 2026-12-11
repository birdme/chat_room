"""
消息 API 路由
"""
import os
from typing import List
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import get_db
from app.schemas.message import MessageCreate, MessageResponse
from app.services.message_service import MessageService, MessageServiceError
from app.services.file_service import FileService, FileServiceError
from app.core.security import get_current_active_user
from app.models.user import User

router = APIRouter(prefix="/api/messages", tags=["消息"])


def _raise_message_error(err) -> None:
    msg = err.message
    code = getattr(err, "error_code", "")
    if code in ("MSG_001", "MSG_003"):
        raise HTTPException(status_code=404, detail=msg)
    if code in ("MSG_002", "MSG_004"):
        raise HTTPException(status_code=403, detail=msg)
    if code in ("FILE_001", "FILE_005"):
        raise HTTPException(status_code=404, detail=msg)
    if code == "FILE_002":
        raise HTTPException(status_code=403, detail=msg)
    if "不存在" in msg:
        raise HTTPException(status_code=404, detail=msg)
    if "无权" in msg:
        raise HTTPException(status_code=403, detail=msg)
    raise HTTPException(status_code=400, detail=msg)


@router.get("/room/{room_id}", response_model=List[MessageResponse])
def list_messages(room_id: int, skip: int = Query(0, ge=0),
                  limit: int = Query(100, ge=1, le=200),
                  db: Session = Depends(get_db),
                  current_user: User = Depends(get_current_active_user)):
    try:
        return MessageService.get_messages(db, room_id, current_user, skip=skip, limit=limit)
    except MessageServiceError as e:
        _raise_message_error(e)


@router.get("/private/{private_chat_id}", response_model=List[MessageResponse])
def list_private_messages(private_chat_id: int, skip: int = Query(0, ge=0),
                          limit: int = Query(100, ge=1, le=200),
                          db: Session = Depends(get_db),
                          current_user: User = Depends(get_current_active_user)):
    try:
        return MessageService.get_private_messages(db, private_chat_id, current_user, skip=skip, limit=limit)
    except MessageServiceError as e:
        _raise_message_error(e)


@router.post("", response_model=MessageResponse, status_code=201)
def send_message(data: MessageCreate, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_active_user)):
    try:
        return MessageService.send_message(db, data, current_user)
    except MessageServiceError as e:
        _raise_message_error(e)


@router.get("/search", response_model=List[MessageResponse])
def search_messages_api(room_id: int = Query(...), keyword: str = Query(""),
                        sender_id: int = Query(None), msg_type: str = Query(None),
                        page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                        db: Session = Depends(get_db),
                        current_user: User = Depends(get_current_active_user)):
    try:
        results, _ = MessageService.search(
            db, room_id, current_user, keyword=keyword,
            sender_id=sender_id, msg_type=msg_type,
            page=page, page_size=page_size,
        )
    except MessageServiceError as e:
        _raise_message_error(e)
    return results


@router.delete("/{message_id}", response_model=dict)
def delete_message_api(message_id: int, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_active_user)):
    try:
        MessageService.delete_message(db, message_id, current_user)
    except MessageServiceError as e:
        _raise_message_error(e)
    return {"message": "删除成功"}


@router.post("/{message_id}/pin", response_model=dict)
def pin_message_api(message_id: int, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    try:
        MessageService.pin_message(db, message_id, current_user)
    except MessageServiceError as e:
        _raise_message_error(e)
    return {"message": "操作成功"}


@router.post("/upload", response_model=dict)
async def upload_file(file: UploadFile = File(...),
                      room_id: Optional[int] = Form(default=None),
                      private_chat_id: Optional[int] = Form(default=None),
                      db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_active_user)):
    filename = file.filename or "unnamed"
    try:
        att = await FileService.upload_file(
            db, file.file, filename, room_id, "file", current_user,
            private_chat_id=private_chat_id,
        )
    except FileServiceError as e:
        _raise_message_error(e)
    return {"message": "上传成功", "file": att.original_name}


@router.get("/files/{attachment_id}/info", response_model=dict)
def get_file_info(attachment_id: int,
                  db: Session = Depends(get_db),
                  current_user: User = Depends(get_current_active_user)):
    try:
        return FileService.get_file_url(db, attachment_id, current_user)
    except FileServiceError as e:
        _raise_message_error(e)


@router.get("/files/{attachment_id}/download")
def download_file(attachment_id: int,
                  db: Session = Depends(get_db),
                  current_user: User = Depends(get_current_active_user)):
    try:
        result = FileService.get_file_url(db, attachment_id, current_user)
    except FileServiceError as e:
        _raise_message_error(e)

    if not result["exists"]:
        raise HTTPException(status_code=404, detail="文件不存在或已被删除")

    full_path = os.path.join(settings.UPLOAD_DIR, result["file_path"])
    return FileResponse(
        path=full_path,
        filename=result["original_name"],
        media_type=result["mime_type"],
        headers={"X-Content-Type-Options": "nosniff"},
    )
