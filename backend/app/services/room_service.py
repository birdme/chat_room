"""
聊天室服务层
"""
from typing import Optional, List, Tuple
from sqlalchemy.orm import Session

from app.crud import (
    get_room, get_rooms, create_room, update_room,
    add_member_to_room, remove_member_from_room,
    get_room_member_rows, get_user_rooms, is_room_member, is_room_admin,
    get_room_member_role, set_room_member_role,
    get_user, get_room_member_count, get_room_member_counts,
)
from app.models.room import Room, ROOM_ROLE_ADMIN, ROOM_ROLE_MEMBER
from app.models.user import User
from app.schemas.room import RoomCreate, RoomUpdate, RoomResponse, RoomMemberResponse, RoomInviteResponse
from app.core.config import settings
from app.crud.room_invite import (
    create_or_update_invite, get_invite, get_user_invites, update_invite_status,
)
from app.models.room_invite import RoomInviteStatus


class RoomServiceError(Exception):
    def __init__(self, message: str, error_code: str = ""):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


class RoomService:
    """聊天室服务"""

    @staticmethod
    def create(db: Session, data: RoomCreate, owner: User) -> RoomResponse:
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
        return RoomService._to_response(db, room)

    @staticmethod
    def list_rooms(db: Session, user: User, skip: int = 0, limit: int = 50) -> List[RoomResponse]:
        public_rooms = get_rooms(db, skip=skip, limit=limit)
        user_rooms = get_user_rooms(db, user.id)
        public_ids = {room.id for room in public_rooms}
        member_private_ids = {room.id for room in user_rooms if room.is_active and room.type == "private"}
        visible_public = [room for room in public_rooms if room.id not in member_private_ids]
        visible_private = [room for room in user_rooms if room.is_active and room.id in member_private_ids]
        rooms = visible_public + visible_private
        return RoomService._batch_to_response(db, rooms)

    @staticmethod
    def list_user_rooms(db: Session, user: User) -> List[RoomResponse]:
        rooms = get_user_rooms(db, user.id)
        return RoomService._batch_to_response(db, rooms)

    @staticmethod
    def update(db: Session, room_id: int, data: RoomUpdate, user: User) -> RoomResponse:
        room = get_room(db, room_id)
        if not room:
            raise RoomServiceError("聊天室不存在", "ROOM_002")
        if not is_room_admin(db, room_id, user.id):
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
        if not is_room_admin(db, room_id, user.id):
            raise RoomServiceError("无权删除此聊天室", "ROOM_003")
        return update_room(db, room_id, is_active=False) is not None

    @staticmethod
    def join_room(db: Session, room_id: int, user: User) -> bool:
        room = get_room(db, room_id)
        if not room or not room.is_active:
            raise RoomServiceError("聊天室不存在或已关闭", "ROOM_002")
        if room.type == "private" and not is_room_admin(db, room_id, user.id):
            raise RoomServiceError("不公开聊天室仅能通过邀请加入", "ROOM_003")
        member_count = get_room_member_count(db, room_id)
        if member_count >= room.max_members:
            raise RoomServiceError("聊天室人数已满", "ROOM_004")
        return add_member_to_room(db, room_id, user.id)

    @staticmethod
    def invite_member(db: Session, room_id: int, invitee_id: int, operator: User) -> RoomInviteResponse:
        room = get_room(db, room_id)
        if not room or not room.is_active:
            raise RoomServiceError("聊天室不存在或已关闭", "ROOM_002")
        if not is_room_admin(db, room_id, operator.id):
            raise RoomServiceError("只有群主或管理员可以邀请成员", "ROOM_003")
        target = get_user(db, invitee_id)
        if not target:
            raise RoomServiceError("用户不存在", "ROOM_006")
        if is_room_member(db, room_id, invitee_id):
            raise RoomServiceError("用户已是聊天室成员", "ROOM_007")
        invite = create_or_update_invite(db, room_id, operator.id, invitee_id)
        return RoomService._to_invite_response(invite)

    @staticmethod
    def list_invites(db: Session, user: User) -> List[RoomInviteResponse]:
        invites = get_user_invites(db, user.id)
        return [RoomService._to_invite_response(i) for i in invites]

    @staticmethod
    def accept_invite(db: Session, invite_id: int, user: User) -> bool:
        invite = get_invite(db, invite_id)
        if not invite or invite.invitee_id != user.id:
            raise RoomServiceError("邀请不存在或无权操作", "ROOM_008")
        if invite.status != RoomInviteStatus.PENDING:
            raise RoomServiceError("邀请已处理", "ROOM_009")
        room = get_room(db, invite.room_id)
        if not room or not room.is_active:
            raise RoomServiceError("聊天室不存在或已关闭", "ROOM_002")
        if get_room_member_count(db, room.id) >= room.max_members:
            raise RoomServiceError("聊天室人数已满", "ROOM_004")
        add_member_to_room(db, room.id, user.id)
        update_invite_status(db, invite.id, RoomInviteStatus.ACCEPTED)
        return True

    @staticmethod
    def reject_invite(db: Session, invite_id: int, user: User) -> bool:
        invite = get_invite(db, invite_id)
        if not invite or invite.invitee_id != user.id:
            raise RoomServiceError("邀请不存在或无权操作", "ROOM_008")
        if invite.status != RoomInviteStatus.PENDING:
            raise RoomServiceError("邀请已处理", "ROOM_009")
        update_invite_status(db, invite.id, RoomInviteStatus.REJECTED)
        return True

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
        if not is_room_member(db, room_id, user.id):
            raise RoomServiceError("你不是该聊天室成员", "ROOM_003")
        return [RoomMemberResponse(**row) for row in get_room_member_rows(db, room_id)]

    @staticmethod
    def add_member(db: Session, room_id: int, user_id: int, operator: User) -> bool:
        room = get_room(db, room_id)
        if not room:
            raise RoomServiceError("聊天室不存在", "ROOM_002")
        if not is_room_admin(db, room_id, operator.id):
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
        if not is_room_admin(db, room_id, operator.id):
            raise RoomServiceError("无权移除成员", "ROOM_003")
        if room.owner_id == user_id:
            raise RoomServiceError("不能移除群主", "ROOM_005")
        if get_room_member_role(db, room_id, operator.id) == ROOM_ROLE_ADMIN \
                and get_room_member_role(db, room_id, user_id) == ROOM_ROLE_ADMIN:
            raise RoomServiceError("管理员不能移除其他管理员", "ROOM_003")
        return remove_member_from_room(db, room_id, user_id)

    @staticmethod
    def set_member_role(db: Session, room_id: int, user_id: int,
                        role: str, operator: User) -> RoomMemberResponse:
        """仅群主可设置管理员；群主角色固定，不参与普通角色变更。"""
        room = get_room(db, room_id)
        if not room:
            raise RoomServiceError("聊天室不存在", "ROOM_002")
        if room.owner_id != operator.id:
            raise RoomServiceError("只有群主可以设置管理员", "ROOM_003")
        if user_id == room.owner_id:
            raise RoomServiceError("不能修改群主角色", "ROOM_003")
        if role not in (ROOM_ROLE_ADMIN, ROOM_ROLE_MEMBER):
            raise RoomServiceError("无效的成员角色", "ROOM_010")
        if not is_room_member(db, room_id, user_id):
            raise RoomServiceError("该用户不在聊天室中", "ROOM_011")
        set_room_member_role(db, room_id, user_id, role)
        for row in get_room_member_rows(db, room_id):
            if row["id"] == user_id:
                return RoomMemberResponse(**row)
        raise RoomServiceError("该用户不在聊天室中", "ROOM_011")

    @staticmethod
    def _to_response(db: Session, room: Room) -> RoomResponse:
        member_count = get_room_member_count(db, room.id)
        resp = RoomResponse.model_validate(room)
        resp.member_count = member_count
        return resp

    @staticmethod
    def _to_invite_response(invite) -> RoomInviteResponse:
        return RoomInviteResponse(
            id=invite.id,
            room_id=invite.room_id,
            inviter_id=invite.inviter_id,
            invitee_id=invite.invitee_id,
            status=invite.status,
            room_name=invite.room.name if invite.room else "",
            inviter_name=invite.inviter.nickname or invite.inviter.username if invite.inviter else "",
        )

    @staticmethod
    def _batch_to_response(db: Session, rooms: List[Room]) -> List[RoomResponse]:
        """批量转换 Room → RoomResponse，一次性查询所有成员数，避免 N+1"""
        room_ids = [room.id for room in rooms]
        counts = get_room_member_counts(db, room_ids)
        from app.websocket.manager import manager
        result = []
        for room in rooms:
            resp = RoomResponse.model_validate(room)
            resp.member_count = counts.get(room.id, 0)
            resp.online_count = manager.get_room_connections(room.id)
            result.append(resp)
        return result
