"""
Application Configuration
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings from environment variables"""

    # Database
    database_url: str = "sqlite:///./mealmind.db"

    # AI API Keys
    gemini_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None

    # Supabase
    supabase_url: Optional[str] = None
    supabase_anon_key: Optional[str] = None
    supabase_service_role_key: Optional[str] = None
    supabase_jwt_secret: Optional[str] = None   # Dashboard → Settings → API → JWT Secret

    # App Settings
    debug: bool = True
    app_name: str = "NutriMind"
    app_version: str = "1.0.0"

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"   # Silently ignore any extra env vars not declared here


settings = Settings()
