"""
聊天室服务层
"""
from typing import Optional, List, Tuple
from sqlalchemy.orm import Session

from app.crud import (
    get_room, get_rooms, create_room, update_room,
    add_member_to_room, remove_member_from_room,
    get_room_members, get_user_rooms, is_room_member,
    get_user,
)
from app.models.room import Room
from app.models.user import User
from app.schemas.room import RoomCreate, RoomUpdate, RoomResponse, RoomMemberResponse
from app.core.config import settings


class RoomServiceError(Exception):
    def __init__(self, message: str, error_code: str = ""):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


class RoomService:
    """聊天室服务"""

    @staticmethod
    def create(db: Session, data: RoomCreate, owner: User) -> RoomResponse:
        if owner.role not in ("user", "admin"):
            raise RoomServiceError("无权创建聊天室", "ROOM_001")
        room = create_room(db, name=data.name, description=data.description or "",
                           owner_id=owner.id, type=data.type or "group",
                           max_members=data.max_members or settings.DEFAULT_MAX_MEMBERS)
        return RoomService._to_response(db, room)

    @staticmethod
    def get_room_info(db: Session, room_id: int, user: User) -> RoomResponse:
        room = get_room(db, room_id)
        if not room:
            raise RoomServiceError("聊天室不存在", "ROOM_002")
        if not room.is_active:
            raise RoomServiceError("聊天室已关闭", "ROOM_002")
        member_count = len(get_room_members(db, room_id)) if hasattr(room, "members") else 0
        resp = RoomResponse.model_validate(room)
        resp.member_count = member_count
        return resp

    @staticmethod
    def list_rooms(db: Session, skip: int = 0, limit: int = 50) -> List[RoomResponse]:
        rooms = get_rooms(db, skip=skip, limit=limit)
        result = []
        for room in rooms:
            member_count = len(get_room_members(db, room.id)) if hasattr(room, "members") else 0
            resp = RoomResponse.model_validate(room)
            resp.member_count = member_count
            result.append(resp)
        return result

    @staticmethod
    def list_user_rooms(db: Session, user: User) -> List[RoomResponse]:
        rooms = get_user_rooms(db, user.id)
        result = []
        for room in rooms:
            member_count = len(get_room_members(db, room.id)) if hasattr(room, "members") else 0
            resp = RoomResponse.model_validate(room)
            resp.member_count = member_count
            result.append(resp)
        return result

    @staticmethod
    def update(db: Session, room_id: int, data: RoomUpdate, user: User) -> RoomResponse:
        room = get_room(db, room_id)
        if not room:
            raise RoomServiceError("聊天室不存在", "ROOM_002")
        if room.owner_id != user.id and user.role != "admin":
            raise RoomServiceError("无权修改此聊天室", "ROOM_003")
        kwargs = data.model_dump(exclude_unset=True)
        updated = update_room(db, room_id, **kwargs)
        if not updated:
            raise RoomServiceError("修改失败", "ROOM_002")
        return RoomService._to_response(db, updated)

    @staticmethod
    def delete(db: Session, room_id: int, user: User) -> bool:
        room = get_room(db, room_id)
        if not room:
            raise RoomServiceError("聊天室不存在", "ROOM_002")
        if room.owner_id != user.id and user.role != "admin":
            raise RoomServiceError("无权删除此聊天室", "ROOM_003")
        return update_room(db, room_id, is_active=False) is not None

    @staticmethod
    def join_room(db: Session, room_id: int, user: User) -> bool:
        room = get_room(db, room_id)
        if not room or not room.is_active:
            raise RoomServiceError("聊天室不存在或已关闭", "ROOM_002")
        members = get_room_members(db, room_id)
        if len(members) >= room.max_members:
            raise RoomServiceError("聊天室人数已满", "ROOM_004")
        return add_member_to_room(db, room_id, user.id)

    @staticmethod
    def leave_room(db: Session, room_id: int, user: User) -> bool:
        room = get_room(db, room_id)
        if not room:
            raise RoomServiceError("聊天室不存在", "ROOM_002")
        if room.owner_id == user.id:
            raise RoomServiceError("群主不能退出，请先转让或删除聊天室", "ROOM_005")
        return remove_member_from_room(db, room_id, user.id)

    @staticmethod
    def get_members(db: Session, room_id: int, user: User) -> List[RoomMemberResponse]:
        room = get_room(db, room_id)
        if not room:
            raise RoomServiceError("聊天室不存在", "ROOM_002")
        if not is_room_member(db, room_id, user.id) and user.role != "admin":
            raise RoomServiceError("你不是该聊天室成员", "ROOM_003")
        members = get_room_members(db, room_id)
        return [RoomMemberResponse.model_validate(m) for m in members]

    @staticmethod
    def add_member(db: Session, room_id: int, user_id: int, operator: User) -> bool:
        room = get_room(db, room_id)
        if not room:
            raise RoomServiceError("聊天室不存在", "ROOM_002")
        if room.owner_id != operator.id and operator.role != "admin":
            raise RoomServiceError("无权添加成员", "ROOM_003")
        target = get_user(db, user_id)
        if not target:
            raise RoomServiceError("用户不存在", "ROOM_006")
        return add_member_to_room(db, room_id, user_id)

    @staticmethod
    def remove_member(db: Session, room_id: int, user_id: int, operator: User) -> bool:
        room = get_room(db, room_id)
        if not room:
            raise RoomServiceError("聊天室不存在", "ROOM_002")
        if room.owner_id != operator.id and operator.role != "admin":
            raise RoomServiceError("无权移除成员", "ROOM_003")
        if room.owner_id == user_id:
            raise RoomServiceError("不能移除群主", "ROOM_005")
        return remove_member_from_room(db, room_id, user_id)

    @staticmethod
    def _to_response(db: Session, room: Room) -> RoomResponse:
        member_count = len(get_room_members(db, room.id))
        resp = RoomResponse.model_validate(room)
        resp.member_count = member_count
        return resp
