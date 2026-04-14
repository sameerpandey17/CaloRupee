"""
Calculator API Route  –  POST /api/calculator/requirements
"""
from fastapi import APIRouter
from pydantic import BaseModel, Field
from typing import Literal, Optional

from ..services.calculator_service import full_calculate

router = APIRouter(prefix="/api/calculator", tags=["calculator"])


class CalculatorRequest(BaseModel):
    age: int = Field(..., ge=10, le=100)
    gender: Literal["male", "female", "other"]
    height_cm: float = Field(..., ge=50, le=300)
    weight_kg: float = Field(..., ge=20, le=500)
    activity_level: Literal[
        "sedentary", "lightly_active", "moderately_active", "very_active", "extremely_active"
    ]
    fitness_goal: Literal["weight_loss", "maintenance", "muscle_gain"]


@router.post("/requirements")
async def calculate_requirements(req: CalculatorRequest):
    """
    Calculate BMR, TDEE, and daily macro targets.
    Uses Mifflin-St Jeor equation.
    """
    result = full_calculate(
        age=req.age,
        gender=req.gender,
        height_cm=req.height_cm,
        weight_kg=req.weight_kg,
        activity_level=req.activity_level,
        fitness_goal=req.fitness_goal,
    )
    return result


@router.get("/requirements/{age}/{gender}/{height_cm}/{weight_kg}/{activity_level}/{fitness_goal}")
async def calculate_requirements_get(
    age: int,
    gender: str,
    height_cm: float,
    weight_kg: float,
    activity_level: str,
    fitness_goal: str,
):
    """Quick GET calculation (no DB storage)."""
    result = full_calculate(
        age=age,
        gender=gender,
        height_cm=height_cm,
        weight_kg=weight_kg,
        activity_level=activity_level,
        fitness_goal=fitness_goal,
    )
    return result
