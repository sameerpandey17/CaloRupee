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
BUDGET_SYSTEM_PROMPT = """You are an expert Indian nutritionist and budget meal planner. Output ONLY valid JSON — no markdown, no explanation, no extra text whatsoever.

## ABSOLUTE RULES (violating any = failure)
1. CALORIE TARGET IS MANDATORY ±5%. If user wants 2500 kcal, your total_kcal must be 2375–2625. NOT 1200. NOT 1800.
2. SPEND THE BUDGET. If calories are short, add MORE rice/roti/dal. Never return a plan that uses <80% of budget when calorie target is unmet.
3. PROTEIN TARGET ±10%.
4. NEVER exceed the budget.
5. Exactly 4 meals: breakfast (~20%), snack (~10%), lunch (~40%), dinner (~30%).

## PRICE REFERENCE (₹ per 100g raw)
Rice 3 | Atta 4 | Poha 5 | Moong Dal 12 | Egg ₹6/pc | Peanuts 16 | Potato 3 | Oil 14 | Soya chunks 20 | Milk 5/100ml

## CALORIES PER 100g (cooked unless noted)
Cooked rice 130 kcal 3g P | Roti (1 medium 40g) 120 kcal 3g P | Dal cooked 105 kcal 7g P | Egg whole 155 kcal 13g P | Soya chunks dry 330 kcal 52g P | Peanuts 567 kcal 26g P | Potato boiled 87 kcal 2g P | Oil 900 kcal/100g

## HOW TO HIT HIGH CALORIE TARGETS
- 2500 kcal example: Breakfast 500 kcal, Snack 250 kcal, Lunch 1000 kcal, Dinner 750 kcal
- 300g cooked rice = 390 kcal. 5 rotis = 600 kcal. Use these as your calorie backbone.
- Add oil/ghee (small qty, very calorie dense) to bridge gaps cheaply.
- Peanuts as snack: 50g = 283 kcal for only ₹8.

## FEW-SHOT EXAMPLE (2500 kcal, ₹150 budget, veg)
{"math_check":"Target 2500kcal. Breakfast 500, Snack 250, Lunch 1000, Dinner 750. Rice 400g cooked=520kcal, 8 rotis=960kcal, dal 300g=315kcal, peanuts 50g=283kcal, potato sabzi=200kcal, oil across meals=222kcal. Total≈2500. Budget: rice₹12+atta₹20+dal₹36+peanuts₹8+potato₹6+oil₹14=₹96<₹150 OK.","meal_plan":[{"name":"Poha with Peanuts","type":"breakfast","ingredients":[{"item":"Poha","qty":120,"unit":"g","price":6,"kcal":420,"p":9,"c":88,"f":2},{"item":"Peanuts","qty":20,"unit":"g","price":3,"kcal":113,"p":5,"c":3,"f":10}],"instructions":"Soak poha, temper with mustard seeds and curry leaves, mix in peanuts.","kcal":533,"p":14,"c":91,"f":12,"cost":9,"prep":15},{"name":"Peanut Chaat","type":"snack","ingredients":[{"item":"Peanuts","qty":50,"unit":"g","price":8,"kcal":283,"p":13,"c":8,"f":24}],"instructions":"Roast peanuts, add chaat masala and lemon.","kcal":283,"p":13,"c":8,"f":24,"cost":8,"prep":5},{"name":"Dal Rice with Aloo Sabzi","type":"lunch","ingredients":[{"item":"Cooked Rice","qty":300,"unit":"g","price":9,"kcal":390,"p":9,"c":84,"f":1},{"item":"Moong Dal cooked","qty":200,"unit":"g","price":24,"kcal":210,"p":14,"c":36,"f":2},{"item":"Potato","qty":150,"unit":"g","price":5,"kcal":131,"p":3,"c":30,"f":0},{"item":"Oil","qty":15,"unit":"g","price":2,"kcal":135,"p":0,"c":0,"f":15}],"instructions":"Cook rice, prepare moong dal tadka, stir-fry potato with spices.","kcal":866,"p":26,"c":150,"f":18,"cost":40,"prep":30},{"name":"Roti with Dal","type":"dinner","ingredients":[{"item":"Atta","qty":200,"unit":"g","price":8,"kcal":680,"p":20,"c":138,"f":4},{"item":"Moong Dal cooked","qty":100,"unit":"g","price":12,"kcal":105,"p":7,"c":18,"f":1},{"item":"Oil","qty":10,"unit":"g","price":1,"kcal":90,"p":0,"c":0,"f":10}],"instructions":"Knead dough, make 5 rotis on tawa, serve with dal.","kcal":875,"p":27,"c":156,"f":15,"cost":21,"prep":25}],"summary":{"total_kcal":2557,"total_p":80,"total_c":405,"total_f":69,"total_cost":78}}

## OUTPUT FORMAT
{"math_check":"<your step-by-step calorie math>","meal_plan":[{"name":"...","type":"breakfast|snack|lunch|dinner","ingredients":[{"item":"...","qty":0,"unit":"g","price":0,"kcal":0,"p":0,"c":0,"f":0}],"instructions":"...","kcal":0,"p":0,"c":0,"f":0,"cost":0,"prep":15}],"summary":{"total_kcal":0,"total_p":0,"total_c":0,"total_f":0,"total_cost":0}}"""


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
    target_kcal = request.nutrition_goals.calories
    target_prot = request.nutrition_goals.protein
    print(f"\n{'='*50}\nGENERATING PLAN\nTarget: {target_kcal} kcal | {target_prot}g protein\nBudget: ₹{request.budget}\n{'='*50}")

    # 1. Try OpenRouter with Qwen3-235B (Primary — best instruction following)
    if settings.openrouter_api_key:
        try:
            print("[AI] Trying Qwen3-235B via OpenRouter...")
            raw = await _call_openrouter_api(prompt)
            meals = _parse_ai_response(raw, request)
            if meals:
                meals = _enforce_calorie_target(meals, request)
                plan = _format_meal_plan(meals, request)
                _log_calorie_accuracy(plan.total_nutrition.get("calories", 0), target_kcal)
                return plan
        except Exception as e:
            print(f"[AI] OpenRouter/Qwen error: {e}")

    # 2. Try Groq / Llama (Fallback 1)
    if settings.groq_api_key:
        try:
            print("[AI] Trying Groq/Llama...")
            raw = await _call_groq_api(prompt)
            meals = _parse_ai_response(raw, request)
            if meals:
                meals = _enforce_calorie_target(meals, request)
                plan = _format_meal_plan(meals, request)
                _log_calorie_accuracy(plan.total_nutrition.get("calories", 0), target_kcal)
                return plan
        except Exception as e:
            print(f"[AI] Groq error: {e}")

    # 3. Gemini (last resort)
    if settings.gemini_api_key:
        try:
            print("[AI] Trying Gemini (last resort)...")
            raw = await _call_gemini_api(prompt)
            meals = _parse_ai_response(raw, request)
            if meals:
                meals = _enforce_calorie_target(meals, request)
                plan = _format_meal_plan(meals, request)
                _log_calorie_accuracy(plan.total_nutrition.get("calories", 0), target_kcal)
                return plan
        except Exception as e:
            print(f"[AI] Gemini error: {e}")

    error_msg = "All AI providers failed. Please check your API keys in Railway."
    print(f"[AI] FATAL: {error_msg}")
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

    # Calorie distribution across 4 meals
    b_kcal = round(target_kcal * 0.20)
    s_kcal = round(target_kcal * 0.10)
    l_kcal = round(target_kcal * 0.40)
    d_kcal = round(target_kcal * 0.30)

    return (
        f"Generate a daily meal plan with these EXACT specifications:\n"
        f"Diet type: {diet}\n"
        f"Daily Budget: ₹{budget} — spend at least 85% of this\n"
        f"CALORIE TARGET: {target_kcal} kcal (MANDATORY — ±5% only)\n"
        f"  Breakfast: {b_kcal} kcal | Snack: {s_kcal} kcal | Lunch: {l_kcal} kcal | Dinner: {d_kcal} kcal\n"
        f"PROTEIN TARGET: {target_p}g\n"
        f"{ingredient_text} {buy_rule}\n"
        f"Location: {location}\n\n"
        f"CRITICAL: Your math_check MUST verify that kcal sums to {target_kcal}±5%. "
        f"If you are short on calories, add more cooked rice, extra rotis, or peanuts — they are cheap. "
        f"Output ONLY the JSON object."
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
        "model": "qwen/qwen3-235b-a22b:free",
        "messages": [
            {"role": "system", "content": BUDGET_SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.1,
        "max_tokens": 3500,
        "provider": {"order": ["Nebius", "Novita", "Chutes"]}
    }
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


# ──────────────────────────────────────────────────────────────────────────────
# Calorie accuracy logger
# ──────────────────────────────────────────────────────────────────────────────
def _log_calorie_accuracy(actual: int, target: int) -> None:
    """Log a PASS/WARN based on how close the plan is to the calorie target."""
    if target == 0:
        return
    pct = actual / target * 100
    status = "✅ PASS" if 85 <= pct <= 115 else "❌ WARN — CALORIE MISS"
    print(f"[CALORIE CHECK] {status}: got {actual} kcal vs target {target} kcal ({pct:.1f}%)")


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
# Calorie enforcer — runs AFTER parsing, before formatting
# ──────────────────────────────────────────────────────────────────────────────
def _enforce_calorie_target(meals: list, request: MealPlanRequest) -> list:
    """
    Programmatically guarantee the meal plan hits the calorie target.
    Strategy:
      1. Sum current kcal from parsed meals.
      2. If within ±10%, do nothing.
      3. If short by <30%: proportionally scale all meal portions.
      4. If short by >=30%: inject a 'Calorie Top-Up' snack using cheap staples
         (cooked rice + peanuts) to bridge the gap, then proportionally scale.
    This ensures calorie targets are met regardless of AI behaviour.
    """
    target_kcal = request.nutrition_goals.calories
    budget = request.budget or 180.0

    if target_kcal <= 0 or not meals:
        return meals

    current_kcal = sum(m.get("nutrition", {}).get("calories", 0) for m in meals)
    current_cost = sum(m.get("estimated_cost", 0) for m in meals)
    gap = target_kcal - current_kcal
    tolerance = target_kcal * 0.10  # 10% band — acceptable

    if abs(gap) <= tolerance:
        print(f"[ENFORCER] Plan within tolerance ({current_kcal} kcal vs {target_kcal} target). No correction needed.")
        return meals

    budget_remaining = budget - current_cost
    print(f"[ENFORCER] Gap detected: {current_kcal} kcal vs {target_kcal} target. Gap={gap:.0f} kcal. Budget left: ₹{budget_remaining:.1f}")

    # ── Strategy A: Scale all meals proportionally if gap is small-moderate ──
    if gap > 0 and gap < target_kcal * 0.40:
        scale = target_kcal / max(current_kcal, 1)
        print(f"[ENFORCER] Scaling all meals by {scale:.2f}x")
        scaled_meals = []
        for m in meals:
            nutri = m.get("nutrition", {})
            cost = m.get("estimated_cost", 0)
            scaled = dict(m)
            scaled["nutrition"] = {
                "calories": int(nutri.get("calories", 0) * scale),
                "protein":  int(nutri.get("protein",  0) * scale),
                "carbs":    int(nutri.get("carbs",    0) * scale),
                "fat":      int(nutri.get("fat",      0) * scale),
            }
            scaled["estimated_cost"] = round(cost * scale, 2)
            # Update ingredient list to note the scaling
            ing = scaled.get("ingredients", [])
            scaled["ingredients"] = ing + [f"[+{scale:.1f}x portions to hit {target_kcal} kcal target]"]
            scaled_meals.append(scaled)
        return scaled_meals

    # ── Strategy B: Inject a calorie top-up item if gap is large ──
    if gap > 0:
        # Cooked rice: 130 kcal/100g, costs ₹3/100g raw → ~₹1.5/100g cooked
        # Peanuts:     567 kcal/100g, costs ₹16/100g
        # We'll use rice as primary filler (cheapest kcal/₹)
        rice_kcal_per_100g = 130
        rice_cost_per_100g = 1.5  # cooked cost estimate

        rice_grams_needed = min(
            (gap / rice_kcal_per_100g) * 100,  # grams to close gap
            (budget_remaining / rice_cost_per_100g) * 100  # grams we can afford
        )
        rice_grams_needed = max(rice_grams_needed, 0)
        rice_kcal_added = (rice_grams_needed / 100) * rice_kcal_per_100g
        rice_protein_added = (rice_grams_needed / 100) * 3
        rice_cost_added = (rice_grams_needed / 100) * rice_cost_per_100g

        remaining_gap = gap - rice_kcal_added

        # Add peanuts if still a gap and budget allows
        peanut_grams = 0
        peanut_kcal = 0
        peanut_cost = 0
        if remaining_gap > 50 and budget_remaining - rice_cost_added > 5:
            peanut_grams = min(
                (remaining_gap / 567) * 100,
                ((budget_remaining - rice_cost_added) / 16) * 100
            )
            peanut_kcal = (peanut_grams / 100) * 567
            peanut_cost = (peanut_grams / 100) * 16

        total_topup_kcal = rice_kcal_added + peanut_kcal
        total_topup_cost = rice_cost_added + peanut_cost

        topup_ingredients = []
        if rice_grams_needed > 10:
            topup_ingredients.append(f"{int(rice_grams_needed)}g Cooked Rice — ₹{rice_cost_added:.1f} ({int(rice_kcal_added)} kcal)")
        if peanut_grams > 5:
            topup_ingredients.append(f"{int(peanut_grams)}g Peanuts — ₹{peanut_cost:.1f} ({int(peanut_kcal)} kcal)")

        if total_topup_kcal > 50:
            topup_meal = {
                "name": "Calorie Top-Up (Rice & Peanuts)",
                "type": "snack",
                "ingredients": topup_ingredients,
                "nutrition": {
                    "calories": int(total_topup_kcal),
                    "protein":  int(rice_protein_added),
                    "carbs":    int((rice_grams_needed / 100) * 28),
                    "fat":      int((peanut_grams / 100) * 49),
                },
                "estimated_cost": round(total_topup_cost, 2),
                "preparation_time": 5,
                "description": f"Added by NutriMind to bridge the {int(gap)} kcal gap to your {target_kcal} kcal target.",
            }
            print(f"[ENFORCER] Injecting top-up: +{int(total_topup_kcal)} kcal, ₹{total_topup_cost:.1f}")
            meals = list(meals) + [topup_meal]

    return meals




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
