from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.core.auth import get_current_user
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import create_access_token, verify_password
from app.database.session import get_db
from app.models import Faculty, User
from app.schemas.auth import LoginRequest, TokenResponse, UserRead
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _serialize_user(user: User) -> UserRead:
    return UserRead(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,  # type: ignore[arg-type]
        faculty_id=user.faculty_id,
        faculty_name=user.faculty.name if user.faculty else None,
        department_name=(
            user.faculty.department.name
            if user.faculty and user.faculty.department
            else None
        ),
        is_active=user.is_active,
        last_login_at=user.last_login_at,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate an administrator or faculty user and issue a signed Bearer token."""
    email = payload.email.strip().lower()
    user = (
        db.query(User)
        .options(joinedload(User.faculty).joinedload(Faculty.department))
        .filter(User.email == email)
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password.")
    if not user.is_active:
        raise UnauthorizedError("This account has been deactivated. Contact an administrator.")

    if payload.expected_role and user.role != payload.expected_role:
        raise ForbiddenError(
            f"This login portal is for {payload.expected_role} accounts only."
        )

    if user.role == "faculty":
        if not user.faculty_id or not user.faculty:
            raise ForbiddenError("Faculty user is not linked to an active faculty profile.")
        if user.faculty.status != "active":
            raise UnauthorizedError("This faculty profile is inactive. Contact an administrator.")

    user.last_login_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        entity_type="auth",
        entity_id=user.id,
        action="login",
        actor=user.email,
        summary=f"{user.role.capitalize()} login: {user.email}",
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(
        user_id=user.id,
        role=user.role,
        email=user.email,
        faculty_id=user.faculty_id,
    )
    return TokenResponse(access_token=token, user=_serialize_user(user))


@router.get("/me", response_model=UserRead)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserRead:
    """Return the currently authenticated user profile."""
    user = (
        db.query(User)
        .options(joinedload(User.faculty).joinedload(Faculty.department))
        .filter(User.id == current_user.id)
        .first()
    )
    return _serialize_user(user or current_user)


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Record user logout event for audit visibility."""
    record_audit_log(
        db,
        entity_type="auth",
        entity_id=current_user.id,
        action="logout",
        actor=current_user.email,
        summary=f"User logged out: {current_user.email}",
    )
    db.commit()
    return {"logged_out": True}
