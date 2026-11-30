"""
聊天室 API 路由
"""
from typing import List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.room import RoomCreate, RoomResponse, RoomUpdate, RoomMemberResponse
from app.services.room_service import RoomService, RoomServiceError
from app.services.chat_record_service import ChatRecordService
from app.core.security import get_current_active_user
from app.models.user import User
from app.crud.room import get_room, is_room_member

router = APIRouter(prefix="/api/rooms", tags=["聊天室"])


def _raise_room_error(err) -> None:
    msg = err.message
    if "不存在" in msg:
        raise HTTPException(status_code=404, detail=msg)
    if "无权" in msg:
        raise HTTPException(status_code=403, detail=msg)
    raise HTTPException(status_code=400, detail=msg)


@router.get("", response_model=List[RoomResponse])
def list_rooms(skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
               db: Session = Depends(get_db),
               current_user: User = Depends(get_current_active_user)):
    return RoomService.list_rooms(db, skip=skip, limit=limit)


@router.post("", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
def create_room_api(data: RoomCreate, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    try:
        return RoomService.create(db, data, current_user)
    except RoomServiceError as e:
        _raise_room_error(e)


@router.get("/{room_id}", response_model=RoomResponse)
def get_room_detail(room_id: int, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    try:
        return RoomService.get_room_info(db, room_id, current_user)
    except RoomServiceError as e:
        _raise_room_error(e)


@router.put("/{room_id}", response_model=RoomResponse)
def update_room_api(room_id: int, data: RoomUpdate, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    try:
        return RoomService.update(db, room_id, data, current_user)
    except RoomServiceError as e:
        _raise_room_error(e)


@router.delete("/{room_id}", response_model=dict)
def delete_room_api(room_id: int, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    try:
        RoomService.delete(db, room_id, current_user)
    except RoomServiceError as e:
        _raise_room_error(e)
    return {"message": "删除成功"}


@router.post("/{room_id}/join", response_model=dict)
def join_room(room_id: int, db: Session = Depends(get_db),
              current_user: User = Depends(get_current_active_user)):
    try:
        RoomService.join_room(db, room_id, current_user)
    except RoomServiceError as e:
        _raise_room_error(e)
    return {"message": "加入成功"}


@router.post("/{room_id}/leave", response_model=dict)
def leave_room(room_id: int, db: Session = Depends(get_db),
               current_user: User = Depends(get_current_active_user)):
    try:
        RoomService.leave_room(db, room_id, current_user)
    except RoomServiceError as e:
        _raise_room_error(e)
    return {"message": "退出成功"}


@router.get("/{room_id}/members", response_model=List[RoomMemberResponse])
def list_members(room_id: int, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_active_user)):
    try:
        return RoomService.get_members(db, room_id, current_user)
    except RoomServiceError as e:
        _raise_room_error(e)


@router.get("/{room_id}/export")
def export_room_messages(
    room_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """导出聊天室聊天记录（txt 下载）"""
    room = get_room(db, room_id)
    if not room or not room.is_active:
        raise HTTPException(status_code=404, detail="聊天室不存在或已关闭")
    if not is_room_member(db, room_id, current_user.id) and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="你不是该聊天室成员")

    # 从 JSONL 文件导出
    if not ChatRecordService.room_message_file_exists(room_id):
        raise HTTPException(status_code=404, detail="该聊天室暂无聊天记录")

    text = ChatRecordService.export_room_messages(room_id)
    filename = f"room_{room_id}_chats_{datetime.now().strftime('%Y%m%d%H%M%S')}.txt"
    return Response(
        content=text,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
