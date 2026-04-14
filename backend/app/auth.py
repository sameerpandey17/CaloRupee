"""
NutriMind — Backend Auth Middleware
Verifies Supabase JWT tokens using PyJWT + Supabase JWT secret.
No supabase Python client needed — avoids dependency conflicts.
"""
import os
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedUser:
    def __init__(self, user_id: str, email: str):
        self.user_id = user_id
        self.email = email


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> AuthenticatedUser:
    """
    Verify a Supabase JWT access token using the project JWT secret.
    Set SUPABASE_JWT_SECRET in your Railway env vars.
    (Found in Supabase Dashboard → Settings → API → JWT Secret)
    Raises 401 if token is missing or invalid.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    jwt_secret = os.environ.get("SUPABASE_JWT_SECRET")

    # Dev bypass: if JWT secret not set, allow dev-user through
    if not jwt_secret:
        import warnings
        warnings.warn(
            "SUPABASE_JWT_SECRET not set — skipping token verification (DEV mode). "
            "Set this in Railway env vars for production."
        )
        return AuthenticatedUser(user_id="dev-user", email="dev@local.com")

    try:
        payload = jwt.decode(
            token,
            jwt_secret,
            algorithms=["HS256"],
            options={"verify_aud": False},  # Supabase doesn't always set aud
        )
        user_id = payload.get("sub")
        email = payload.get("email", "")

        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token: missing user ID.")

        return AuthenticatedUser(user_id=user_id, email=email)

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again.",
        )
    except jwt.InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid credentials: {str(e)}",
        )


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    """Returns AuthenticatedUser or None — for guest-friendly endpoints."""
    if not credentials:
        return None
    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None
