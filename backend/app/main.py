"""
NutriMind FastAPI Application
Security: Rate limiting, CORS lockdown, security headers
"""
import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from starlette.middleware.base import BaseHTTPMiddleware
from .database import init_db
from .api.routes import router as api_router
from .api.calculator import router as calculator_router
from .config import settings

# ── Rate Limiter ──────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])

# ── Security Headers Middleware ────────────────────────────────────────────────
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        if not settings.debug:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


# ── Initialize FastAPI app ─────────────────────────────────────────────────────
app = FastAPI(
    title=settings.app_name,
    description="AI-Powered Meal Planner & Nutrition Calculator API",
    version=settings.app_version,
    # Hide docs in production
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
)

# ── Attach limiter to app state ────────────────────────────────────────────────
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ── Security headers ───────────────────────────────────────────────────────────
app.add_middleware(SecurityHeadersMiddleware)

# ── CORS ───────────────────────────────────────────────────────────────────────
# In dev: allow localhost. In prod: only your Vercel domain.
ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
    "http://127.0.0.1:3000",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    "https://nutri-mind-pi.vercel.app",
    "https://nutrimind-production-467f.up.railway.app", # Allow self-reference
]

# Add production Vercel URL from env var (set this in Railway)
vercel_url = os.environ.get("VERCEL_URL")
if vercel_url:
    # Handle both raw domain and https:// prefixed
    clean_url = vercel_url if vercel_url.startswith("http") else f"https://{vercel_url}"
    if clean_url not in ALLOWED_ORIGINS:
        ALLOWED_ORIGINS.append(clean_url)

frontend_url = os.environ.get("FRONTEND_URL")
if frontend_url:
    if frontend_url not in ALLOWED_ORIGINS:
        ALLOWED_ORIGINS.append(frontend_url)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS, # NEVER use ["*"] with allow_credentials=True
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routes ─────────────────────────────────────────────────────────────────────
app.include_router(api_router)
app.include_router(calculator_router)


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    try:
        init_db()
        print("✓ Database initialized")
    except Exception as e:
        print(f"⚠️ Database init failed (check DATABASE_URL): {e}")
    print(f"✓ Debug mode: {settings.debug}")
    print(f"✓ Allowed origins: {ALLOWED_ORIGINS if not settings.debug else ['*']}")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": f"Welcome to {settings.app_name}",
        "version": settings.app_version,
    }


@app.get("/health")
async def health_check():
    """Health check endpoint — used by Railway"""
    return {"status": "healthy", "app": settings.app_name}
