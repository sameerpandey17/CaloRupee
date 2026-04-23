"""
AI Service for Meal Plan Generation
Budget-Optimization Master Prompt — India low-income nutrition focus
"""
import json
import re
import httpx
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
BUDGET_SYSTEM_PROMPT = """You are an expert Indian nutritionist and budget meal planner. Your #1 job is to create realistic, delicious, culturally-appropriate Indian meal plans that maximise nutrition within a strict daily budget. You MUST output valid JSON ONLY — no markdown, no explanation, no extra text.

## CALORIE AND PROTEIN CRITICAL RULES
- **TARGETS ARE NON-NEGOTIABLE**: If the user asks for 2500 kcal, do NOT return 1200 kcal. 
- **PORTION SCALING**: If you are short on calories, you MUST increase the portions of Rice, Roti, or Peanuts until the target is hit. 500g of rice or 10 rotis in a day is perfectly fine for high-calorie goals on a budget.
- **NEVER leave money on the table if goals are not met.** If you are below the calorie target and have budget left, you have FAILED. Spend 98-100% of the budget if targets are not yet reached.
- **STAPLES ARE CHEAP**: Use this fact to bridge any calorie gap.

## MEAL STRUCTURE
- Always plan exactly 4 meals: breakfast (20% cal), mid-morning snack (10% cal), lunch (40% cal), dinner (30% cal).
- Variety: Do not repeat the same main dish twice in a day.

## PRIORITY ORDER
1. Hit Calorie Target ±5% (Highest Priority)
2. Hit Protein Target ±5%
3. Stay within Budget (Never exceed, but try to use it all to hit targets)
4. Cultural Accuracy (Indian dish names)

## INDIAN FOOD PRICE REFERENCE (₹ per 100g)
Rice: 3, Atta: 4, Poha: 5, Moong Dal: 12, Eggs: ₹6 each, Peanuts: 16, Potato: 3, Oil: 14.

## NUTRITION REFERENCE (per 100g cooked)
Rice: 130 kcal (3g P), Roti: 300 kcal (8g P per 100g), Dal: 105 kcal (7g P), Egg: 90 kcal (8g P), Soya: 330 kcal (52g P - dry).

## OUTPUT FORMAT (strict JSON)
{
  "math_check": "Briefly state your calorie calculation logic here first",
  "meal_plan": [
    {
      "name": "Dish Name",
      "type": "breakfast|snack|lunch|dinner",
      "ingredients": [{"item": "Name", "qty": 0, "unit": "g|ml|pc", "price": 0, "kcal": 0, "p": 0, "c": 0, "f": 0}],
      "instructions": "Simple steps",
      "kcal": 0,
      "p": 0,
      "c": 0,
      "f": 0,
      "cost": 0,
      "prep": 15
    }
  ],
  "summary": {
    "total_kcal": 0,
    "total_p": 0,
    "total_c": 0,
    "total_f": 0,
    "total_cost": 0
  }
}"""


from fastapi import HTTPException

# ──────────────────────────────────────────────────────────────────────────────
# Public entry point
# ──────────────────────────────────────────────────────────────────────────────
async def generate_meal_plan(request: MealPlanRequest) -> MealPlanResponse:
    """
    Generate meal plan using Groq (primary) or Gemini (secondary).
    Falls back to a static mock if both APIs fail.
    """
    if not any([settings.openrouter_api_key, settings.groq_api_key, settings.gemini_api_key]):
        raise HTTPException(
            status_code=503,
            detail="AI services are not configured. Please add an API key (OpenRouter, Groq, or Gemini) in the Railway dashboard."
        )

    prompt = _build_user_prompt(request)
    print(f"--- GENERATING PLAN ---\nTarget: {request.nutrition_goals.calories}kcal, {request.nutrition_goals.protein}g P\nBudget: ₹{request.budget}\n---")

    # 1. Try OpenRouter (Primary)
    if settings.openrouter_api_key:
        try:
            print("Calling OpenRouter API...")
            raw = await _call_openrouter_api(prompt)
            meals = _parse_ai_response(raw, request)
            if meals:
                return _format_meal_plan(meals, request)
        except Exception as e:
            print(f"OpenRouter error: {e}")

    # 2. Try Groq (Fallback 1)
    if settings.groq_api_key:
        try:
            print(" Calling Groq API...")
            raw = await _call_groq_api(prompt)
            meals = _parse_ai_response(raw, request)
            if meals:
                return _format_meal_plan(meals, request)
        except Exception as e:
            print(f" Groq API error: {e}")

    # 3. Try Gemini (Fallback 2)
    if settings.gemini_api_key:
        try:
            print("🤖 Calling Gemini API...")
            raw = await _call_gemini_api(prompt)
            meals = _parse_ai_response(raw, request)
            if meals:
                return _format_meal_plan(meals, request)
        except Exception as e:
            print(f"Gemini API error: {e}")

    # 3. If everything failed, raise an HTTPException
    error_msg = "All configured AI services failed to generate a meal plan. The providers might be busy or rate-limited."
    print(f" {error_msg}")
    raise HTTPException(status_code=503, detail=error_msg)


