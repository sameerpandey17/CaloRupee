"""
SQLAlchemy Database Models
"""
from sqlalchemy import Column, Integer, String, Float, JSON, DateTime, Text, Date
from datetime import datetime, date
from .database import Base


class MealPlan(Base):
    """Meal plan model"""
    __tablename__ = "meal_plans"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(255), index=True, nullable=True)
    plan_date = Column(Date, index=True, default=date.today)  # Date for the meal plan
    meals = Column(JSON, nullable=False)  # Stores list of meal details in table format
    total_cost = Column(Float, nullable=False)
    total_nutrition = Column(JSON, nullable=False)  # calories, protein, carbs, omega3, etc
    dietary_preference = Column(String(50), nullable=False)  # veg or non-veg
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<MealPlan(id={self.id}, plan_date={self.plan_date}, diet={self.dietary_preference})>"


class UserSession(Base):
    """User session model"""
    __tablename__ = "user_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(255), unique=True, index=True, nullable=False)
    preferences = Column(JSON, nullable=True)  # Stores user preferences like default ingredients
    recent_plans = Column(JSON, nullable=True)  # Stores recent meal plan IDs with dates
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<UserSession(id={self.id}, session_id={self.session_id})>"


class Meal(Base):
    """Individual meal model for detailed tracking"""
    __tablename__ = "meals"
    
    id = Column(Integer, primary_key=True, index=True)
    meal_plan_id = Column(Integer, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    meal_type = Column(String(50), nullable=False)  # breakfast, lunch, dinner, snack
    ingredients = Column(JSON, nullable=False)
    nutrition = Column(JSON, nullable=False)  # calories, protein, carbs, omega3, etc
    estimated_cost = Column(Float, nullable=False)
    description = Column(Text, nullable=True)
    preparation_time = Column(Integer, nullable=True)  # in minutes
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<Meal(id={self.id}, name={self.name}, meal_type={self.meal_type})>"
