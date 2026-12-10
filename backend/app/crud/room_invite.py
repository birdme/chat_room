from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.room_invite import RoomInvite, RoomInviteStatus


def create_or_update_invite(
    db: Session,
    room_id: int,
    inviter_id: int,
    invitee_id: int,
) -> RoomInvite:
    invite = (
        db.query(RoomInvite)
        .filter(RoomInvite.room_id == room_id, RoomInvite.invitee_id == invitee_id)
        .first()
    )
    if not invite:
        invite = RoomInvite(
            room_id=room_id,
            inviter_id=inviter_id,
            invitee_id=invitee_id,
        )
        db.add(invite)
    invite.inviter_id = inviter_id
    invite.status = RoomInviteStatus.PENDING
    db.commit()
    db.refresh(invite)
    return invite


def get_invite(db: Session, invite_id: int) -> Optional[RoomInvite]:
    return db.query(RoomInvite).filter(RoomInvite.id == invite_id).first()


def get_user_invites(
    db: Session,
    user_id: int,
    status: str = RoomInviteStatus.PENDING,
) -> List[RoomInvite]:
    return (
        db.query(RoomInvite)
        .filter(RoomInvite.invitee_id == user_id, RoomInvite.status == status)
        .order_by(RoomInvite.id.desc())
        .all()
    )


def update_invite_status(
    db: Session,
    invite_id: int,
    status: str,
) -> Optional[RoomInvite]:
    invite = get_invite(db, invite_id)
    if not invite:
        return None
    invite.status = status
    db.commit()
    db.refresh(invite)
    return invite
