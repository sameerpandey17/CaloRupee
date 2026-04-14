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
    raw_secret = os.environ.get("SUPABASE_JWT_SECRET", "").strip()
    
    # Self-healing: remove any leading/trailing quotes user might have pasted
    jwt_secret = raw_secret.strip('"').strip("'")

    if not jwt_secret:
        import warnings
        warnings.warn("SUPABASE_JWT_SECRET empty — skipping verification (DEV).")
        return AuthenticatedUser(user_id="dev-user", email="dev@local.com")

    try:
        # Check token header to provide better debug info if it fails
        unverified_header = jwt.get_unverified_header(token)
        token_alg = unverified_header.get("alg")
        
        allowed_algs = ["HS256", "HS384", "HS512"]
        if token_alg not in allowed_algs:
            raise HTTPException(
                status_code=401, 
                detail=f"Unsupported algorithm: Token uses {token_alg}, but backend only allows HS256/384/512."
            )

        payload = jwt.decode(
            token,
            jwt_secret,
            algorithms=[token_alg],
            options={"verify_aud": False},
        )
        user_id = payload.get("sub")
        email = payload.get("email", "")

        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token: missing user ID.")

        return AuthenticatedUser(user_id=user_id, email=email)

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Session expired. Please log in again.")
    except jwt.InvalidAlgorithmError:
        raise HTTPException(
            status_code=401, 
            detail=f"Security mismatch: Token uses {token_alg}, but backend only allows HS256/384/512. Check your JWT Secret."
        )
    except (jwt.InvalidTokenError, ValueError) as e:
        raise HTTPException(
            status_code=401,
            detail=f"Invalid credentials: {str(e)} (Hint: Check if your Railway JWT Secret matches Supabase Secret)",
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
