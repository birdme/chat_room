"""
认证 API 路由
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.user import (
    UserCreate, UserLogin, UserResponse, TokenResponse, UserUpdate,
)
from app.services.auth_service import AuthService
from app.core.security import get_current_active_user
from app.models.user import User

router = APIRouter(prefix="/api/auth", tags=["认证"])


def _raise_auth_failure(result) -> None:
    if not result.success:
        status_code = 401 if getattr(result, "error_code", "") == "AUTH_002" else 400
        raise HTTPException(status_code=status_code, detail=result.message)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, db: Session = Depends(get_db)):
    result = AuthService.register(db, data)
    _raise_auth_failure(result)
    return TokenResponse(
        access_token=result.access_token,
        expires_in=result.expires_in,
        user=UserResponse.model_validate(result.user),
    )


@router.post("/login", response_model=TokenResponse)
def login(data: UserLogin, db: Session = Depends(get_db)):
    result = AuthService.login(db, data)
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
