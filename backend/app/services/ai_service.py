"""
AI Service for Meal Plan Generation
Budget-Optimization Master Prompt — India low-income nutrition focus
"""
import json
import re
from google import genai
from groq import Groq
from typing import Dict, Any, List
from ..config import settings
from ..schemas import MealPlanRequest, MealPlanResponse, MealDetails


# ──────────────────────────────────────────────────────────────────────────────
# Configure Gemini API
# ──────────────────────────────────────────────────────────────────────────────
# Client initialization will happen per call or lazily to ensure settings are loaded
def _get_gemini_client():
    if not settings.gemini_api_key:
        return None
    return genai.Client(api_key=settings.gemini_api_key)


# ──────────────────────────────────────────────────────────────────────────────
# System Instruction (stays constant — burned into the model context)
# ──────────────────────────────────────────────────────────────────────────────
BUDGET_SYSTEM_PROMPT = """You are an Indian meal plan nutritionist. Output ONLY valid JSON, no markdown.

RULES: 4 meals/day (breakfast 20%, snack 15%, lunch 40%, dinner 25% cal). Use exact grams/ml/count. Spend 95-100% of budget. Hit calorie & protein targets ±5%.

PRICES(₹): Rice/Wheat 20-25/100g, Dals 20-25/100g, Egg ₹5ea, Chicken ₹22/100g, Paneer ₹38/100g, Oil ₹5/10ml, Ghee ₹6/10g, Onion/Potato ₹2/100g, Spinach ₹3/100g, Milk ₹10/100ml, Curd ₹8/100ml, Banana ₹4ea, PeanutButter ₹12/10g.

USER INGREDIENTS: set price_rupees=0 for items user already has.

JSON FORMAT:
{"user_existing_ingredients_used":[{"item":"","quantity_used":0,"unit":"g"}],"meal_plan":[{"meal_name":"","meal_type":"breakfast|snack|lunch|dinner","ingredients":[{"item":"","quantity":0,"unit":"g","price_rupees":0,"calories":0,"protein_g":0}],"instructions":"","estimated_calories":0,"estimated_protein":0,"estimated_cost":0,"prep_time_minutes":0}],"daily_summary":{"total_calories":0,"total_protein":0,"total_cost":0,"notes":""}}"""



# ──────────────────────────────────────────────────────────────────────────────
# Public entry point
# ──────────────────────────────────────────────────────────────────────────────
async def generate_meal_plan(request: MealPlanRequest) -> MealPlanResponse:
    """
    Generate meal plan using Groq (primary) or Gemini (secondary).
    Falls back to a static mock if both APIs fail.
    """
    prompt = _build_user_prompt(request)

    # 1. Try Groq (Llama-3.3-70b)
    if settings.groq_api_key:
        try:
            print("🤖 Calling Groq API...")
            raw = await _call_groq_api(prompt)
            meals = _parse_ai_response(raw, request)
            if meals:
                return _format_meal_plan(meals, request)
        except Exception as e:
            print(f"⚠️ Groq API error: {e}")

    # 2. Try Gemini (Fallback AI)
    if settings.gemini_api_key:
        try:
            print("🤖 Calling Gemini API (Fallback)...")
            raw = await _call_gemini_api(prompt)
            meals = _parse_ai_response(raw, request)
            if meals:
                return _format_meal_plan(meals, request)
        except Exception as e:
            print(f"⚠️ Gemini API error: {e}")

    # 3. If both failed, raise an error instead of using static fallback
    error_msg = "❌ Both Groq and Gemini AI services failed to generate a meal plan. Please check the logs for specific API errors."
    print(error_msg)
    raise ValueError(error_msg)


