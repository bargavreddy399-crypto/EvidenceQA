"""Authentication, profile management, and password routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import User, UserSetting
from ..schemas import (
    AuthTokenResponse,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from ..security import create_access_token, hash_password, verify_password
from ..services.activity import log_activity

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        institution=payload.institution.strip(),
        bio=payload.bio.strip(),
        role="student",
    )
    db.add(user)
    db.flush()

    # Initialize default lightweight settings (no external data sharing by default)
    user_settings = UserSetting(user_id=user.id, operating_mode="lightweight", cloud_ai_consent=False)
    db.add(user_settings)
    db.commit()
    db.refresh(user)

    log_activity(db, user.id, "auth_register", f"Account created for {user.email}")
    token = create_access_token(user.id, {"email": user.email})
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=AuthTokenResponse)
def login_user(payload: UserLoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is currently deactivated.",
        )

    log_activity(db, user.id, "auth_login", "User signed in")
    token = create_access_token(user.id, {"email": user.email})
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/logout")
def logout_user(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    log_activity(db, current_user.id, "auth_logout", "User signed out")
    return {"message": "Logged out successfully. Please clear your client token."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.put("/profile", response_model=UserResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.full_name = payload.full_name.strip()
    current_user.institution = payload.institution.strip()
    current_user.bio = payload.bio.strip()
    db.commit()
    db.refresh(current_user)
    log_activity(db, current_user.id, "profile_update", "Updated user profile details")
    return UserResponse.model_validate(current_user)


@router.put("/password")
def change_password(
    payload: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password.",
        )
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    log_activity(db, current_user.id, "password_change", "Changed account password")
    return {"message": "Password updated successfully."}
