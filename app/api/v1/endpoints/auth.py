from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RoleChecker, get_auth_service, get_current_user
from app.core.config import settings
from app.core.limiter import limiter
from app.core.security import create_access_token, create_refresh_token
from app.models.user import User
from app.schemas.auth_schemas import AssignRoleRequest, LogoutRequest, RefreshRequest, Token
from app.schemas.password_schemas import ChangePasswordRequest, PasswordResetRequest
from app.schemas.user_schemas import UserCreate, UserProfileUpdate, UserResponse
from app.services.auth_service import AuthService
from database.db import get_db


router = APIRouter(prefix="/auth", tags=["Auth"])


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    cookie_options = {
        "httponly": True,
        "secure": settings.is_production,
        "samesite": "lax",
        "path": "/",
    }
    response.set_cookie(
        "access_token",
        access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        **cookie_options,
    )
    response.set_cookie(
        "refresh_token",
        refresh_token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        **cookie_options,
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/")


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def register(
    request: Request,
    user_data: UserCreate,
    auth_service: AuthService = Depends(get_auth_service),
):
    return await auth_service.register_user(user_data)


@router.post("/login", response_model=Token)
@limiter.limit("5/minute")
async def login(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    auth_service: AuthService = Depends(get_auth_service),
):
    user = await auth_service.authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": user.email})
    refresh_token = create_refresh_token(data={"sub": user.email})
    _set_auth_cookies(response, access_token, refresh_token)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


@router.post("/refresh", response_model=Token)
@limiter.limit("30/minute")
async def refresh(
    request: Request,
    response: Response,
    refresh_data: RefreshRequest | None = None,
    auth_service: AuthService = Depends(get_auth_service),
):
    refresh_token = (
        refresh_data.refresh_token if refresh_data else request.cookies.get("refresh_token")
    )
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing",
        )

    tokens = await auth_service.refresh_access_token(refresh_token)
    _set_auth_cookies(response, tokens["access_token"], tokens["refresh_token"])
    return tokens


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    logout_data: LogoutRequest | None = None,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
):
    auth_header = request.headers.get("Authorization", "")
    token = auth_header.replace("Bearer ", "") or request.cookies.get("access_token") or ""
    refresh_token = (logout_data.refresh_token if logout_data else None) or request.cookies.get(
        "refresh_token"
    )
    await auth_service.logout(access_token=token, refresh_token=refresh_token)
    _clear_auth_cookies(response)
    return {"detail": "Logout completed"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_current_user_profile(
    data: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(current_user, key, value)

    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.post("/change-password")
async def change_password(
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
):
    await auth_service.change_password(current_user, data.old_password, data.new_password)
    return {"detail": "Password changed"}


@router.post("/password-reset/request")
@limiter.limit("5/minute")
async def request_password_reset(
    request: Request,
    data: PasswordResetRequest,
):
    return {"detail": "If the account exists, password reset instructions will be sent."}


@router.post("/assign-role", response_model=UserResponse)
async def assign_role(
    data: AssignRoleRequest,
    current_user: User = Depends(RoleChecker(["admin"])),
    auth_service: AuthService = Depends(get_auth_service),
):
    return await auth_service.assign_role(str(data.email).lower(), data.role.lower())
