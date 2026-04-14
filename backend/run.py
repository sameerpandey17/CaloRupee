"""
Entry point to run MealMind Backend
"""
import uvicorn
from app.config import settings

if __name__ == "__main__":
    print(f"🚀 Starting {settings.app_name} Backend...")
    print(f"📍 Server will run at http://127.0.0.1:8000")
    print(f"📚 API Documentation at http://127.0.0.1:8000/docs")
    
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=settings.debug,
        log_level="info"
    )