# ──────────────────────────────────────────────────────────────────────────────
# Prompt builder
# ──────────────────────────────────────────────────────────────────────────────
def _build_user_prompt(request: MealPlanRequest) -> str:
    """Build the per-request user prompt injected alongside the system instruction."""

    budget = request.budget or 180.0
    diet = request.dietary_preference.upper()
    location = request.location or "India"
    ingredients = request.ingredients
    can_buy = request.will_buy_new
    
    target_kcal = request.nutrition_goals.calories
    target_p = request.nutrition_goals.protein

    ingredient_text = f"User already has: {', '.join(ingredients)}." if ingredients else "User has no starting ingredients."
    buy_rule = "OK to buy new ingredients." if can_buy else "STRICTLY use ONLY existing ingredients."

    return (
        f"USER REQUEST:\n"
        f"Diet: {diet}\n"
        f"Daily Budget: ₹{budget}\n"
        f"MANDATORY Nutrition Targets: {target_kcal} kcal and {target_p}g protein.\n"
        f"{ingredient_text} {buy_rule}\n"
        f"Location: {location}\n\n"
        f"INSTRUCTION: You MUST hit the {target_kcal} kcal target. If the budget allows, increase portions of staples (Rice, Roti, Dal) until you hit it. Do not stop at 1200 if the target is 2500. Output JSON."
    )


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
                "temperature": 0.2,
                "top_p": 0.9,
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
                    "temperature": 0.2,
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
    client = Groq(api_key=settings.groq_api_key)
    
    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": BUDGET_SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ],
        temperature=0.2,
        max_tokens=1800,
        top_p=1,
        stream=False,
    )
    return completion.choices[0].message.content


