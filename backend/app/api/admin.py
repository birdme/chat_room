"""
管理员 API 路由
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.user import UserResponse
from app.schemas.room import RoomResponse
from app.crud.user import get_users, get_user, update_user
from app.crud.room import get_rooms, get_room, update_room
from app.core.security import get_current_admin
from app.models.user import User

router = APIRouter(prefix="/api/admin", tags=["管理"])


@router.get("/users", response_model=List[UserResponse])
def list_users(skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
               db: Session = Depends(get_db),
               current_user: User = Depends(get_current_admin)):
    users = get_users(db, skip=skip, limit=limit)
    return [UserResponse.model_validate(u) for u in users]


@router.put("/users/{user_id}/status", response_model=UserResponse)
def toggle_user_status(user_id: int, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_admin)):
    user = get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="不能禁用自己")
    updated = update_user(db, user_id, is_active=not user.is_active)
    return UserResponse.model_validate(updated)


@router.get("/rooms", response_model=List[RoomResponse])
def list_all_rooms(skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
                   db: Session = Depends(get_db),
                   current_user: User = Depends(get_current_admin)):
    rooms = get_rooms(db, skip=skip, limit=limit)
    result = []
    for room in rooms:
        room_resp = RoomResponse.model_validate(room)
        room_resp.member_count = len(room.members)
        result.append(room_resp)
    return result


@router.put("/rooms/{room_id}/status", response_model=RoomResponse)
def toggle_room_status(room_id: int, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_admin)):
    room = get_room(db, room_id)
    if not room:
        raise HTTPException(status_code=404, detail="聊天室不存在")
    updated = update_room(db, room_id, is_active=not room.is_active)
    return RoomResponse.model_validate(updated)
