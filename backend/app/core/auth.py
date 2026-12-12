from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve and validate the authenticated active User from the Bearer JWT."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Authentication token is required.")

    payload = decode_access_token(credentials.credentials)
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise UnauthorizedError("Invalid token subject.") from exc

    user = (
        db.query(User)
        .options(joinedload(User.faculty))
        .filter(User.id == user_id)
        .first()
    )
    if not user or not user.is_active:
        raise UnauthorizedError("User account is inactive or does not exist.")
    if user.role == "faculty":
        if not user.faculty or user.faculty.status != "active":
            raise UnauthorizedError(
                "This faculty profile is inactive. Existing access tokens are no longer valid."
            )
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Enforce administrator role on backend endpoints."""
    if current_user.role != "admin":
        raise ForbiddenError("Administrator privileges are required.")
    return current_user


def require_faculty(current_user: User = Depends(get_current_user)) -> User:
    """Enforce faculty role with a valid, active linked Faculty profile."""
    if current_user.role != "faculty":
        raise ForbiddenError("Faculty portal access requires a faculty account.")
    if not current_user.faculty_id or not current_user.faculty:
        raise ForbiddenError("Faculty account is not linked to an institutional faculty profile.")
    if current_user.faculty.status != "active":
        raise UnauthorizedError("This faculty profile is inactive. Contact an administrator.")
    return current_user