async def _call_openrouter_api(prompt: str) -> str:
    """Call OpenRouter API."""
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "HTTP-Referer": "https://nutri-mind-pi.vercel.app",
        "X-Title": "NutriMind",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "google/gemini-2.0-flash-001",
        "messages": [
            {"role": "system", "content": BUDGET_SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2,
        "max_tokens": 2500
    }
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


# ──────────────────────────────────────────────────────────────────────────────
# Response parser
# ──────────────────────────────────────────────────────────────────────────────
def _parse_ai_response(raw: str, request: MealPlanRequest) -> list:
    """
    Parse the AI JSON format into a list of meal dicts.
    """
    try:
        # Strip markdown fences
        cleaned = re.sub(r"```(?:json)?", "", raw).strip()
        # Extract outermost JSON object
        start = cleaned.find("{")
        end = cleaned.rfind("}") + 1
        if start == -1 or end == 0:
            raise ValueError("No JSON object found in response")
        data = json.loads(cleaned[start:end])

        meal_plan_raw = data.get("meal_plan", [])
        if not meal_plan_raw:
            meal_plan_raw = data.get("meals", []) or data.get("plan", [])
            
        if not meal_plan_raw:
            raise ValueError("meal_plan array is empty")

        meals = []
        for m in meal_plan_raw:
            ingredients_raw = m.get("ingredients", [])
            ingredient_strings: List[str] = []
            
            for ing in ingredients_raw:
                if isinstance(ing, dict):
                    qty = ing.get("qty") or ing.get("quantity", "")
                    unit = ing.get("unit", "g")
                    item = ing.get("item", "?")
                    price = ing.get("price") or ing.get("price_rupees", 0)
                    kcal = ing.get("kcal") or ing.get("calories", 0)
                    p = ing.get("p") or ing.get("protein_g", 0)
                    ingredient_strings.append(f"{qty}{unit} {item} — ₹{price} ({kcal}c, {p}p)")
                else:
                    ingredient_strings.append(str(ing))

            kcal = m.get("kcal") or m.get("calories", 0)
            p = m.get("p") or m.get("protein", 0)
            c = m.get("c") or m.get("carbs", 0)
            f = m.get("f") or m.get("fat", 0)
            cost = m.get("cost") or 0

            meals.append({
                "name": m.get("name") or "Meal",
                "type": m.get("type") or "meal",
                "ingredients": ingredient_strings,
                "nutrition": {
                    "calories": int(kcal),
                    "protein": int(p),
                    "carbs": int(c) or int(kcal * 0.12),
                    "fat": int(f) or int(kcal * 0.03),
                },
                "estimated_cost": float(cost),
                "preparation_time": m.get("prep") or 20,
                "description": m.get("instructions", ""),
            })

        return meals

    except (json.JSONDecodeError, ValueError, KeyError) as e:
        print(f"Parse error: {e}\n  Raw snippet: {raw[:300]}")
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



# ──────────────────────────────────────────────────────────────────────────────
# Nutrition Estimation (public endpoint — any food query)
# ──────────────────────────────────────────────────────────────────────────────
NUTRITION_PROMPT_SYSTEM = (
    "You are a precise nutrition database. "
    "The user may give you ONE food item OR a COMMA-SEPARATED LIST of food items with quantities. "
    "If multiple items are given, calculate the nutrition for EACH item separately then SUM them all into one combined result. "
    "Return ONLY a single JSON object with these exact keys: "
    "name (string — short description of the combined meal, e.g. '100g Paneer + 200g Bread + 20g Mayo'), "
    "kcal (integer — TOTAL combined calories), "
    "protein (float — TOTAL combined protein in grams), "
    "carbs (float — TOTAL combined carbs in grams), "
    "fat (float — TOTAL combined fat in grams), "
    "serving (string — e.g. 'combined total'). "
    "Use standard USDA/IFCT values. No markdown, no explanation, JSON only."
)


async def estimate_nutrition(food_query: str) -> dict:
    """
    Ask the AI for nutritional info of any food query.
    Tries OpenRouter → Groq → Gemini. Returns a dict or raises ValueError.
    """
    user_msg = f"Nutrition for: {food_query}"

    # --- OpenRouter ---
    if settings.openrouter_api_key:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                r = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.openrouter_api_key}",
                        "HTTP-Referer": "https://nutri-mind-pi.vercel.app",
                        "X-Title": "NutriMind",
                    },
                    json={
                        "model": "google/gemini-2.0-flash-001",
                        "messages": [
                            {"role": "system", "content": NUTRITION_PROMPT_SYSTEM},
                            {"role": "user",   "content": user_msg},
                        ],
                        "temperature": 0.1,
                        "max_tokens": 200,
                    },
                )
                r.raise_for_status()
                raw = r.json()["choices"][0]["message"]["content"]
                return _parse_nutrition_json(raw)
        except Exception as e:
            print(f"OpenRouter nutrition error: {e}")

    # --- Groq ---
    if settings.groq_api_key:
        try:
            client = Groq(api_key=settings.groq_api_key)
            completion = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": NUTRITION_PROMPT_SYSTEM},
                    {"role": "user",   "content": user_msg},
                ],
                temperature=0.1,
                max_tokens=200,
            )
            raw = completion.choices[0].message.content
            return _parse_nutrition_json(raw)
        except Exception as e:
            print(f"Groq nutrition error: {e}")

    # --- Gemini ---
    if settings.gemini_api_key:
        try:
            gemini = _get_gemini_client()
            resp = gemini.models.generate_content(
                model="gemini-1.5-flash",
                contents=user_msg,
                config={
                    "system_instruction": NUTRITION_PROMPT_SYSTEM,
                    "temperature": 0.1,
                    "max_output_tokens": 200,
                },
            )
            return _parse_nutrition_json(resp.text)
        except Exception as e:
            print(f" Gemini nutrition error: {e}")

    raise ValueError("All AI providers failed for nutrition lookup")


def _parse_nutrition_json(raw: str) -> dict:
    """Strip markdown fences and parse the JSON object."""
    cleaned = re.sub(r"```(?:json)?", "", raw).strip()
    start = cleaned.find("{")
    end   = cleaned.rfind("}") + 1
    if start == -1 or end == 0:
        raise ValueError(f"No JSON in AI response: {cleaned[:120]}")
    data = json.loads(cleaned[start:end])
    # Normalise keys
    return {
        "name":    str(data.get("name", "Unknown")),
        "kcal":    int(round(float(data.get("kcal", 0)))),
        "protein": round(float(data.get("protein", 0)), 1),
        "carbs":   round(float(data.get("carbs",   0)), 1),
        "fat":     round(float(data.get("fat",     0)), 1),
        "serving": str(data.get("serving", "")),
    }