# ──────────────────────────────────────────────────────────────────────────────
# Prompt builder
# ──────────────────────────────────────────────────────────────────────────────
def _build_user_prompt(request: MealPlanRequest) -> str:
    """Build the per-request user prompt injected alongside the system instruction."""

    budget = request.budget or 180.0
    max_budget = budget + 10
    diet = request.dietary_preference.lower()
    location = request.location or "India"
    ingredients = request.ingredients
    can_buy = request.will_buy_new

    # ── Diet rule ──────────────────────────────────────────────────────────────
    if diet in ("non-veg", "nonveg", "non veg"):
        diet_rule = "NON-VEG: Must include eggs/chicken in ≥2 meals."
    elif diet == "vegan":
        diet_rule = "VEGAN: No meat/eggs/dairy. Use dal, peanuts, rice, banana."
    else:
        diet_rule = "VEG: No meat/fish. Use dal, curd, milk, peanuts."

    # ── Budget note ────────────────────────────────────────────────────────────
    if budget <= 200:
        budget_note = f"LOW BUDGET ₹{budget:.0f}: prioritize affordability, reduce calories only if unavoidable."
    else:
        budget_note = f"Spend ≥95% of ₹{budget:.0f}. Add paneer/chicken/ghee/nuts if under budget."

    # ── Ingredient rule ────────────────────────────────────────────────────────
    ing_list = ', '.join(ingredients) if ingredients else 'any'
    if can_buy:
        ingredient_rule = f"Can buy. Use on-hand first: {ing_list}. Supplement cheaply from {location}."
    else:
        ingredient_rule = f"Cannot buy. Use ONLY: {ing_list}."

    return f"""Indian meal plan for 1 day. Diet: {diet_rule} Budget: {budget_note} Ingredients: {ingredient_rule}
Calories: {request.nutrition_goals.calories} kcal | Protein: {request.nutrition_goals.protein}g | Max cost: ₹{max_budget:.0f}
Output JSON only."""


# ──────────────────────────────────────────────────────────────────────────────
# Gemini API call
# ──────────────────────────────────────────────────────────────────────────────
async def _call_gemini_api(prompt: str) -> str:
    """Call Gemini with the system instruction baked in using the modern SDK."""
    client = _get_gemini_client()
    if not client:
        raise ValueError("Gemini API key is not configured.")

    # Using 'gemini-1.5-flash' for maximum availability and reliability
    try:
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt,
            config={
                "system_instruction": BUDGET_SYSTEM_PROMPT,
                "temperature": 0.3,
                "top_p": 0.85,
                "top_k": 40,
                "max_output_tokens": 3000,
            }
        )
    except Exception as e:
        if "404" in str(e) or "not found" in str(e).lower():
            # Try 1.5 Flash Latest if the base name fails
            print("⚠️ Gemini 1.5 Flash failed, trying gemini-1.5-flash-latest...")
            response = client.models.generate_content(
                model="gemini-1.5-flash-latest",
                contents=prompt,
                config={
                    "system_instruction": BUDGET_SYSTEM_PROMPT,
                    "temperature": 0.3,
                    "top_p": 0.85,
                    "max_output_tokens": 1800,
                }
            )
        else:
            raise e

    
    if not response.text:
         raise ValueError("Gemini returned an empty response. Check API safety filters or usage limits.")
    return response.text


async def _call_groq_api(prompt: str) -> str:
    """Call Groq API using Llama-3.3-70b."""
    # Ensure modern client initialization for groq>=0.9.0
    client = Groq(api_key=settings.groq_api_key)
    
    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile", # Updated to current supported flagship model
        messages=[
            {"role": "system", "content": BUDGET_SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ],
        temperature=0.3,
        max_tokens=1800,
        top_p=1,
        stream=False,
    )
    return completion.choices[0].message.content


