import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models.entities import Campus, PasswordResetToken, User
from app.models.enums import AccountStatus, EntityStatus, UserRole
from app.schemas.common import (
    AuthTokenResponse,
    CampusOut,
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
)
from app.services.audit import record_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/campuses", response_model=list[CampusOut])
def list_active_campuses(db: Session = Depends(get_db)):
    return db.query(Campus).filter(Campus.status == EntityStatus.ACTIVE).order_by(Campus.name).all()


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_student(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    phone = payload.phone.strip()

    existing = db.query(User).filter(or_(User.email == email, User.phone == phone)).first()
    if existing:
        if existing.email == email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number already exists.",
        )

    campus = (
        db.query(Campus)
        .filter(Campus.id == payload.campus_id, Campus.status == EntityStatus.ACTIVE)
        .first()
    )
    if not campus:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Selected campus is not available.")

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        phone=phone,
        password_hash=hash_password(payload.password),
        role=UserRole.STUDENT,
        campus_id=campus.id,
        department=payload.department.strip(),
        level=payload.level.strip(),
        acquisition_source=payload.acquisition_source,
        account_status=AccountStatus.ACTIVE,
    )
    db.add(user)
    db.flush()

    record_audit(
        db,
        actor_id=user.id,
        action="STUDENT_REGISTERED",
        entity_type="User",
        entity_id=user.id,
        new_values={"email": user.email, "campus_id": user.campus_id},
    )
    db.commit()
    db.refresh(user)

    access_token = create_access_token(str(user.id), user.role.value)
    refresh_token = create_refresh_token(str(user.id), user.role.value)
    return AuthTokenResponse(access_token=access_token, refresh_token=refresh_token, user=user)


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    identifier = payload.identifier.strip()
    user = (
        db.query(User)
        .filter(or_(User.email == identifier.lower(), User.phone == identifier))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/phone or password.",
        )
    if user.account_status != AccountStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is currently inactive. Please contact support.",
        )

    access_token = create_access_token(str(user.id), user.role.value)
    refresh_token = create_refresh_token(str(user.id), user.role.value)
    return AuthTokenResponse(access_token=access_token, refresh_token=refresh_token, user=user)


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_tokens(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    data = decode_token(payload.refresh_token)
    if not data or data.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token.")
    user = db.query(User).filter(User.id == int(data["sub"])).first()
    if not user or user.account_status != AccountStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account unavailable.")

    return AuthTokenResponse(
        access_token=create_access_token(str(user.id), user.role.value),
        refresh_token=create_refresh_token(str(user.id), user.role.value),
        user=user,
    )


@router.post("/logout")
def logout():
    # Stateless JWT logout; client clears tokens.
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserOut)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.phone and payload.phone != current_user.phone:
        exists = db.query(User).filter(User.phone == payload.phone, User.id != current_user.id).first()
        if exists:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Phone number already in use.")
        current_user.phone = payload.phone

    if payload.campus_id is not None:
        campus = db.query(Campus).filter(Campus.id == payload.campus_id).first()
        if not campus:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Campus not found.")
        current_user.campus_id = campus.id

    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.department is not None:
        current_user.department = payload.department.strip()
    if payload.level is not None:
        current_user.level = payload.level.strip()

    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if user:
        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        reset = PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        db.add(reset)
        db.commit()
        # In production, deliver raw_token via email provider (never return in prod responses).
    return {
        "message": (
            "If an account exists for that email, password reset instructions have been prepared. "
            "Contact SlashIt support if email delivery is not yet configured for this pilot."
        )
    }


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    record = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == token_hash, PasswordResetToken.used_at.is_(None))
        .first()
    )
    if not record or record.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token.")

    user = db.query(User).filter(User.id == record.user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found.")

    user.password_hash = hash_password(payload.new_password)
    record.used_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Password reset successfully."}
