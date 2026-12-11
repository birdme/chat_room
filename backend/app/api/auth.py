"""
认证 API 路由
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.user import (
    UserCreate, UserLogin, UserResponse, TokenResponse, UserUpdate,
)
from app.services.auth_service import AuthService
from app.core.security import (
    get_current_active_user, get_current_session_id, get_current_user,
)
from app.models.user import User

router = APIRouter(prefix="/api/auth", tags=["认证"])


def _raise_auth_failure(result) -> None:
    if not result.success:
        status_code = 401 if getattr(result, "error_code", "") == "AUTH_002" else 400
        raise HTTPException(status_code=status_code, detail=result.message)


def _build_client_info(request: Request) -> dict:
    """从 Request 中提取客户端信息（IP 和终端类型）"""
    client_info = {}
    client_info["ip"] = request.client.host if request.client else ""
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        client_info["ip"] = xff.split(",")[0].strip()
    ua = request.headers.get("User-Agent", "").lower()
    mobile_keywords = ["mobile", "android", "iphone", "ipad", "phone"]
    client_info["terminal_type"] = "mobile" if any(k in ua for k in mobile_keywords) else "pc"
    return client_info



@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, request: Request, db: Session = Depends(get_db)):
    client_info = _build_client_info(request)

    result = AuthService.register(db, data, client_info)
    _raise_auth_failure(result)
    return TokenResponse(
        access_token=result.access_token,
        expires_in=result.expires_in,
        user=UserResponse.model_validate(result.user),
    )


@router.post("/login", response_model=TokenResponse)
def login(data: UserLogin, request: Request, db: Session = Depends(get_db)):
    client_info = _build_client_info(request)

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


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    session_id: Optional[str] = Depends(get_current_session_id),
):
    """刷新当前终端 token；必须使用携带 session_id 的有效 token。

    认证依赖不在这里直接抛 401：不带 session_id 的旧 token 会被业务层
    拒绝并给出明确原因，便于客户端区分“缺少会话”和“登录已失效”。
    """
    if current_user is None or not current_user.is_active:
        raise HTTPException(status_code=401, detail="未登录或令牌已过期")
    result = AuthService.refresh_token(db, current_user, session_id)
    _raise_auth_failure(result)
    return TokenResponse(
        access_token=result.access_token,
        expires_in=result.expires_in,
        user=UserResponse.model_validate(result.user),
    )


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
