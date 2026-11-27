import uuid

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User

DEFAULT_DEV_USER_EMAIL = "dev@rutekurir.local"
_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
) -> User:
    """Resolve the current user from Bearer JWT or dev X-User-Id header."""
    if credentials is not None:
        try:
            user_uuid = decode_access_token(credentials.credentials)
        except (InvalidTokenError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired access token",
            ) from exc
        user = db.get(User, user_uuid)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
            )
        return user

    if x_user_id is not None and settings.app_env == "development":
        try:
            user_uuid = uuid.UUID(x_user_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid X-User-Id header format",
            ) from exc

        user = db.get(User, user_uuid)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
            )
        return user

    if settings.app_env != "development":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    user = db.scalar(select(User).where(User.email == DEFAULT_DEV_USER_EMAIL))
    if user is None:
        user = User(
            email=DEFAULT_DEV_USER_EMAIL,
            password_hash="dev-placeholder-not-for-auth",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user
