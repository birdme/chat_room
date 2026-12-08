"""
认证 API 路由
"""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.user import (
    UserCreate, UserLogin, UserResponse, TokenResponse, UserUpdate,
)
from app.services.auth_service import AuthService
from app.core.security import get_current_active_user
from app.core.security import create_access_token
from app.models.user import User
from app.core.config import settings

router = APIRouter(prefix="/api/auth", tags=["认证"])


def _raise_auth_failure(result) -> None:
    if not result.success:
        status_code = 401 if getattr(result, "error_code", "") == "AUTH_002" else 400
        raise HTTPException(status_code=status_code, detail=result.message)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, request: Request, db: Session = Depends(get_db)):
    result = AuthService.register(db, data)
    _raise_auth_failure(result)
    # 创建登录会话（注册成功后直接登录）
    client_info = {}
    client_info["ip"] = request.client.host if request.client else ""
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        client_info["ip"] = xff.split(",")[0].strip()
    ua = request.headers.get("User-Agent", "").lower()
    mobile_keywords = ["mobile", "android", "iphone", "ipad", "phone"]
    client_info["terminal_type"] = "mobile" if any(k in ua for k in mobile_keywords) else "pc"
    from app.crud.login_session import create_login_session
    login_session = create_login_session(
        db,
        user_id=result.user.id,
        username=result.user.username,
        nickname=result.user.nickname,
        ip=client_info["ip"],
        terminal_type=client_info["terminal_type"],
    )
    # 用带 session_id 的 token 覆盖之前不带 session_id 的 token
    result.access_token = create_access_token(data={
        "sub": str(result.user.id),
        "session_id": login_session.session_id,
    })
    return TokenResponse(
        access_token=result.access_token,
        expires_in=result.expires_in,
        user=UserResponse.model_validate(result.user),
    )


@router.post("/login", response_model=TokenResponse)
def login(data: UserLogin, request: Request, db: Session = Depends(get_db)):
    # 从请求头中获取客户端IP和终端类型
    client_info = {}
    client_info["ip"] = request.client.host if request.client else ""
    # 从统一前向代理头 X-Forwarded-For 中获取真实IP（如果存在）
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        client_info["ip"] = xff.split(",")[0].strip()
    # 终端类型检测（mobile / pc），默认 pc
    ua = request.headers.get("User-Agent", "").lower()
    mobile_keywords = ["mobile", "android", "iphone", "ipad", "phone"]
    if any(k in ua for k in mobile_keywords):
        client_info["terminal_type"] = "mobile"
    else:
        client_info["terminal_type"] = "pc"

    result = AuthService.login(db, data, client_info)
    _raise_auth_failure(result)
    return TokenResponse(
        access_token=result.access_token,
        expires_in=result.expires_in,
        user=UserResponse.model_validate(result.user),
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_active_user)):
    return AuthService.get_profile(current_user)


@router.put("/me", response_model=UserResponse)
def update_me(data: UserUpdate, db: Session = Depends(get_db),
              current_user: User = Depends(get_current_active_user)):
    try:
        updated = AuthService.update_profile(db, current_user.id, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not updated:
        raise HTTPException(status_code=404, detail="用户不存在")
    return UserResponse.model_validate(updated)
