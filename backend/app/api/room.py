"""
聊天室 API 路由
"""
from typing import List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.room import (
    RoomCreate, RoomResponse, RoomUpdate, RoomMemberResponse,
    RoomInviteCreate, RoomInviteResponse, RoomMemberRoleUpdate,
)
from app.services.room_service import RoomService, RoomServiceError
from app.services.chat_record_service import ChatRecordService
from app.core.security import get_current_active_user
from app.models.user import User
from app.crud.room import get_room, is_room_member, is_room_admin

router = APIRouter(prefix="/api/rooms", tags=["聊天室"])


def _raise_room_error(err) -> None:
    msg = err.message
    code = getattr(err, "error_code", "")
    if code == "ROOM_002":
        raise HTTPException(status_code=404, detail=msg)
    if code == "ROOM_003":
        raise HTTPException(status_code=403, detail=msg)
    if code == "ROOM_004":
        raise HTTPException(status_code=409, detail=msg)
    if code == "ROOM_008":
        raise HTTPException(status_code=404, detail=msg)
    if "不存在" in msg:
        raise HTTPException(status_code=404, detail=msg)
    if "无权" in msg:
        raise HTTPException(status_code=403, detail=msg)
    raise HTTPException(status_code=400, detail=msg)


@router.get("", response_model=List[RoomResponse])
def list_rooms(skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
               db: Session = Depends(get_db),
               current_user: User = Depends(get_current_active_user)):
    return RoomService.list_rooms(db, current_user, skip=skip, limit=limit)


@router.get("/invitable-users", response_model=List[RoomMemberResponse])
def list_invitable_users(db: Session = Depends(get_db),
                         current_user: User = Depends(get_current_active_user)):
    """返回可被当前用户邀请进自己房间的用户（排除已有成员）"""
    from app.crud.user import get_users
    from app.crud.room import get_user_rooms, is_room_member
    rooms = [
        r for r in get_user_rooms(db, current_user.id)
        if r.owner_id == current_user.id or is_room_admin(db, r.id, current_user.id)
    ]
    if not rooms:
        return []
    owner_room_ids = [r.id for r in rooms]
    result = []
    for u in get_users(db, limit=500):
        if u.id == current_user.id:
            continue
        if owner_room_ids and all(is_room_member(db, rid, u.id) for rid in owner_room_ids):
            continue
        result.append(u)
    return result


@router.get("/invites", response_model=List[RoomInviteResponse])
def list_my_invites(db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    return RoomService.list_invites(db, current_user)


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


@router.post("/{room_id}/invites", response_model=RoomInviteResponse, status_code=status.HTTP_201_CREATED)
def invite_room_member(room_id: int, data: RoomInviteCreate,
                       db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_active_user)):
    try:
        return RoomService.invite_member(db, room_id, data.invitee_id, current_user)
    except RoomServiceError as e:
        _raise_room_error(e)


@router.post("/invites/{invite_id}/accept", response_model=dict)
def accept_room_invite(invite_id: int, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_active_user)):
    try:
        RoomService.accept_invite(db, invite_id, current_user)
    except RoomServiceError as e:
        _raise_room_error(e)
    return {"message": "已加入聊天室"}


@router.post("/invites/{invite_id}/reject", response_model=dict)
def reject_room_invite(invite_id: int, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_active_user)):
    try:
        RoomService.reject_invite(db, invite_id, current_user)
    except RoomServiceError as e:
        _raise_room_error(e)
    return {"message": "已拒绝邀请"}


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


@router.delete("/{room_id}/members/{user_id}", response_model=dict)
def remove_room_member(room_id: int, user_id: int, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_active_user)):
    try:
        RoomService.remove_member(db, room_id, user_id, current_user)
    except RoomServiceError as e:
        _raise_room_error(e)
    return {"message": "已移除成员"}


@router.put("/{room_id}/members/{user_id}/role", response_model=RoomMemberResponse)
def set_room_member_role(room_id: int, user_id: int,
                         data: RoomMemberRoleUpdate,
                         db: Session = Depends(get_db),
                         current_user: User = Depends(get_current_active_user)):
    try:
        return RoomService.set_member_role(
            db, room_id, user_id, data.role, current_user,
        )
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
    if not is_room_member(db, room_id, current_user.id):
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
