"""
私聊 API 路由
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.security import get_current_active_user
from app.models.user import User
from app.crud.private_chat import get_private_chat_by_users, is_private_chat_participant
from app.crud.private_chat import create_private_chat
from app.services.chat_record_service import ChatRecordService

router = APIRouter(prefix="/api/private", tags=["私聊"])


@router.get("/{target_user_id}")
def get_or_create_private_chat(
    target_user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """创建或获取与目标用户的私聊会话
    
    返回 private_chat_id 及目标用户信息。
    """
    if target_user_id == current_user.id:
        raise HTTPException(status_code=400, detail="不能与自己发起私聊")
    
    # 创建（幂等）或获取已有会话
    chat = create_private_chat(db, current_user.id, target_user_id)
    
    # 获取目标用户信息
    from app.models.user import User as UserModel
    target = db.query(UserModel).filter(UserModel.id == target_user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="目标用户不存在")
    
    from app.models.private_chat import PrivateChat as PcModel
    
    return {
        "private_chat_id": chat.id,
        "target_user_id": target.id,
        "target_nickname": target.nickname,
        "target_username": target.username,
        "target_avatar": target.avatar,
    }


@router.get("/{target_user_id}/export")
def export_private_messages(
    target_user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """导出私聊聊天记录（txt 下载）

    要求：当前用户与 target_user_id 之间存在私聊会话（或 target 为用户自己）。
    """
    if target_user_id == current_user.id:
        raise HTTPException(status_code=400, detail="不能导出与自己的私聊记录")

    # 验证私聊会话存在且当前用户是参与者
    chat = get_private_chat_by_users(db, current_user.id, target_user_id)
    if not chat:
        raise HTTPException(status_code=404, detail="私聊会话不存在")
    if not is_private_chat_participant(db, chat.id, current_user.id):
        raise HTTPException(status_code=403, detail="你不是该私聊的参与者")

    # 从 JSONL 文件导出
    if not ChatRecordService.private_message_file_exists(current_user.id, target_user_id):
        raise HTTPException(status_code=404, detail="该私聊会话暂无聊天记录")

    text = ChatRecordService.export_private_messages(current_user.id, target_user_id)
    filename = f"private_{min(current_user.id, target_user_id)}_{max(current_user.id, target_user_id)}_chats_{datetime.now().strftime('%Y%m%d%H%M%S')}.txt"
    return Response(
        content=text,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
