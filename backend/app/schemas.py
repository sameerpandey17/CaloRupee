"""
Pydantic Schemas for Request/Response Validation
"""
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict
from datetime import datetime, date


# Default ingredients
DEFAULT_INGREDIENTS = ["onion", "tomato", "potato", "garlic", "rice", "wheat flour", "moong dal", "eggs", "milk", "apples"]


class NutritionGoals(BaseModel):
    """Nutrition goals schema"""
    calories: int = Field(..., ge=800, le=5000, description="Target daily calories")
    protein: int = Field(..., ge=20, le=300, description="Target protein in grams")
    carbs: int = Field(..., ge=50, le=800, description="Target carbs in grams")
    fat: Optional[int] = Field(default=None, ge=0, le=300, description="Target fat in grams")
    fiber: Optional[int] = Field(default=None, ge=0, le=100, description="Target fiber in grams")
    omega3: Optional[int] = Field(default=None, ge=0, le=10, description="Target omega-3 in grams")


class MealPlanRequest(BaseModel):
    """User input for meal plan generation"""
    ingredients: List[str] = Field(default=DEFAULT_INGREDIENTS, description="Available ingredients")
    location: str = Field(..., min_length=2, max_length=100, description="User location for pricing")
    budget: Optional[float] = Field(default=None, ge=50, le=10000, description="Daily budget in rupees (₹50–₹10,000)")
    nutrition_goals: NutritionGoals = Field(..., description="Nutrition targets")
    dietary_preference: str = Field(..., pattern="^(veg|non-veg|vegan)$", description="Vegetarian, vegan, or non-veg")
    plan_date: Optional[date] = Field(default_factory=date.today, description="Date for the meal plan")
    will_buy_new: bool = Field(default=False, description="User willing to buy new items")

    @field_validator("ingredients")
    @classmethod
    def validate_ingredients(cls, v: List[str]) -> List[str]:
        if len(v) > 50:
            raise ValueError("Maximum 50 ingredients allowed")
        return [item[:100].strip() for item in v if item.strip()]

    @field_validator("location")
    @classmethod
    def validate_location(cls, v: str) -> str:
        # Strip any HTML/script injection attempts
        import re
        cleaned = re.sub(r"[<>\"';&]", "", v).strip()
        if not cleaned:
            raise ValueError("Location cannot be empty")
        return cleaned



class MealDetails(BaseModel):
    """Details of a single meal"""
    name: str
    meal_type: str  # "breakfast", "lunch", "dinner", "snack"
    ingredients: List[str]
    nutrition: Dict[str, int]  # calories, protein, carbs, fat, fiber, omega3
    estimated_cost: float
    preparation_time: Optional[int] = None  # in minutes
    description: Optional[str] = None


class MealPlanResponse(BaseModel):
    """Generated meal plan response"""
    id: Optional[int] = None
    plan_date: Optional[date] = None
    meals: List[MealDetails]
    total_cost: float
    total_nutrition: Dict[str, int]
    dietary_preference: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SavedMealPlan(BaseModel):
    """Saved meal plan with session info"""
    id: int
    plan_date: date
    session_id: Optional[str] = None
    meals: List[MealDetails]
    total_cost: float
    total_nutrition: Dict[str, int]
    dietary_preference: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class MealPlanHistory(BaseModel):
    """Summary of meal plan for history view"""
    id: int
    plan_date: date
    total_cost: float
    dietary_preference: str
    meal_count: int
    total_calories: int
    created_at: datetime

    class Config:
        from_attributes = True


class EditMealRequest(BaseModel):
    """Request to edit a meal in the plan"""
    meal_id: int
    new_ingredients: Optional[List[str]] = None
    new_name: Optional[str] = None

