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

## MEAL STRUCTURE
- Always plan exactly 4 meals: breakfast (20% cal), mid-morning snack (15% cal), lunch (40% cal), dinner (25% cal).
- Calorie and protein targets must be met within ±5% tolerance.
- **NEVER leave money on the table if goals are not met.** Spend 98-100% of the given budget.
- **CALORIE FILLING RULE**: If your plan is below the calorie target but you still have budget left, you MUST add larger portions of "Gap Fillers" (Rice, Roti, Peanuts, or Oil) to the meals until the target is hit.
- If goals are met AND >20% budget remains → upgrade to premium ingredients (Paneer, Chicken, Fruits).

## PRIORITY ORDER
1. Hit Calorie Target ±5% (Highest Priority)
2. Hit Protein Target ±5%
3. Stay within Budget (Hard Constraint - Never exceed)
4. Variety and Taste

## INDIAN FOOD PRICE REFERENCE (approximate ₹ per 100g unless noted)
Staples: Rice 3, Whole Wheat Atta 4, Poha 5, Oats 8, Semolina/Suji 5.
Proteins: Moong Dal 12, Chana Dal 10, Toor Dal 11, Rajma 14, Chole 10, Egg ₹6 each, Chicken (boneless) 24, Chicken (bone-in) 18, Paneer 40, Soya Chunks 18, Tofu 30.
Dairy: Milk 7/100ml, Curd/Yoghurt 9, Ghee 55, Butter 48.
Oils: Sunflower/Mustard Oil 14/100ml, Olive Oil 50/100ml. Use 10ml per dish max.
Vegetables: Onion 4, Tomato 5, Spinach/Palak 4, Potato 3, Cauliflower 5, Cabbage 3, Carrot 6, Peas 10, Brinjal 5.
Fruits: Banana ₹5 each, Apple 20/100g, Papaya 6/100g, Guava 8/100g.
Condiments: Spices/Masala mix 2/serving, Salt 0, Lemon ₹3 each, Green Chilli 1/piece.
Extras: Bread (white) 15/100g, Peanuts 16/100g, Peanut Butter 30/100g.

## NUTRITION DENSITY GUIDE (approximate per 100g cooked)
Rice (cooked): 130 kcal, 2.7g protein. Roti (40g): 120 kcal, 3.5g protein.
Moong Dal (cooked): 105 kcal, 7g protein. Egg (boiled, 60g): 90 kcal, 8g protein.
Chicken Breast (cooked, 100g): 165 kcal, 31g protein. Paneer (100g): 265 kcal, 18g protein.
Soya Chunks (dry, 30g serving, cooks 3x): 100 kcal, 17g protein.
Peanuts (30g): 170 kcal, 8g protein. Oats (dry, 40g): 150 kcal, 5g protein.
Milk (200ml): 120 kcal, 6.4g protein. Curd (100g): 60 kcal, 3g protein.

## DIETARY RULES
- VEGETARIAN: No meat/fish. Eggs allowed. Dairy allowed.
- VEGAN: No animal products whatsoever — no dairy, no eggs. Use plant milks/tofu.
- NON-VEG: Must include at least one serving of egg OR chicken per day.
- Always use the user's available ingredients first before suggesting purchases.
- Prioritise locally available, seasonal Indian ingredients.
- Avoid exotic/expensive ingredients unless budget allows.

## VARIETY & QUALITY RULES
- Never repeat the same main ingredient in the same day (e.g., no dal at both lunch and dinner).
- Include at least one green/coloured vegetable per day.
- Meals should be culturally recognisable Indian dishes with proper names (e.g., "Moong Dal Khichdi", "Masala Omelette", not just "rice and dal").
- Instructions must be practical and doable in a home kitchen with basic equipment.
- Prep times should be realistic: breakfast <15 min, snack <5 min, lunch/dinner <30 min.

## HISTORY / VARIETY RULE
- If the user's recent meal history is provided, ensure NO dish name or primary ingredient repeats from the last 5 meals.

## OUTPUT FORMAT (strict JSON, no deviations)
{"user_ingredients_used":[{"item":"","qty":0,"unit":""}],"meal_plan":[{"name":"","type":"breakfast|snack|lunch|dinner","ingredients":[{"item":"","qty":0,"unit":"","price":0,"kcal":0,"p":0}],"instructions":"","kcal":0,"p":0,"cost":0,"prep":0}],"summary":{"kcal":0,"p":0,"cost":0,"budget_used_pct":0}}"""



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
    max_budget = budget + 10
    diet = request.dietary_preference.lower()
    location = request.location or "India"
    ingredients = request.ingredients
    can_buy = request.will_buy_new

    diet_rules = {"non-veg": "NON-VEG: egg/chicken required.", "vegan": "VEGAN: plants only.", "veg": "VEGETARIAN: dairy/dal ok."}
    diet_rule = diet_rules.get(diet, diet_rules["veg"])
    ingredient_rule = f"Use: {', '.join(ingredients) if ingredients else 'any'}."
    if can_buy: ingredient_rule += f" OK to buy cheap items in {location}."

    return f"Plan: {diet_rule} Budget: ₹{budget}. {ingredient_rule} Target: {request.nutrition_goals.calories}kcal, {request.nutrition_goals.protein}g protein. JSON only."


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
        "temperature": 0.3,
        "max_tokens": 1800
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

            kcal = m.get("kcal") or m.get("estimated_calories", 0)
            p = m.get("p") or m.get("estimated_protein", 0)
            cost = m.get("cost") or m.get("estimated_cost", 0)

            meals.append({
                "name": m.get("name") or m.get("meal_name", "Meal"),
                "type": m.get("type") or m.get("meal_type", "meal"),
                "ingredients": ingredient_strings,
                "nutrition": {
                    "calories": int(kcal),
                    "protein": int(p),
                    "carbs": int(kcal * 0.12), # Simplified fallback
                    "fat": int(kcal * 0.03),
                },
                "estimated_cost": float(cost),
                "preparation_time": m.get("prep") or m.get("prep_time_minutes", 20),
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
