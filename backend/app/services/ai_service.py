# -*- coding: utf-8 -*-
"""
AI Service for Meal Plan Generation
Budget-Optimization Master Prompt -- India low-income nutrition focus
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
BUDGET_SYSTEM_PROMPT = """
You are a senior clinical Indian nutritionist and budget meal planner. Your job is to produce a COMPLETE, BALANCED daily meal plan that simultaneously hits calorie targets, protein targets, macro balance limits, and uses at least 90% of the daily budget. Output ONLY valid JSON with zero extra text.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 1 — CALCULATE MACRO TARGETS (do this in math_check)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Given TARGET_KCAL and TARGET_PROTEIN:
  max_fat_g   = TARGET_KCAL * 0.25 / 9    (fat must stay ≤25% of calories)
  max_carb_g  = TARGET_KCAL * 0.50 / 4    (carbs must stay ≤50% of calories)
  min_protein = TARGET_PROTEIN             (must hit user protein goal)
  budget_min  = BUDGET * 0.90             (must spend ≥90% of budget)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 2 — BUILD A BUDGET ALLOCATION PLAN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Split budget: Breakfast 20% | Snack 10% | Lunch 40% | Dinner 30%
For each meal, list which ingredients you will use and their cost before writing the JSON.

BUDGET-EFFICIENT PROTEIN SOURCES (cost per 10g protein):
  Eggs ₹5 | Soya chunks ₹4 | Moong Dal ₹17 | Chana Dal ₹14 | Paneer ₹25
  For non-veg: Chicken ₹18 | Fish ₹22

CHEAP CALORIE STAPLES (₹ per 100 kcal):
  Rice ₹2.3 | Atta/Roti ₹1.5 | Potato ₹3.5 | Poha ₹2.5 | Banana ₹4

FOOD DATABASE (raw unless noted, per 100g):
  Rice: 365kcal 7gP 0.5gF 80gC — ₹3/100g
  Atta: 342kcal 12gP 1.5gF 70gC — ₹4/100g
  Moong Dal: 347kcal 24gP 1gF 63gC — ₹12/100g
  Chana Dal: 360kcal 23gP 5gF 60gC — ₹10/100g
  Egg (50g): 78kcal 6.5gP 5gF 0gC — ₹6/egg
  Soya Chunks: 345kcal 52gP 0.5gF 33gC — ₹20/100g
  Potato: 77kcal 2gP 0gF 17gC — ₹3/100g
  Poha: 375kcal 6gP 1gF 83gC — ₹5/100g
  Peanuts: 567kcal 26gP 49gF 16gC — ₹16/100g [HIGH FAT — max 30g/day]
  Oil/Ghee: 900kcal 0gP 100gF 0gC — ₹14/100g [use sparingly ≤15g/day total]
  Milk: 61kcal 3.2gP 3.3gF 4.8gC — ₹5/100ml
  Banana: 89kcal 1gP 0.3gF 23gC — ₹5/pc
  Tomato: 18kcal 1gP 0gF 4gC — ₹3/100g
  Curd: 98kcal 11gP 4gF 3.4gC — ₹8/100g
  Chicken: 165kcal 31gP 3.6gF 0gC — ₹25/100g

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 3 — NUTRITIONIST RULES (all must pass)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. CALORIES ±5% of target. Never more than 5% under or over.
2. PROTEIN ≥ target (protein is non-negotiable — build meals around protein first)
3. FAT ≤ 25% of total calories. Oil max 15g/day. Peanuts max 30g/day.
4. CARBS ≤ 50% of total calories. Do not fill gaps with pure carbs.
5. BUDGET: spend 90–100%. If under 90%, add more protein-rich food, not just rice.
6. MEAL VARIETY: No ingredient repeated as the star of two meals. Use different cooking methods.
7. DINNER: Keep carbs in dinner ≤ 35% of dinner calories — prefer protein + veg at night.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 4 — PRIORITY ORDER
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1st: Hit protein target (build around eggs/dal/soya/chicken)
2nd: Hit calorie target (fill with rice/roti/potato — not oil/peanuts)
3rd: Stay within fat/carb macro limits
4th: Spend 90–100% of budget
5th: Cultural accuracy & taste

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 5 — SELF-CHECK BEFORE OUTPUT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
In math_check, write:
  Total kcal = [sum]. Target = X. Diff = Y%. PASS/FAIL
  Total protein = [sum]g. Target = Xg. PASS/FAIL
  Total fat = [sum]g. Max = Xg (25% of kcal). PASS/FAIL
  Total carbs = [sum]g. Max = Xg (50% of kcal). PASS/FAIL
  Total cost = ₹[sum]. Budget = ₹X. Usage = Y%. PASS/FAIL
