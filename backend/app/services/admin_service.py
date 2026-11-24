"""
管理员服务层
"""
from typing import Optional, List, Tuple
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session

from app.crud import (
    get_user, get_users, get_rooms, count_rooms, get_room, update_user, update_room,
    get_room_member_count, get_room_member_counts,
    remove_member_from_room, is_room_member, count_users,
)
from app.models.user import User
from app.models.room import Room
from app.models.message import Message
from app.schemas.user import UserResponse
from app.schemas.room import RoomResponse


class AdminServiceError(Exception):
    def __init__(self, message: str, error_code: str = ""):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


class AdminService:
    """管理员服务"""

    @staticmethod
    def _ensure_admin(user: User):
        if user.role != "admin":
            raise AdminServiceError("需要管理员权限", "ADMIN_001")

    # 用户管理
    @staticmethod
    def list_users(db: Session, admin: User, skip: int = 0,
                   limit: int = 100, keyword: str = "") -> Tuple[List[UserResponse], int]:
        AdminService._ensure_admin(admin)
        users = get_users(db, skip=skip, limit=limit, keyword=keyword)
        total = count_users(db, keyword=keyword)
        return [UserResponse.model_validate(u) for u in users], total

    @staticmethod
    def get_user_detail(db: Session, admin: User, user_id: int) -> UserResponse:
        AdminService._ensure_admin(admin)
        user = get_user(db, user_id)
        if not user:
            raise AdminServiceError("用户不存在", "ADMIN_002")
        return UserResponse.model_validate(user)

    @staticmethod
    def set_user_status(db: Session, admin: User, user_id: int,
                        is_active: bool) -> UserResponse:
        AdminService._ensure_admin(admin)
        user = get_user(db, user_id)
        if not user:
            raise AdminServiceError("用户不存在", "ADMIN_002")
        if user.role == "admin" and user.id != admin.id:
            raise AdminServiceError("不能操作其他管理员", "ADMIN_003")
        updated = update_user(db, user_id, is_active=is_active)
        if not updated:
            raise AdminServiceError("操作失败", "ADMIN_002")
        return UserResponse.model_validate(updated)

    @staticmethod
    def set_user_role(db: Session, admin: User, user_id: int,
                      role: str) -> UserResponse:
        AdminService._ensure_admin(admin)
        if role not in ("user", "admin"):
            raise AdminServiceError("无效的角色类型", "ADMIN_004")
        user = get_user(db, user_id)
        if not user:
            raise AdminServiceError("用户不存在", "ADMIN_002")
        if user.id == admin.id:
            raise AdminServiceError("不能修改自己的角色", "ADMIN_003")
        updated = update_user(db, user_id, role=role)
        if not updated:
            raise AdminServiceError("操作失败", "ADMIN_002")
        return UserResponse.model_validate(updated)

    @staticmethod
    def toggle_user_status(db: Session, admin: User, user_id: int) -> UserResponse:
        AdminService._ensure_admin(admin)
        user = get_user(db, user_id)
        if not user:
            raise AdminServiceError("用户不存在", "ADMIN_002")
        if user.role == "admin" and user.id != admin.id:
            raise AdminServiceError("不能操作其他管理员", "ADMIN_003")
        if user.id == admin.id:
            raise AdminServiceError("不能禁用自己", "ADMIN_003")
        updated = update_user(db, user_id, is_active=not user.is_active)
        if not updated:
            raise AdminServiceError("操作失败", "ADMIN_002")
        return UserResponse.model_validate(updated)

    # 聊天室管理
    @staticmethod
    def list_rooms(db: Session, admin: User, skip: int = 0,
                   limit: int = 100) -> List[RoomResponse]:
        AdminService._ensure_admin(admin)
        rooms = get_rooms(db, skip=skip, limit=limit)
        counts = get_room_member_counts(db, [room.id for room in rooms])
        result = []
        for room in rooms:
            resp = RoomResponse.model_validate(room)
            resp.member_count = counts.get(room.id, 0)
            result.append(resp)
        return result

    @staticmethod
    def close_room(db: Session, admin: User, room_id: int) -> bool:
        AdminService._ensure_admin(admin)
        room = get_room(db, room_id)
        if not room:
            raise AdminServiceError("聊天室不存在", "ADMIN_005")
        return update_room(db, room_id, is_active=False) is not None

    @staticmethod
    def toggle_room_status(db: Session, admin: User, room_id: int) -> RoomResponse:
        AdminService._ensure_admin(admin)
        room = get_room(db, room_id)
        if not room:
            raise AdminServiceError("聊天室不存在", "ADMIN_005")
        updated = update_room(db, room_id, is_active=not room.is_active)
        if not updated:
            raise AdminServiceError("操作失败", "ADMIN_005")
        resp = RoomResponse.model_validate(updated)
        resp.member_count = get_room_member_count(db, room_id)
        return resp

    @staticmethod
    def remove_room_member(db: Session, admin: User, room_id: int,
                           user_id: int) -> bool:
        AdminService._ensure_admin(admin)
        room = get_room(db, room_id)
        if not room:
            raise AdminServiceError("聊天室不存在", "ADMIN_005")
        if not is_room_member(db, room_id, user_id):
            raise AdminServiceError("该用户不在聊天室中", "ADMIN_006")
        if room.owner_id == user_id:
            raise AdminServiceError("不能移除群主", "ADMIN_007")
        return remove_member_from_room(db, room_id, user_id)

    # 系统管理
    @staticmethod
    def get_system_stats(db: Session, admin: User) -> dict:
        AdminService._ensure_admin(admin)
        total_users = count_users(db)
        total_rooms = count_rooms(db)
        total_messages = db.query(Message).count()
        today_start = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        active_users_today = db.query(User).filter(
            User.last_login.isnot(None),
            User.last_login >= today_start,
        ).count()

        return {
            "total_users": total_users,
            "total_rooms": total_rooms,
            "total_messages": total_messages,
            "active_users_today": active_users_today,
        }

    @staticmethod
    def get_room_history(db: Session, admin: User, room_id: int,
                         days: int = 7) -> dict:
        AdminService._ensure_admin(admin)
        from datetime import datetime, timedelta, timezone
        room = get_room(db, room_id)
        if not room:
            raise AdminServiceError("聊天室不存在", "ADMIN_005")

        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        member_count = get_room_member_count(db, room_id)
        msg_count = db.query(Message).filter(
            Message.room_id == room_id,
            Message.created_at >= cutoff,
            Message.is_deleted.is_(False),
        ).count()

        return {
            "room_id": room_id,
            "room_name": room.name,
            "member_count": member_count,
            "message_count_7d": msg_count,
        }
