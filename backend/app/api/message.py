"""
消息 API 路由
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from sqlalchemy.orm import Session
import os

from app.database import get_db
from app.schemas.message import MessageCreate, MessageResponse, MessageSearch
from app.crud.message import (
    create_message, get_message, get_room_messages,
    search_messages, delete_message, pin_message, create_attachment,
)
from app.crud.room import is_room_member, get_room
from app.core.security import get_current_active_user
from app.core.file_storage import save_upload_file
from app.core.config import settings
from app.models.user import User

router = APIRouter(prefix="/api/messages", tags=["消息"])


@router.get("/room/{room_id}", response_model=List[MessageResponse])
def list_messages(room_id: int, skip: int = Query(0, ge=0),
                  limit: int = Query(100, ge=1, le=200),
                  db: Session = Depends(get_db),
                  current_user: User = Depends(get_current_active_user)):
    if not is_room_member(db, room_id, current_user.id):
        raise HTTPException(status_code=403, detail="你不是该聊天室成员")
    messages = get_room_messages(db, room_id, skip=skip, limit=limit)
    result = []
    for msg in messages:
        msg_resp = MessageResponse.model_validate(msg)
        if msg.sender:
            msg_resp.sender_name = msg.sender.nickname or msg.sender.username
            msg_resp.sender_avatar = msg.sender.avatar
        result.append(msg_resp)
    return result


@router.post("", response_model=MessageResponse, status_code=201)
def send_message(data: MessageCreate, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_active_user)):
    if not is_room_member(db, data.room_id, current_user.id):
        raise HTTPException(status_code=403, detail="你不是该聊天室成员")
    msg = create_message(db, room_id=data.room_id, sender_id=current_user.id,
                         msg_type=data.msg_type, content=data.content,
                         reply_to=data.reply_to)
    msg_resp = MessageResponse.model_validate(msg)
    msg_resp.sender_name = current_user.nickname or current_user.username
    msg_resp.sender_avatar = current_user.avatar
    return msg_resp


@router.get("/search", response_model=List[MessageResponse])
def search_messages_api(room_id: int = Query(...), keyword: str = Query(""),
                        sender_id: int = Query(None), msg_type: str = Query(None),
                        page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                        db: Session = Depends(get_db),
                        current_user: User = Depends(get_current_active_user)):
    if not is_room_member(db, room_id, current_user.id):
        raise HTTPException(status_code=403, detail="你不是该聊天室成员")
    messages = search_messages(db, room_id, keyword=keyword,
                               sender_id=sender_id, msg_type=msg_type,
                               skip=(page - 1) * page_size, limit=page_size)
    result = []
    for msg in messages:
        msg_resp = MessageResponse.model_validate(msg)
        if msg.sender:
            msg_resp.sender_name = msg.sender.nickname or msg.sender.username
            msg_resp.sender_avatar = msg.sender.avatar
        result.append(msg_resp)
    return result


@router.delete("/{message_id}", response_model=dict)
def delete_message_api(message_id: int, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_active_user)):
    msg = get_message(db, message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="消息不存在")
    if msg.sender_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="无权限删除")
    delete_message(db, message_id)
    return {"message": "删除成功"}


@router.post("/{message_id}/pin", response_model=dict)
def pin_message_api(message_id: int, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    msg = get_message(db, message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="消息不存在")
    room = get_room(db, msg.room_id)
    if room.owner_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="只有群主或管理员可以置顶")
    pin_message(db, message_id)
    return {"message": "操作成功"}


@router.post("/upload", response_model=dict)
async def upload_file(file: UploadFile = File(...), room_id: int = Form(...),
                      db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_active_user)):
    if not is_room_member(db, room_id, current_user.id):
        raise HTTPException(status_code=403, detail="你不是该聊天室成员")
    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE:
        max_mb = settings.MAX_UPLOAD_SIZE / 1024 / 1024
        raise HTTPException(status_code=400, detail=f"文件大小不能超过{max_mb}MB")
    saved = save_upload_file(content, file.filename, sub_dir="chat_files")
    msg = create_message(db, room_id=room_id, sender_id=current_user.id,
                         msg_type="file", content=file.filename)
    create_attachment(db, message_id=msg.id, filename=saved["saved_name"],
                      original_name=file.filename, file_path=saved["relative_path"],
                      file_size=len(content), mime_type=file.content_type or "")
    return {"message": "上传成功", "file": saved["saved_name"]}