# ──────────────────────────────────────────────────────────────────────────────
# Response parser
# ──────────────────────────────────────────────────────────────────────────────
def _parse_ai_response(raw: str, request: MealPlanRequest) -> list:
    """
    Parse the AI JSON format into a list of meal dicts.
    Renamed from _parse_gemini_response to be provider-agnostic.
    """
    try:
        # Strip markdown fences if model wraps response anyway
        cleaned = re.sub(r"```(?:json)?", "", raw).strip()
        # Extract outermost JSON object
        start = cleaned.find("{")
        end = cleaned.rfind("}") + 1
        if start == -1 or end == 0:
            raise ValueError("No JSON object found in response")
        data = json.loads(cleaned[start:end])

        meal_plan_raw = data.get("meal_plan", [])
        if not meal_plan_raw:
            raise ValueError("meal_plan array is empty")

        meals = []
        for m in meal_plan_raw:
            ingredients_raw = m.get("ingredients", [])

            # Convert ingredient objects → human-readable strings
            # e.g.  "50g Moong dal — ₹18 (110 kcal, 12g protein)"
            ingredient_strings: List[str] = []
            total_ing_cal = 0
            total_ing_prot = 0.0
            total_ing_cost = 0.0

            for ing in ingredients_raw:
                if isinstance(ing, dict):
                    qty = ing.get("quantity", "")
                    unit = ing.get("unit", "g")
                    item = ing.get("item", "?")
                    price = ing.get("price_rupees", 0)
                    cal = ing.get("calories", 0)
                    prot = ing.get("protein_g", 0)

                    label = f"{qty}{unit} {item} — ₹{price} ({cal} kcal, {prot}g protein)"
                    ingredient_strings.append(label)
                    total_ing_cal += cal
                    total_ing_prot += prot
                    total_ing_cost += price
                else:
                    # Fallback: plain string ingredient
                    ingredient_strings.append(str(ing))

            # Use AI-provided totals; fall back to summed ingredient values
            est_cal = m.get("estimated_calories") or int(total_ing_cal)
            est_prot = m.get("estimated_protein") or round(total_ing_prot, 1)
            est_cost = m.get("estimated_cost") or round(total_ing_cost, 2)

            # Carbs/fat: rough macro split if not provided
            carbs = int(est_cal * 0.50 / 4)
            fat = int(est_cal * 0.20 / 9)

            meals.append({
                "name": m.get("meal_name") or m.get("name", "Meal"),
                "type": m.get("meal_type", "meal"),
                "ingredients": ingredient_strings,
                "nutrition": {
                    "calories": int(est_cal),
                    "protein": int(est_prot),
                    "carbs": carbs,
                    "fat": fat,
                    "fiber": 0,
                    "omega3": 0,
                },
                "estimated_cost": float(est_cost),
                "preparation_time": m.get("prep_time_minutes", 20),
                "description": m.get("instructions", ""),
            })

        return meals

    except (json.JSONDecodeError, ValueError, KeyError) as e:
        print(f"❌ Parse error: {e}\n  Raw snippet: {raw[:300]}")
        return []


# ──────────────────────────────────────────────────────────────────────────────
# Format into MealPlanResponse
# ──────────────────────────────────────────────────────────────────────────────
def _format_meal_plan(meals: list, request: MealPlanRequest) -> MealPlanResponse:
    """Convert parsed meal dicts into the API response schema."""
    meal_details = []
    total_nutrition: Dict[str, int] = {"calories": 0, "protein": 0, "carbs": 0, "fat": 0, "fiber": 0, "omega3": 0}
    total_cost = 0.0

    for meal in meals:
        detail = MealDetails(
            name=meal.get("name", "Meal"),
            meal_type=meal.get("type", "meal"),
            ingredients=meal.get("ingredients", []),
            nutrition=meal.get("nutrition", {}),
            estimated_cost=meal.get("estimated_cost", 0),
            preparation_time=meal.get("preparation_time"),
            description=meal.get("description"),
        )
        meal_details.append(detail)

        for key in total_nutrition:
            total_nutrition[key] += meal.get("nutrition", {}).get(key, 0)

        total_cost += meal.get("estimated_cost", 0)

    return MealPlanResponse(
        meals=meal_details,
        total_cost=round(total_cost, 2),
        total_nutrition=total_nutrition,
        dietary_preference=request.dietary_preference,
    )



