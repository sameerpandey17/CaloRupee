"""
JWT Auth Middleware for NutriMind
Verifies Supabase-issued JWTs on every protected route.
"""
import os
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt  # PyJWT

bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedUser:
    def __init__(self, user_id: str, email: str):
        self.user_id = user_id
        self.email = email


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> AuthenticatedUser:
    """
    Extract and verify the Supabase JWT from the Authorization header.
    Raises 401 if token is missing or invalid.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    jwt_secret = os.getenv("SUPABASE_JWT_SECRET")

    if not jwt_secret:
        # Dev fallback: skip signature verification in local dev
        # NEVER do this in production — set SUPABASE_JWT_SECRET in Railway env vars
        import warnings
        warnings.warn("SUPABASE_JWT_SECRET not set — skipping JWT verification (DEV ONLY)")
        try:
            payload = jwt.decode(token, options={"verify_signature": False})
            return AuthenticatedUser(
                user_id=payload.get("sub", "dev-user"),
                email=payload.get("email", "dev@local"),
            )
        except Exception:
            raise HTTPException(status_code=401, detail="Invalid token")

    try:
        payload = jwt.decode(
            token,
            jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
        return AuthenticatedUser(
            user_id=payload["sub"],
            email=payload.get("email", ""),
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired. Please log in again.")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {str(e)}")


# Convenience alias for optional auth (routes that work for both guests + logged-in)
async def get_optional_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    """Returns AuthenticatedUser or None (for guest-friendly endpoints)."""
    if not credentials:
        return None
    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None
