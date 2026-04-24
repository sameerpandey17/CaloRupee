"""
API Routes for MealMind
Security: Rate limiting per endpoint, auth enforcement
"""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from typing import List
from slowapi import Limiter
from slowapi.util import get_remote_address

from ..database import get_db
from ..schemas import MealPlanRequest, MealPlanResponse, SavedMealPlan, MealPlanHistory, DEFAULT_INGREDIENTS
from ..models import MealPlan
from ..services.ai_service import generate_meal_plan, estimate_nutrition
from ..auth import get_current_user, get_optional_user, AuthenticatedUser

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/api", tags=["meals"])


# ── Meal Plan Generation (expensive — strict rate limit) ───────────────────────
@router.post("/generate-meal-plan", response_model=MealPlanResponse)
@limiter.limit("3/minute")        # Max 3 AI calls/min per IP
@limiter.limit("20/day")           # Max 20 AI calls/day per IP
async def generate_meal_plan_endpoint(
    request: Request,
    body: MealPlanRequest,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MealPlanResponse:
    """
    Generate a new meal plan based on user inputs.
    Requires authentication. Limited to 3 requests/minute, 20/day.
    """
    try:
        meal_plan = await generate_meal_plan(body)

        # Convert MealDetails objects to dictionaries for JSON storage
        meals_data = [meal.model_dump() for meal in meal_plan.meals]

        # Save to database — associate with authenticated user
        db_meal_plan = MealPlan(
            plan_date=body.plan_date,
            meals=meals_data,
            total_cost=meal_plan.total_cost,
            total_nutrition=meal_plan.total_nutrition,
            dietary_preference=body.dietary_preference,
            session_id=current_user.user_id,   # store Supabase user_id
        )
        db.add(db_meal_plan)
        db.commit()
        db.refresh(db_meal_plan)

        meal_plan.id = db_meal_plan.id
        meal_plan.plan_date = db_meal_plan.plan_date
        meal_plan.created_at = db_meal_plan.created_at

        return meal_plan
    except HTTPException:
        raise
    except ValueError as e:
        # User-friendly AI errors (propagated from ai_service.py)
        msg = str(e)
        if "auth" in msg.lower() or "api key" in msg.lower() or "invalid" in msg.lower():
            detail = "AI service authentication error. The API key may be invalid or expired. Please contact support."
        elif "rate" in msg.lower() or "limit" in msg.lower() or "quota" in msg.lower():
            detail = "AI service is busy right now (rate limit reached). Please wait a minute and try again."
        elif "timeout" in msg.lower() or "network" in msg.lower() or "connect" in msg.lower():
            detail = "Could not reach the AI service. Please check your internet connection and try again."
        elif "json" in msg.lower() or "parse" in msg.lower():
            detail = "The AI returned an unexpected response. Please try again — this is usually a one-time issue."
        else:
            detail = f"Could not generate meal plan: {msg}"
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=detail)
    except Exception as e:
        print(f"[routes] Unexpected error in generate_meal_plan: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Something went wrong on our end. Please try again in a moment."
        )


# ── Meal Plan History ──────────────────────────────────────────────────────────
@router.get("/meal-plans", response_model=List[SavedMealPlan])
@limiter.limit("30/minute")
async def get_meal_plans(
    request: Request,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Get all saved meal plans for the authenticated user."""
    meal_plans = (
        db.query(MealPlan)
        .filter(MealPlan.session_id == current_user.user_id)
        .order_by(MealPlan.plan_date.desc(), MealPlan.created_at.desc())
        .all()
    )
    return meal_plans


@router.get("/meal-plans/history", response_model=List[MealPlanHistory])
@limiter.limit("30/minute")
async def get_meal_plans_history(
    request: Request,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Get meal plan history summary for the authenticated user."""
    meal_plans = (
        db.query(MealPlan)
        .filter(MealPlan.session_id == current_user.user_id)
        .order_by(MealPlan.plan_date.desc(), MealPlan.created_at.desc())
        .all()
    )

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
@limiter.limit("30/minute")
async def get_meal_plan(
    request: Request,
    meal_plan_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Get a specific meal plan by ID (must belong to authenticated user)."""
    meal_plan = (
        db.query(MealPlan)
        .filter(MealPlan.id == meal_plan_id, MealPlan.session_id == current_user.user_id)
        .first()
    )

    if not meal_plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meal plan not found"
        )

    return meal_plan


@router.delete("/meal-plans/{meal_plan_id}")
@limiter.limit("10/minute")
async def delete_meal_plan(
    request: Request,
    meal_plan_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Delete a meal plan (must belong to authenticated user)."""
    meal_plan = (
        db.query(MealPlan)
        .filter(MealPlan.id == meal_plan_id, MealPlan.session_id == current_user.user_id)
        .first()
    )

    if not meal_plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meal plan not found"
        )

    db.delete(meal_plan)
    db.commit()

    return {"message": "Meal plan deleted successfully", "plan_id": meal_plan_id}


# ── Public endpoints (no auth required) ───────────────────────────────────────
@router.get("/health")
@limiter.limit("60/minute")
async def health_check(request: Request):
    """Health check endpoint"""
    return {"status": "ok", "message": "CaloRupee backend is running"}


@router.get("/defaults")
@limiter.limit("30/minute")
async def get_defaults(request: Request):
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
        "dietary_preferences": ["veg", "non-veg", "vegan"]
    }


# ── AI Nutrition Lookup (public — no auth, rate limited) ──────────────────────
from pydantic import BaseModel

class NutritionQuery(BaseModel):
    food_query: str


@router.post("/nutrition")
@limiter.limit("20/minute")
async def nutrition_lookup(request: Request, body: NutritionQuery):
    """
    Estimate nutrition for any food description using AI.
    Examples: 'lays chips 40g', 'banana 1 medium', 'dal chawal 1 plate'.
    No authentication required.
    """
    query = body.food_query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="food_query cannot be empty")
    if len(query) > 200:
        raise HTTPException(status_code=400, detail="food_query too long (max 200 chars)")

    try:
        result = await estimate_nutrition(query)
        return {"status": "ok", "source": "ai", **result}
    except ValueError as e:
        raise HTTPException(status_code=503, detail=f"AI nutrition lookup failed: {e}")
    except Exception as e:
        print(f"[nutrition] Unexpected error: {e}")
        raise HTTPException(status_code=500, detail="Could not estimate nutrition. Please try again.")