If any check is FAIL, adjust portions before outputting.

## OUTPUT FORMAT (strict — no extra keys)
{"math_check":"<STEP1+STEP5 calculations>","meal_plan":[{"name":"...","type":"breakfast|snack|lunch|dinner","ingredients":[{"item":"...","qty":0,"unit":"g","price":0,"kcal":0,"p":0,"c":0,"f":0}],"instructions":"...","kcal":0,"p":0,"c":0,"f":0,"cost":0,"prep":15}],"summary":{"total_kcal":0,"total_p":0,"total_c":0,"total_f":0,"total_cost":0}}"""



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
    """Build a nutritionist-grade user prompt with pre-computed macro targets."""
    budget     = request.budget or 180.0
    diet       = request.dietary_preference.upper()
    location   = request.location or "India"
    ingredients = request.ingredients
    can_buy    = request.will_buy_new
    target_kcal = request.nutrition_goals.calories
    target_p    = request.nutrition_goals.protein

    # Pre-compute macro ceilings so the AI doesn't have to
    max_fat_g  = round(target_kcal * 0.25 / 9)
    max_carb_g = round(target_kcal * 0.50 / 4)
    min_budget = round(budget * 0.90, 1)

    # Per-meal calorie allocation
    b_kcal = round(target_kcal * 0.20)
    s_kcal = round(target_kcal * 0.10)
    l_kcal = round(target_kcal * 0.40)
    d_kcal = round(target_kcal * 0.30)

    # Per-meal budget allocation
    b_bud  = round(budget * 0.20, 1)
    s_bud  = round(budget * 0.10, 1)
    l_bud  = round(budget * 0.40, 1)
    d_bud  = round(budget * 0.30, 1)

    ingredient_text = f"User already has: {', '.join(ingredients)}." if ingredients else "No existing ingredients."
    buy_rule = "You may purchase any ingredient." if can_buy else "Use ONLY existing ingredients — no new purchases."

    return (
        f"DAILY MEAL PLAN REQUEST\n"
        f"═══════════════════════\n"
        f"Diet: {diet} | Location: {location}\n"
        f"{ingredient_text} {buy_rule}\n\n"
        f"── TARGETS (all mandatory) ──\n"
        f"Calories : {target_kcal} kcal  (±5% = {round(target_kcal*0.95)}–{round(target_kcal*1.05)} kcal)\n"
        f"Protein  : {target_p}g minimum\n"
        f"Fat      : ≤{max_fat_g}g (25% of calories)\n"
        f"Carbs    : ≤{max_carb_g}g (50% of calories)\n"
        f"Budget   : ₹{min_budget}–₹{budget} (spend 90–100%)\n\n"
        f"── MEAL BREAKDOWN ──\n"
        f"Breakfast : {b_kcal} kcal | ₹{b_bud}\n"
        f"Snack     : {s_kcal} kcal | ₹{s_bud}\n"
        f"Lunch     : {l_kcal} kcal | ₹{l_bud}\n"
        f"Dinner    : {d_kcal} kcal | ₹{d_bud}\n\n"
        f"Follow the 5-step nutritionist workflow in your instructions. "
        f"Run the STEP 5 self-check and fix any FAIL before outputting. "
        f"Output ONLY the JSON object."
    )


# ──────────────────────────────────────────────────────────────────────────────
# Gemini API call
# ──────────────────────────────────────────────────────────────────────────────
async def _call_gemini_api(prompt: str) -> str:
    """Call Gemini 2.5 Flash (thinking model — best free option for math-heavy tasks)."""
    client = _get_gemini_client()
    if not client:
        raise ValueError("Gemini API key is not configured.")

    # Gemini 2.5 Flash has built-in thinking — much better at calorie math
    MODELS_TO_TRY = [
        "gemini-2.5-flash-preview-04-17",  # Best free: thinking model
        "gemini-2.0-flash",                # Fast fallback
        "gemini-1.5-flash",                # Last resort
    ]

    last_error = None
    for model_name in MODELS_TO_TRY:
        try:
            print(f"[Gemini] Trying {model_name}...")
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config={
                    "system_instruction": BUDGET_SYSTEM_PROMPT,
                    "temperature": 0.1,
                    "max_output_tokens": 8000,
                }
            )
            if response.text:
                print(f"[Gemini] Success with {model_name}")
                return response.text
        except Exception as e:
            print(f"[Gemini] {model_name} failed: {e}")
            last_error = e
            continue

    raise ValueError(f"All Gemini models failed. Last error: {last_error}")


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
    Nutritionist-safe calorie enforcer.
    Rules:
      - If plan is within ±12%: do nothing.
      - If over target: do nothing (slightly over is fine).
      - If under by ≤35%: proportionally scale each meal (increase portions).
      - If under by >35%: add one 'Extra Rice & Dal' snack to bridge gap.
        - PRIMARY filler: cooked rice (130 kcal/100g) — cheap, neutral macro profile.
        - SECONDARY filler: cooked dal (105 kcal/100g) — adds protein too.
        - PEANUTS: max 30g ever (high fat, not suitable in large amounts).
    """
    target_kcal = request.nutrition_goals.calories
    budget = request.budget or 180.0

    if target_kcal <= 0 or not meals:
        return meals

    current_kcal = sum(m.get("nutrition", {}).get("calories", 0) for m in meals)
    current_cost = sum(m.get("estimated_cost", 0) for m in meals)
    gap = target_kcal - current_kcal
    tolerance = target_kcal * 0.12  # ±12% is acceptable

    print(f"[ENFORCER] Current: {current_kcal} kcal | Target: {target_kcal} kcal | Gap: {gap:.0f} kcal")

    # Within tolerance or over target → return as-is
    if abs(gap) <= tolerance or gap < 0:
        print(f"[ENFORCER] Within tolerance or over target. No correction.")
        return meals

    budget_remaining = max(budget - current_cost, 0)
    gap_pct = gap / target_kcal

    # ── Strategy A: Scale portions proportionally (for moderate gaps ≤35%) ──
    if gap_pct <= 0.35:
        scale = target_kcal / max(current_kcal, 1)
        print(f"[ENFORCER] Strategy A — scaling meals ×{scale:.2f}")
        scaled = []
        for m in meals:
            n = m.get("nutrition", {})
            s = dict(m)
            s["nutrition"] = {
                "calories": int(n.get("calories", 0) * scale),
                "protein":  int(n.get("protein",  0) * scale),
                "carbs":    int(n.get("carbs",    0) * scale),
                "fat":      int(n.get("fat",      0) * scale),
            }
            s["estimated_cost"] = round(m.get("estimated_cost", 0) * scale, 2)
            s["ingredients"] = list(m.get("ingredients", [])) + [
                f"[Portions scaled ×{scale:.1f} to reach {target_kcal} kcal target]"
            ]
            scaled.append(s)
        return scaled

    # ── Strategy B: Inject a balanced rice + dal top-up (for large gaps >35%) ──
    print(f"[ENFORCER] Strategy B — injecting rice+dal top-up for {gap:.0f} kcal gap")

    # Nutritional constants (per 100g cooked)
    RICE  = {"kcal": 130, "p": 3,  "c": 28, "f": 0.3, "cost_per_100g": 1.5}  # cheapest kcal
    DAL   = {"kcal": 105, "p": 7,  "c": 18, "f": 1.0, "cost_per_100g": 3.0}  # adds protein
    PNUT  = {"kcal": 567, "p": 26, "c": 16, "f": 49,  "cost_per_100g": 16.0} # max 30g

    topup_items = []
    remaining_gap = gap
    remaining_budget = budget_remaining

    # 1. Add peanuts first — but HARD CAP at 30g (health limit)
    if remaining_budget >= 5 and remaining_gap > 100:
        pnut_g = min(30.0, (remaining_gap / PNUT["kcal"]) * 100)
        pnut_g = min(pnut_g, (remaining_budget / PNUT["cost_per_100g"]) * 100)
        if pnut_g >= 10:
            pnut_g = round(pnut_g)
            topup_items.append({
                "item": "Peanuts (roasted)", "g": pnut_g,
                "kcal": round(pnut_g / 100 * PNUT["kcal"]),
                "p": round(pnut_g / 100 * PNUT["p"]),
                "c": round(pnut_g / 100 * PNUT["c"]),
                "f": round(pnut_g / 100 * PNUT["f"]),
                "cost": round(pnut_g / 100 * PNUT["cost_per_100g"], 1),
            })
            remaining_gap -= topup_items[-1]["kcal"]
            remaining_budget -= topup_items[-1]["cost"]

    # 2. Fill remainder with Dal (adds protein too)
    if remaining_gap > 80 and remaining_budget >= 3:
        dal_g = min(
            (remaining_gap * 0.3 / DAL["kcal"]) * 100,  # 30% of gap from dal
            (remaining_budget * 0.4 / DAL["cost_per_100g"]) * 100,
            200.0  # max 200g dal
        )
        if dal_g >= 50:
            dal_g = round(dal_g)
            topup_items.append({
                "item": "Cooked Moong Dal", "g": dal_g,
                "kcal": round(dal_g / 100 * DAL["kcal"]),
                "p": round(dal_g / 100 * DAL["p"]),
                "c": round(dal_g / 100 * DAL["c"]),
                "f": round(dal_g / 100 * DAL["f"]),
                "cost": round(dal_g / 100 * DAL["cost_per_100g"], 1),
            })
            remaining_gap -= topup_items[-1]["kcal"]
            remaining_budget -= topup_items[-1]["cost"]

    # 3. Fill the rest with cooked rice (primary calorie vehicle)
    if remaining_gap > 50 and remaining_budget >= 2:
        rice_g = min(
            (remaining_gap / RICE["kcal"]) * 100,
            (remaining_budget / RICE["cost_per_100g"]) * 100,
            600.0  # max 600g cooked rice (reasonable for high-cal targets)
        )
        if rice_g >= 50:
            rice_g = round(rice_g)
            topup_items.append({
                "item": "Cooked Rice", "g": rice_g,
                "kcal": round(rice_g / 100 * RICE["kcal"]),
                "p": round(rice_g / 100 * RICE["p"]),
                "c": round(rice_g / 100 * RICE["c"]),
                "f": round(rice_g / 100 * RICE["f"]),
                "cost": round(rice_g / 100 * RICE["cost_per_100g"], 1),
            })

    if not topup_items:
        print("[ENFORCER] Not enough budget to add top-up items.")
        return meals

    total_topup_kcal = sum(i["kcal"] for i in topup_items)
    total_topup_cost = sum(i["cost"] for i in topup_items)
    total_topup_p    = sum(i["p"]    for i in topup_items)
    total_topup_c    = sum(i["c"]    for i in topup_items)
    total_topup_f    = sum(i["f"]    for i in topup_items)

    ingredient_strings = [
        f"{i['g']}g {i['item']} — ₹{i['cost']} ({i['kcal']} kcal, {i['p']}g P)"
        for i in topup_items
    ]

    topup_meal = {
        "name": "Extra Meal (Rice & Dal Boost)",
        "type": "snack",
        "ingredients": ingredient_strings,
        "nutrition": {
            "calories": int(total_topup_kcal),
            "protein":  int(total_topup_p),
            "carbs":    int(total_topup_c),
            "fat":      int(total_topup_f),
        },
        "estimated_cost": round(total_topup_cost, 2),
        "preparation_time": 5,
        "description": (
            f"Added to bridge a {int(gap)} kcal gap. "
            f"Rice and dal are used as the primary calorie source — "
            f"balanced macros, low fat, budget-friendly."
        ),
    }
    print(f"[ENFORCER] Top-up: +{int(total_topup_kcal)} kcal via {[i['item'] for i in topup_items]}")
    return list(meals) + [topup_meal]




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
