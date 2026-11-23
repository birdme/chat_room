"""
聊天室 CRUD
"""
from typing import Optional, List
from sqlalchemy.orm import Session

from app.models.room import Room, room_members
from app.models.user import User
from app.core.config import settings


def get_room(db: Session, room_id: int) -> Optional[Room]:
    return db.query(Room).filter(Room.id == room_id).first()


def get_rooms(db: Session, skip: int = 0, limit: int = 50) -> List[Room]:
    return db.query(Room).filter(Room.is_active.is_(True)).offset(skip).limit(limit).all()


def create_room(db: Session, name: str, description: str,
                owner_id: int, type: str = "group",
                max_members: int = settings.DEFAULT_MAX_MEMBERS) -> Room:
    room = Room(
        name=name,
        description=description,
        owner_id=owner_id,
        type=type,
        max_members=max_members,
    )
    db.add(room)
    db.commit()
    db.refresh(room)
    add_member_to_room(db, room.id, owner_id)
    return room


def update_room(db: Session, room_id: int, **kwargs) -> Optional[Room]:
    room = get_room(db, room_id)
    if not room:
        return None
    for key, value in kwargs.items():
        if value is not None and hasattr(room, key):
            setattr(room, key, value)
    db.commit()
    db.refresh(room)
    return room


def add_member_to_room(db: Session, room_id: int, user_id: int) -> bool:
    room = get_room(db, room_id)
    if not room:
        return False
    exists = db.query(room_members).filter(
        room_members.c.room_id == room_id,
        room_members.c.user_id == user_id,
    ).first()
    if exists:
        return True
    current_count = db.query(room_members).filter(
        room_members.c.room_id == room_id
    ).count()
    if current_count >= room.max_members:
        return False
    db.execute(room_members.insert().values(room_id=room_id, user_id=user_id))
    db.commit()
    return True


def remove_member_from_room(db: Session, room_id: int, user_id: int) -> bool:
    db.execute(
        room_members.delete().where(
            room_members.c.room_id == room_id,
            room_members.c.user_id == user_id,
        )
    )
    db.commit()
    return True


def get_room_members(db: Session, room_id: int) -> List[User]:
    room = get_room(db, room_id)
    if not room:
        return []
    return room.members.all()


def get_user_rooms(db: Session, user_id: int) -> List[Room]:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return []
    return user.rooms.all()


def is_room_member(db: Session, room_id: int, user_id: int) -> bool:
    return db.query(room_members).filter(
        room_members.c.room_id == room_id,
        room_members.c.user_id == user_id,
    ).first() is not None