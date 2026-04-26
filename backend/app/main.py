"""
CaloRupee FastAPI Application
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
import re as _re

ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
    "http://127.0.0.1:3000",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    # Vercel deployments (all variants)
    "https://nutri-mind-pi.vercel.app",
    "https://calorupee.vercel.app",
    "https://calorupee.me",
    "https://www.calorupee.me",
    "https://nutrimind-production-467f.up.railway.app",
    "https://nutrimind-production.up.railway.app",
]

# Allow any *.vercel.app subdomain (covers preview deploys)
VERCEL_PATTERN = _re.compile(r"^https://[a-zA-Z0-9\-]+\.vercel\.app$")

def _is_allowed(origin: str) -> bool:
    return origin in ALLOWED_ORIGINS or bool(VERCEL_PATTERN.match(origin))

# Add env-var overrides (set VERCEL_URL / FRONTEND_URL in Railway dashboard)
for _env_key in ("VERCEL_URL", "FRONTEND_URL"):
    _val = os.environ.get(_env_key)
    if _val:
        _clean = _val if _val.startswith("http") else f"https://{_val}"
        if _clean not in ALLOWED_ORIGINS:
            ALLOWED_ORIGINS.append(_clean)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=r"^https://[a-zA-Z0-9\-]+\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Error Handlers (With CORS Support) ───────────────────────────────────────────
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all for internal server errors — ensures CORS headers are present"""
    print(f"🔥 CRITICAL ERROR: {exc}")
    
    # Extract origin from request
    origin = request.headers.get("origin")
    
    # Create response
    response_content = {
        "detail": "Internal Server Error",
        "message": "The backend encountered an unexpected error. Please check Railway logs.",
        "debug_info": str(exc) if settings.debug else "Production Mode"
    }
    
    response = JSONResponse(status_code=500, content=response_content)
    
    # Manually add CORS headers if the origin is trusted
    if origin and _is_allowed(origin):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Methods"] = "*"
        response.headers["Access-Control-Allow-Headers"] = "*"
        
    return response

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handles standard HTTP exceptions with CORS support"""
    origin = request.headers.get("origin")
    response = JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )
    if origin and _is_allowed(origin):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Methods"] = "*"
        response.headers["Access-Control-Allow-Headers"] = "*"
    return response


# ── Routes ─────────────────────────────────────────────────────────────────────
app.include_router(api_router)
app.include_router(calculator_router)


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    print("\n" + "="*50)
    print("🚀 CaloRupee API starting up...")
    print(f"   Port: {os.environ.get('PORT', '8000')}")
    print(f"   Debug: {settings.debug}")
    print("="*50 + "\n")
    try:
        init_db()
        print("✓ Database initialized")
    except Exception as e:
        print(f"⚠️ Database init failed (non-fatal): {e}")
    print("✓ Server ready — healthcheck will pass")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": f"Welcome to {settings.app_name}",
        "version": settings.app_version,
    }


@app.get("/health")
async def health_check():
    """Instant health check — no DB calls, just confirms server is alive."""
    return {"status": "healthy", "app": settings.app_name, "version": settings.app_version}
