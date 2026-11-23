"""
私聊会话 CRUD 操作
"""
from typing import Optional, List

from sqlalchemy.orm import Session

from app.models.private_chat import PrivateChat


def _normalize_user_ids(user1_id: int, user2_id: int) -> tuple:
    """将两个用户 ID 按固定顺序排列，保证唯一约束的一致性"""
    if user1_id < user2_id:
        return user1_id, user2_id
    return user2_id, user1_id


def get_private_chat(db: Session, private_chat_id: int) -> Optional[PrivateChat]:
    """获取私聊会话"""
    return db.query(PrivateChat).filter(PrivateChat.id == private_chat_id).first()


def get_private_chat_by_users(db: Session, user1_id: int, user2_id: int) -> Optional[PrivateChat]:
    """根据两个用户获取私聊会话（支持任意顺序）"""
    low_id, high_id = _normalize_user_ids(user1_id, user2_id)
    result = db.query(PrivateChat).filter(
        (PrivateChat.user1_id == low_id) & (PrivateChat.user2_id == high_id)
    ).first()
    return result


def create_private_chat(db: Session, user1_id: int, user2_id: int) -> PrivateChat:
    """创建私聊会话（幂等，已存在则直接返回）"""
    existing = get_private_chat_by_users(db, user1_id, user2_id)
    if existing:
        return existing
    low_id, high_id = _normalize_user_ids(user1_id, user2_id)
    chat = PrivateChat(user1_id=low_id, user2_id=high_id)
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return chat


def is_private_chat_participant(db: Session, private_chat_id: int, user_id: int) -> bool:
    """判断用户是否为私聊参与者"""
    chat = get_private_chat(db, private_chat_id)
    if not chat:
        return False
    return chat.user1_id == user_id or chat.user2_id == user_id


def get_user_private_chats(db: Session, user_id: int) -> List[PrivateChat]:
    """获取用户的所有私聊会话列表"""
    return db.query(PrivateChat).filter(
        (PrivateChat.user1_id == user_id) | (PrivateChat.user2_id == user_id)
    ).all()


def delete_private_chat(db: Session, private_chat_id: int) -> bool:
    """删除私聊会话"""
    chat = get_private_chat(db, private_chat_id)
    if not chat:
        return False
    db.delete(chat)
    db.commit()
    return True