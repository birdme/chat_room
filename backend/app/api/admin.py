"""
管理员 API 路由
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.user import UserResponse
from app.schemas.room import RoomResponse
from app.services.admin_service import AdminService, AdminServiceError
from app.core.security import get_current_admin
from app.models.user import User

router = APIRouter(prefix="/api/admin", tags=["管理"])


def _raise_admin_error(err) -> None:
    msg = err.message
    if "不存在" in msg:
        raise HTTPException(status_code=404, detail=msg)
    raise HTTPException(status_code=400, detail=msg)


@router.get("/users", response_model=List[UserResponse])
def list_users(skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
               keyword: str = Query("", max_length=100),
               db: Session = Depends(get_db),
               current_user: User = Depends(get_current_admin)):
    users, _ = AdminService.list_users(db, current_user, skip=skip, limit=limit, keyword=keyword)
    return users


@router.put("/users/{user_id}/status", response_model=UserResponse)
def toggle_user_status(user_id: int, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_admin)):
    try:
        return AdminService.toggle_user_status(db, current_user, user_id)
    except AdminServiceError as e:
        _raise_admin_error(e)


@router.get("/rooms", response_model=List[RoomResponse])
def list_all_rooms(skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
                   db: Session = Depends(get_db),
                   current_user: User = Depends(get_current_admin)):
    return AdminService.list_rooms(db, current_user, skip=skip, limit=limit)


@router.put("/rooms/{room_id}/status", response_model=RoomResponse)
def toggle_room_status(room_id: int, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_admin)):
    try:
        return AdminService.toggle_room_status(db, current_user, room_id)
    except AdminServiceError as e:
        _raise_admin_error(e)