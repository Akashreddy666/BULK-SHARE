from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Optional
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.models.user import User, UserRole

# HTTP Bearer scheme
security_scheme = HTTPBearer(auto_error=False)


def create_demo_token(
    user_id: str,
    email: str,
    role: str,
    supabase_uid: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a signed JWT token for demo/evaluation purposes."""
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(hours=24))
    payload = {
        "sub": supabase_uid,
        "user_id": user_id,
        "email": email,
        "role": role,
        "iss": "bulk-share-demo",
        "aud": "bulk-share-demo",
        "exp": expire,
    }
    return jwt.encode(payload, settings.DEMO_JWT_SECRET, algorithm="HS256")


@lru_cache(maxsize=8)
def _supabase_jwks_client(url: str) -> jwt.PyJWKClient:
    # The URL is derived from trusted server configuration, never the JWT header.
    jwks_url = f"{url.rstrip('/')}/auth/v1/.well-known/jwks.json"
    return jwt.PyJWKClient(jwks_url, cache_jwk_set=True, lifespan=300, timeout=5)


def decode_token_payload(token: str) -> dict:
    """Verify signature, issuer, audience, expiration and subject for every token."""
    try:
        header = jwt.get_unverified_header(token)
        algorithm = header.get("alg")
    except jwt.PyJWTError:
        algorithm = None

    required = {"require": ["sub", "exp", "aud", "iss"]}
    supabase_url = settings.SUPABASE_URL.strip().rstrip("/")
    if supabase_url and algorithm in {"HS256", "RS256", "ES256"}:
        issuer = f"{supabase_url}/auth/v1"
        try:
            if algorithm == "HS256" and settings.SUPABASE_JWT_SECRET:
                return jwt.decode(
                    token,
                    settings.SUPABASE_JWT_SECRET,
                    algorithms=["HS256"],
                    audience="authenticated",
                    issuer=issuer,
                    options=required,
                )
            if algorithm in {"RS256", "ES256"}:
                # Fail closed if a key ID is absent or not present in our project's JWKS.
                if not header.get("kid"):
                    raise jwt.InvalidTokenError("Missing signing key identifier")
                key = _supabase_jwks_client(supabase_url).get_signing_key_from_jwt(token).key
                return jwt.decode(
                    token,
                    key,
                    algorithms=[algorithm],
                    audience="authenticated",
                    issuer=issuer,
                    options=required,
                )
        except (jwt.PyJWTError, OSError, ValueError):
            pass

    if settings.DEMO_MODE and algorithm == "HS256":
        try:
            return jwt.decode(
                token,
                settings.DEMO_JWT_SECRET,
                algorithms=["HS256"],
                issuer="bulk-share-demo",
                audience="bulk-share-demo",
                options=required,
            )
        except jwt.PyJWTError:
            pass

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Dependency that extracts and validates the Bearer token and returns the current User.
    If the user authenticated via Supabase for the first time, auto-provisions a local profile.
    """
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_token_payload(credentials.credentials)
    supabase_uid: str = payload.get("sub")
    email: Optional[str] = payload.get("email")

    if not supabase_uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload: missing subject identifier",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Query local user by supabase_uid
    stmt = (
        select(User)
        .where(User.supabase_uid == supabase_uid)
        .options(joinedload(User.neighborhood))
    )
    user = db.execute(stmt).scalar_one_or_none()

    if not user:
        # If user does not exist yet (e.g. freshly registered on Supabase), auto-provision
        if not email:
            email = f"user_{supabase_uid[:8]}@example.com"
        
        metadata = payload.get("user_metadata") or {}
        full_name = payload.get("name") or metadata.get("full_name") or email.split("@")[0].title()
        # Supabase uses "authenticated" as its top-level API role. Account
        # preferences can select a household or supplier role during signup.
        role = metadata.get("role", payload.get("role"))
        if role not in (UserRole.CUSTOMER.value, UserRole.SUPPLIER.value):
            role = UserRole.CUSTOMER.value

        user = User(
            supabase_uid=supabase_uid,
            email=email,
            full_name=full_name,
            role=role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated",
        )

    return user


def require_role(*allowed_roles: UserRole):
    """Factory dependency for role-based access control."""
    allowed_values = {r.value if isinstance(r, UserRole) else r for r in allowed_roles}

    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: requires one of {list(allowed_values)} roles",
            )
        return current_user

    return role_checker
