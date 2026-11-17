"""
聊天室 API 路由
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.room import RoomCreate, RoomResponse, RoomUpdate, RoomMemberResponse
from app.crud.room import (
    get_room, get_rooms, create_room, update_room,
    add_member_to_room, remove_member_from_room,
    get_room_members, is_room_member,
)
from app.crud.user import get_user
from app.core.security import get_current_active_user
from app.models.user import User

router = APIRouter(prefix="/api/rooms", tags=["聊天室"])


@router.get("", response_model=List[RoomResponse])
def list_rooms(skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
               db: Session = Depends(get_db),
               current_user: User = Depends(get_current_active_user)):
    rooms = get_rooms(db, skip=skip, limit=limit)
    result = []
    for room in rooms:
        room_resp = RoomResponse.model_validate(room)
        room_resp.member_count = len(room.members)
        result.append(room_resp)
    return result


@router.post("", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
def create_room_api(data: RoomCreate, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    room = create_room(db, name=data.name, description=data.description,
                       owner_id=current_user.id, type=data.type,
                       max_members=data.max_members)
    return RoomResponse.model_validate(room)


@router.get("/{room_id}", response_model=RoomResponse)
def get_room_detail(room_id: int, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    room = get_room(db, room_id)
    if not room:
        raise HTTPException(status_code=404, detail="聊天室不存在")
    room_resp = RoomResponse.model_validate(room)
    room_resp.member_count = len(room.members)
    return room_resp


@router.put("/{room_id}", response_model=RoomResponse)
def update_room_api(room_id: int, data: RoomUpdate, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    room = get_room(db, room_id)
    if not room:
        raise HTTPException(status_code=404, detail="聊天室不存在")
    if room.owner_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="只有群主或管理员可以修改")
    updated = update_room(db, room_id, **data.model_dump(exclude_unset=True))
    return RoomResponse.model_validate(updated)


@router.post("/{room_id}/join", response_model=dict)
def join_room(room_id: int, db: Session = Depends(get_db),
              current_user: User = Depends(get_current_active_user)):
    room = get_room(db, room_id)
    if not room:
        raise HTTPException(status_code=404, detail="聊天室不存在")
    if not room.is_active:
        raise HTTPException(status_code=400, detail="聊天室已关闭")
    success = add_member_to_room(db, room_id, current_user.id)
    if not success:
        raise HTTPException(status_code=400, detail="加入失败，可能已满员")
    return {"message": "加入成功"}


@router.post("/{room_id}/leave", response_model=dict)
def leave_room(room_id: int, db: Session = Depends(get_db),
               current_user: User = Depends(get_current_active_user)):
    if not is_room_member(db, room_id, current_user.id):
        raise HTTPException(status_code=400, detail="你不在该聊天室中")
    remove_member_from_room(db, room_id, current_user.id)
    return {"message": "退出成功"}


@router.get("/{room_id}/members", response_model=List[RoomMemberResponse])
def list_members(room_id: int, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_active_user)):
    members = get_room_members(db, room_id)
    return [RoomMemberResponse.model_validate(m) for m in members]
