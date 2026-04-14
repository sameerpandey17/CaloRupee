"""
Calorie & Protein Calculator Service (Mifflin-St Jeor equation)
"""
from datetime import datetime
from typing import Optional


ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,
    "lightly_active": 1.375,
    "moderately_active": 1.55,
    "very_active": 1.725,
    "extremely_active": 1.9,
}


def calculate_bmr(age: int, gender: str, height_cm: float, weight_kg: float) -> float:
    """Mifflin-St Jeor BMR equation."""
    base = (10 * weight_kg) + (6.25 * height_cm) - (5 * age)
    if gender.lower() == "female":
        return base - 161
    return base + 5  # male / other


def calculate_tdee(bmr: float, activity_level: str) -> float:
    """Apply activity multiplier to get TDEE."""
    multiplier = ACTIVITY_MULTIPLIERS.get(activity_level, 1.55)
    return round(bmr * multiplier, 1)


def calculate_macros(tdee: float, fitness_goal: str, weight_kg: float) -> dict:
    """
    Calculate adjusted calories and macros based on fitness goal.

    Weight loss  → 20% deficit
    Muscle gain  → 10% surplus
    Maintenance  → no adjustment
    """
    if fitness_goal == "weight_loss":
        target_calories = round(tdee * 0.80, 1)
        protein_per_kg = 2.0    # higher to preserve muscle
    elif fitness_goal == "muscle_gain":
        target_calories = round(tdee * 1.10, 1)
        protein_per_kg = 2.2    # higher for muscle synthesis
    else:  # maintenance
        target_calories = tdee
        protein_per_kg = 1.6

    protein_g = round(weight_kg * protein_per_kg, 1)
    protein_cals = protein_g * 4

    remaining_cals = target_calories - protein_cals
    carbs_cals = remaining_cals * 0.55
    fat_cals = remaining_cals * 0.45

    carbs_g = round(carbs_cals / 4, 1)
    fat_g = round(fat_cals / 9, 1)

    return {
        "recommended_calories": target_calories,
        "protein_grams": protein_g,
        "carbs_grams": max(carbs_g, 50),
        "fat_grams": max(fat_g, 20),
    }


def full_calculate(
    age: int,
    gender: str,
    height_cm: float,
    weight_kg: float,
    activity_level: str,
    fitness_goal: str,
) -> dict:
    bmr = calculate_bmr(age, gender, height_cm, weight_kg)
    tdee = calculate_tdee(bmr, activity_level)
    macros = calculate_macros(tdee, fitness_goal, weight_kg)
    activity_expenditure = round(tdee - bmr, 1)

    return {
        "bmr": round(bmr, 1),
        "tdee": tdee,
        "activity_expenditure": activity_expenditure,
        "recommended_calories": macros["recommended_calories"],
        "protein_grams": macros["protein_grams"],
        "carbs_grams": macros["carbs_grams"],
        "fat_grams": macros["fat_grams"],
        "calculation_method": "Mifflin-St Jeor",
        "fitness_goal": fitness_goal,
        "timestamp": datetime.utcnow().isoformat(),
    }
