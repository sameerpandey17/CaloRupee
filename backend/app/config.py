"""
Application Configuration
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings from environment variables"""
    
    # Database
    database_url: str = "sqlite:///./mealmind.db"
    
    # API Keys
    gemini_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None
    
    # App Settings
    debug: bool = True
    app_name: str = "NutriMind"
    app_version: str = "1.0.0"
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
