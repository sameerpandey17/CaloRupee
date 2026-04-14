"""
API Routes for MealMind
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from ..database import get_db
from ..schemas import MealPlanRequest, MealPlanResponse, SavedMealPlan, MealPlanHistory, DEFAULT_INGREDIENTS
from ..models import MealPlan
from ..services.ai_service import generate_meal_plan

router = APIRouter(prefix="/api", tags=["meals"])


@router.post("/generate-meal-plan", response_model=MealPlanResponse)
async def generate_meal_plan_endpoint(
    request: MealPlanRequest,
    db: Session = Depends(get_db)
) -> MealPlanResponse:
    """
    Generate a new meal plan based on user inputs
    
    - **ingredients**: List of available ingredients (optional, has defaults)
    - **location**: User location for pricing
    - **nutrition_goals**: Target nutrition values
    - **dietary_preference**: "veg" or "non-veg"
    - **plan_date**: Date for the meal plan (default today)
    - **will_buy_new**: User willing to buy new items after meal plan
    """
    try:
        meal_plan = await generate_meal_plan(request)
        
        # Convert MealDetails objects to dictionaries for JSON storage
        meals_data = [meal.model_dump() for meal in meal_plan.meals]
        
        # Save to database
        db_meal_plan = MealPlan(
            plan_date=request.plan_date,
            meals=meals_data,
            total_cost=meal_plan.total_cost,
            total_nutrition=meal_plan.total_nutrition,
            dietary_preference=request.dietary_preference
        )
        db.add(db_meal_plan)
        db.commit()
        db.refresh(db_meal_plan)
        
        meal_plan.id = db_meal_plan.id
        meal_plan.plan_date = db_meal_plan.plan_date
        meal_plan.created_at = db_meal_plan.created_at
        
        return meal_plan
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating meal plan: {str(e)}"
        )


@router.get("/meal-plans", response_model=List[SavedMealPlan])
async def get_meal_plans(
    session_id: str = None,
    db: Session = Depends(get_db)
):
    """Get all saved meal plans (optionally filtered by session)"""
    query = db.query(MealPlan)
    
    if session_id:
        query = query.filter(MealPlan.session_id == session_id)
    
    meal_plans = query.order_by(MealPlan.plan_date.desc(), MealPlan.created_at.desc()).all()
    return meal_plans


@router.get("/meal-plans/history", response_model=List[MealPlanHistory])
async def get_meal_plans_history(
    session_id: str = None,
    db: Session = Depends(get_db)
):
    """Get meal plan history with summaries"""
    query = db.query(MealPlan)
    
    if session_id:
        query = query.filter(MealPlan.session_id == session_id)
    
    meal_plans = query.order_by(MealPlan.plan_date.desc(), MealPlan.created_at.desc()).all()
    
    history = []
    for plan in meal_plans:
        meals_list = plan.meals if isinstance(plan.meals, list) else []
        total_calories = plan.total_nutrition.get("calories", 0) if isinstance(plan.total_nutrition, dict) else 0
        
        history.append({
            "id": plan.id,
            "plan_date": plan.plan_date,
            "total_cost": plan.total_cost,
            "dietary_preference": plan.dietary_preference,
            "meal_count": len(meals_list),
            "total_calories": total_calories,
            "created_at": plan.created_at
        })
    
    return history


@router.get("/meal-plans/{meal_plan_id}", response_model=SavedMealPlan)
async def get_meal_plan(meal_plan_id: int, db: Session = Depends(get_db)):
    """Get a specific meal plan by ID"""
    meal_plan = db.query(MealPlan).filter(MealPlan.id == meal_plan_id).first()
    
    if not meal_plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meal plan not found"
        )
    
    return meal_plan


@router.delete("/meal-plans/{meal_plan_id}")
async def delete_meal_plan(meal_plan_id: int, db: Session = Depends(get_db)):
    """Delete a meal plan"""
    meal_plan = db.query(MealPlan).filter(MealPlan.id == meal_plan_id).first()
    
    if not meal_plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meal plan not found"
        )
    
    db.delete(meal_plan)
    db.commit()
    
    return {"message": "Meal plan deleted successfully", "plan_id": meal_plan_id}


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "ok", "message": "MealMind backend is running"}


@router.get("/defaults")
async def get_defaults():
    """Get default ingredients and nutrition goals"""
    
    return {
        "default_ingredients": DEFAULT_INGREDIENTS,
        "sample_nutrition_goals": {
            "calories": 2000,
            "protein": 120,
            "carbs": 250,
            "fat": 65,
            "fiber": 25,
            "omega3": 2
        },
        "locations": ["pune", "mumbai", "delhi", "bangalore", "hyderabad", "other"],
        "dietary_preferences": ["veg", "non-veg"]
    }
