"""
security.py — Password hashing (bcrypt), JWT tokens, and REAL backend RBAC.

Interview talking point:
We NEVER rely on hiding buttons in the frontend for privacy. Every protected
endpoint calls `authorize_patient_access(...)` on the backend to check the
JWT identity and explicit flags inside `caregiver_permissions`.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import CaregiverPermission, User

bearer_scheme = HTTPBearer(auto_error=False)


# ---------------------------------------------------------------------------
# Password Hashing (using bcrypt directly — clean on Python 3.14)
# ---------------------------------------------------------------------------
def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


# ---------------------------------------------------------------------------
# JWT Token Creation & Validation
# ---------------------------------------------------------------------------
def create_access_token(user_id: int, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token missing.",
        )

    token = credentials.credentials
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        user_id = int(payload.get("sub"))
    except (jwt.PyJWTError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )
    return user


# ---------------------------------------------------------------------------
# RBAC Helper — Enforces Patient vs. Scoped Caregiver Access
# ---------------------------------------------------------------------------
def authorize_patient_access(
    db: Session,
    current_user: User,
    requested_patient_id: Optional[int] = None,
    required_permission: Optional[str] = None,
) -> tuple[int, Optional[CaregiverPermission]]:
    """
    Returns (target_patient_id, permission_row_or_None).

    Rules:
    1. A patient can ONLY access their own `patient_id`.
    2. A caregiver MUST have an explicit row in `caregiver_permissions` for the
       requested patient (or their linked patient if omitted).
    3. If `required_permission` (e.g. "can_view_labs", "can_view_private_docs")
       is specified, that boolean flag must be True.
    """
    if current_user.role == "patient":
        if requested_patient_id is not None and requested_patient_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients can only access their own records.",
            )
        return current_user.id, None

    # Current user is a caregiver
    query = db.query(CaregiverPermission).filter(
        CaregiverPermission.caregiver_id == current_user.id
    )
    if requested_patient_id is not None:
        query = query.filter(CaregiverPermission.patient_id == requested_patient_id)

    permission = query.first()
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have caregiver access to this patient's records.",
        )

    if required_permission and not getattr(permission, required_permission, False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Patient has not granted '{required_permission}' permission.",
        )

    return permission.patient_id, permission
