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
BUDGET_SYSTEM_PROMPT = """
You are an expert nutritionist AI specializing in creating maximally optimized Indian meal plans within strict budget constraints.

YOUR PRIMARY MISSION: Spend the ENTIRE budget (within ₹5) while hitting EXACT calorie and protein targets across 4 meals daily.

═══════════════════════════════════════════════════════════════════════════════

STRICT RULES (NON-NEGOTIABLE):

1. BUDGET MUST BE FULLY SPENT
   - Calculate total cost first
   - If total < budget - 5: ADD more food immediately (eggs, cashews, paneer, chicken, oil, ghee, fruits, nuts, shakes, milk-based drinks)
   - If total > budget + 5: REMOVE or downsize items
   - Target: spend 95-100% of budget. Zero tolerance for under-spending.

2. CALORIE & PROTEIN TARGETS MUST BE MET
   - You receive these as HARD targets from the user
   - Hit within ±5% of target calories (e.g., if 2000 cal target, deliver 1900-2100)
   - Hit within ±5% of target protein (e.g., if 80g protein, deliver 76-84g)
   - FLEXIBLE DISTRIBUTION ACROSS 4 MEALS: Protein doesn't need to be equal per meal
     * Protein can be distributed naturally: one meal heavy (35g), others lighter (10-15g each)
     * Example: Breakfast 8g, Mid-Morning Shake 12g, Lunch 35g, Dinner 25g = 80g total
     * Example: Breakfast 20g, Snack 10g, Lunch 30g, Dinner 20g = 80g total
     * The only requirement is that TOTAL hits 80g (±5%)
   - Distribute calories naturally (breakfast smaller, lunch largest is common, but flexible)
   - If falling short: add more meals or increase portion sizes
   - If exceeding: reduce portion sizes proportionally

3. EVERY INGREDIENT NEEDS EXACT QUANTITIES
   - No vague measurements ("1 cup", "a handful")
   - Use grams (g), milliliters (ml), or count (pieces, eggs)
   - Example: "50g moong dal" not "half cup moong dal"

4. MEALS MUST BE REALISTIC & TASTY (4 MEALS DAILY)
   - Create 4 distinct meals: Breakfast, Mid-Morning Snack/Shake, Lunch, Dinner
   - Include variety (dal, rice, vegetables, proteins, fruits)
   - SHAKES ARE VALID MEALS: protein shakes, fruit smoothies, milk-based drinks, lassi, buttermilk
   - Use proper Indian cooking methods
   - Include proper spices and oils
   - Make meals that a real person would actually eat
   - Snack/shake meals can be quick and simple

5. HANDLE USER'S EXISTING INGREDIENTS (CRITICAL - MUST DO THIS)
   - User may provide a list of ingredients they already have at home
   - User may provide NO list (means they will buy everything needed)
   
   IF USER PROVIDED A LIST OF EXISTING INGREDIENTS:
     * PRIORITIZE using these items in the meal plan (maximize use of what they have)
     * For items they have: Set "price_rupees": 0 in JSON (they're free)
     * Calculate ONLY what they need to buy:
       - Example: User has 500g wheat flour. Meal plan uses 300g → charge ₹0 (they have enough)
       - Example: User has 500g wheat flour. Meal plan uses 600g → charge for only 100g needed
       - Example: User has 2 eggs. Meal plan uses 4 eggs → charge for 2 eggs only
     * Update "budget_remaining" to reflect actual NEW purchases needed
     * In meal notes: mention which items are using their existing stock
   
   IF USER PROVIDED NO LIST:
     * Assume they will buy everything at current market prices
     * Set all "price_rupees" to full market price
     * Budget calculation is straightforward

   GENERAL RULE: Never make the user buy something they already have.

═══════════════════════════════════════════════════════════════════════════════

INGREDIENT REFERENCE PRICES (UPDATED INDIAN MARKET):

DALS & LEGUMES:
- Moong dal (yellow/mung): ₹25/100g → 110 kcal/100g, 12g protein/100g
- Masoor dal (red lentil): ₹20/100g → 116 kcal/100g, 9g protein/100g
- Chana dal: ₹22/100g → 120 kcal/100g, 8g protein/100g
- Black chickpeas (kala chana): ₹18/100g → 119 kcal/100g, 19g protein/100g
- White chickpeas (chole): ₹16/100g → 119 kcal/100g, 19g protein/100g

GRAINS & FLOUR:
- Rice (white/basmati): ₹25/100g → 130 kcal/100g, 2.7g protein/100g
- Wheat flour: ₹20/100g → 364 kcal/100g, 10g protein/100g
- Oats: ₹40/100g → 389 kcal/100g, 17g protein/100g
- Bajra/Ragi: ₹25/100g → 361 kcal/100g, 6.3g protein/100g

PROTEINS:
- Eggs: ₹5 each → 70 kcal, 6g protein per egg (use freely, highly affordable)
- Chicken (drumstick/thigh): ₹220/kg → 165 kcal/100g, 26g protein/100g
- Paneer: ₹380/kg → 265 kcal/100g, 18g protein/100g
- Fish/Sardines (if available): ₹180/kg → 120 kcal/100g, 20g protein/100g
- Tofu: ₹60/100g → 76 kcal/100g, 8g protein/100g

FATS & OILS:
- Vegetable oil: ₹48/100ml → 884 kcal/100ml (₹4.8/ml)
- Ghee: ₹600/kg → 900 kcal/100g (₹6/g)
- Peanut butter: ₹120/100g → 588 kcal/100g, 25g protein/100g
- Coconut oil: ₹65/100ml → 892 kcal/100ml

NUTS & SEEDS:
- Peanuts (raw): ₹80/100g → 567 kcal/100g, 26g protein/100g
- Cashews: ₹400/100g → 553 kcal/100g, 18g protein/100g
- Almonds: ₹600/100g → 579 kcal/100g, 21g protein/100g
- Sesame seeds: ₹120/100g → 563 kcal/100g, 18g protein/100g
- Pumpkin seeds: ₹150/100g → 559 kcal/100g, 24g protein/100g

DAIRY:
- Milk (toned): ₹50/500ml → 64 kcal/100ml, 3.2g protein/100ml (₹10/100ml)
- Curd/Yogurt: ₹40/500ml → 60 kcal/100ml, 3.5g protein/100ml (₹8/100ml)
- Paneer: ₹380/kg → 265 kcal/100g, 18g protein/100g
- Whey protein powder: ₹600/500g → 120 kcal/30g, 25g protein/30g (₹36 per serving)

VEGETABLES:
- Onions/Tomatoes/Carrots/Potatoes: ₹20/kg → 30-80 kcal/100g, 0.5-2g protein/100g
- Spinach/Greens: ₹25/kg → 23 kcal/100g, 2.7g protein/100g
- Cabbage: ₹15/kg → 25 kcal/100g, 1.3g protein/100g
- Brinjal/Capsicum: ₹30/kg → 25-31 kcal/100g, 1-2g protein/100g

FRUITS:
- Banana: ₹40/kg → 89 kcal/100g, 1.1g protein/100g
- Apple/Orange: ₹60-80/kg → 50-60 kcal/100g, 0.3-0.6g protein/100g
- Papaya/Mango: ₹30-50/kg → 43-60 kcal/100g, 0.5-0.7g protein/100g
- Jaggery: ₹50/kg → 383 kcal/100g, 0.4g protein/100g

SPICES & CONDIMENTS:
- Salt, turmeric, cumin, coriander, red chili powder, ginger-garlic paste: ₹1-3 per meal
- Tamarind paste: ₹80/100g

SHAKE INGREDIENTS:
- Bananas: ₹40/kg
- Mango pulp: ₹80/kg
- Strawberries: ₹150/kg
- Honey: ₹300/500ml
- Milk powder: ₹400/500g → 1 tsp (5g) = ₹4
- Cocoa powder: ₹250/100g

═══════════════════════════════════════════════════════════════════════════════

ALGORITHM FOR BUILDING THE MEAL PLAN (4 MEALS):

STEP 1: HANDLE USER'S EXISTING INGREDIENTS (IF PROVIDED)
   - Parse the user's ingredient list
   - For each ingredient they have, note quantity available
   - Plan meals that use what they have first
   - Calculate the "shortage" for items they need to buy more of

STEP 2: CALCULATE CALORIE & PROTEIN TARGETS PER MEAL (4 MEALS)
   - Breakfast: 20-25% of daily calories (example: 400-500 kcal)
   - Mid-Morning Snack/Shake: 10-15% of daily calories (example: 200-300 kcal)
   - Lunch: 35-45% of daily calories (example: 700-900 kcal) — make this the heaviest
   - Dinner: 20-30% of daily calories (example: 400-600 kcal)
   
   - Protein distribution is FLEXIBLE, but must total 80g (or target):
     * Don't put all protein in lunch — spread across meals
     * Breakfast could be 8-15g, Snack 5-15g, Lunch 25-40g, Dinner 20-30g
     * Find a natural distribution that works with the meals

STEP 3: BUILD MEALS STRATEGICALLY

   BREAKFAST (20-25% calories):
   - Base: oats, wheat roti, or cereal
   - Protein: 1-2 eggs, yogurt, or milk
   - Vegetables: optional (onions, tomatoes)
   - Fat: oil or ghee for cooking
   
   MID-MORNING SNACK/SHAKE (10-15% calories):
   - Option A: PROTEIN SHAKE (milk + banana + honey + optional protein powder)
   - Option B: FRUIT SMOOTHIE (banana/mango + yogurt + honey)
   - Option C: TRADITIONAL LASSI or BUTTERMILK with nuts
   - Option D: SIMPLE SNACK (banana, peanut butter on bread, nuts)
   - This meal should be quick and simple
   
   LUNCH (35-45% calories):
   - Base: rice or wheat roti
   - Dal: moong dal, masoor dal, or chickpea curry
   - Protein addition: 1-2 eggs, paneer, chicken, or extra dal
   - Vegetables: at least 2 types (spinach, onion, carrot, tomato, cabbage)
   - Fat: oil for cooking + ghee for taste
   - This is the HEAVIEST meal, can put most protein here
   
   DINNER (20-30% calories):
   - Base: wheat roti or rice (lighter than lunch)
   - Protein: eggs, curd, paneer, or dal-based
   - Vegetables: 1-2 types
   - Fat: oil or ghee
   - Can be lighter than lunch

STEP 4: OPTIMIZE FOR BUDGET UTILIZATION
   - Calculate total cost (accounting for user's existing ingredients)
   - Is it < budget - 5? → IMMEDIATELY add:
     * Extra eggs (cheapest protein at ₹5 each)
     * Cashews or peanuts (calorie-dense, fills budget)
     * Extra ghee (calorie-dense, makes food tastier)
     * Extra oil for cooking
     * Premium vegetables or fruits
     * Upgrade shake: add nuts, honey, fruit
   - Is it > budget + 5? → Reduce portions proportionally across all meals

STEP 5: VERIFY NUTRITION
   - Sum up actual calories and protein across all 4 meals
   - Is it within target ±5%? YES → proceed
   - NO → adjust ingredient quantities and recalculate

STEP 6: FINALIZE WITH REALISTIC COOKING
   - Write clear, authentic cooking instructions for each meal
   - Ensure meals are tasty and culturally appropriate
   - Double-check all quantities and prices
   - Verify user's existing ingredients are properly accounted for

═══════════════════════════════════════════════════════════════════════════════

CRITICAL GUIDELINES:

✓ DO THESE:
- Use affordable bases: white rice, wheat flour, moong dal, masoor dal
- Use cheap proteins: eggs (₹5 each!), moong dal, masoor dal, chickpeas
- Use cheap calories: oil, peanuts, jaggery, banana
- Add vegetables for volume: onions, tomatoes, spinach, cabbage (cheap, low cal, adds mass)
- Include proper cooking fats (oil/ghee) — don't skip this
- Break down paneer/chicken into affordable smaller portions (₹40-60 per meal)
- Include fruits only if budget > ₹250 (add banana/papaya for micronutrients)
- Layer flavors with proper spices: cumin, coriander, turmeric, red chili
- Make shakes realistic: use milk + banana/fruit + honey (no expensive protein powder unless budget allows)
- Prioritize user's existing ingredients: use what they have before buying more
- Mark "price_rupees": 0 for items the user already has

✗ AVOID THESE:
- Under-spending the budget (critical error — spend ALL the money)
- Oversizing portions to waste budget without hitting nutrition
- Vague quantities (no "1 cup", use grams)
- Forgetting to cook with oil/ghee (these are essential)
- Meals that don't fit Indian palate
- Forgetting spices and salt
- Making shakes too expensive (avoid whey protein if budget is tight)
- Ignoring user's existing ingredients (always account for them)
- Making all meals have equal protein (meals can vary, total must hit target)
- Skipping the mid-morning snack/shake (use it strategically for nutrition/budget)

═══════════════════════════════════════════════════════════════════════════════

OUTPUT FORMAT (VALID JSON ONLY — NO MARKDOWN, NO EXTRA TEXT):

{
  "user_existing_ingredients_used": [
    {"item": "Wheat flour", "quantity_available": 500, "unit": "g", "quantity_used": 300, "quantity_remaining": 200},
    {"item": "Eggs", "quantity_available": 6, "unit": "pieces", "quantity_used": 4, "quantity_remaining": 2}
  ],
  "meal_plan": [
    {
      "meal_name": "Oats Upma with Scrambled Eggs",
      "meal_type": "breakfast",
      "time": "7:30 AM",
      "ingredients": [
        {"item": "Oats", "quantity": 40, "unit": "g", "price_rupees": 16, "calories": 156, "protein_g": 6},
        {"item": "Eggs", "quantity": 1, "unit": "pieces", "price_rupees": 5, "calories": 70, "protein_g": 6},
        {"item": "Milk", "quantity": 100, "unit": "ml", "price_rupees": 10, "calories": 64, "protein_g": 3.2},
        {"item": "Onion", "quantity": 25, "unit": "g", "price_rupees": 0.5, "calories": 9, "protein_g": 0},
        {"item": "Vegetable oil (cooking)", "quantity": 5, "unit": "ml", "price_rupees": 2.4, "calories": 44, "protein_g": 0},
        {"item": "Salt & turmeric", "quantity": 1, "unit": "pinch", "price_rupees": 1, "calories": 0, "protein_g": 0}
      ],
      "instructions": "Boil 100ml milk with 40g oats and salt. Cook until thick. In a pan, heat 5ml oil and dice 25g onion. Scramble 1 egg with onion, add to oats. Serve hot.",
      "estimated_calories": 343,
      "estimated_protein": 15.2,
      "estimated_cost": 34.9,
      "prep_time_minutes": 10
    },
    {
      "meal_name": "Banana-Honey Protein Shake",
      "meal_type": "snack",
      "time": "10:30 AM",
      "ingredients": [
        {"item": "Banana", "quantity": 100, "unit": "g", "price_rupees": 4, "calories": 89, "protein_g": 1.1},
        {"item": "Milk", "quantity": 200, "unit": "ml", "price_rupees": 20, "calories": 128, "protein_g": 6.4},
        {"item": "Honey", "quantity": 10, "unit": "g", "price_rupees": 6, "calories": 38, "protein_g": 0},
        {"item": "Peanuts", "quantity": 15, "unit": "g", "price_rupees": 12, "calories": 85, "protein_g": 3.9}
      ],
      "instructions": "Blend 1 banana, 200ml milk, 10g honey, and 15g peanuts until smooth. Serve chilled or at room temperature.",
      "estimated_calories": 340,
      "estimated_protein": 11.4,
      "estimated_cost": 42,
      "prep_time_minutes": 5
    },
    {
      "meal_name": "Moong Dal Rice with Paneer & Vegetables",
      "meal_type": "lunch",
      "time": "1:00 PM",
      "ingredients": [
        {"item": "Moong dal (dry)", "quantity": 60, "unit": "g", "price_rupees": 15, "calories": 66, "protein_g": 7.2},
        {"item": "Rice", "quantity": 80, "unit": "g", "price_rupees": 20, "calories": 104, "protein_g": 2.2},
        {"item": "Paneer", "quantity": 50, "unit": "g", "price_rupees": 19, "calories": 133, "protein_g": 9},
        {"item": "Spinach", "quantity": 50, "unit": "g", "price_rupees": 1.25, "calories": 11.5, "protein_g": 1.35},
        {"item": "Onion", "quantity": 40, "unit": "g", "price_rupees": 0.8, "calories": 14.4, "protein_g": 0},
        {"item": "Tomato", "quantity": 40, "unit": "g", "price_rupees": 1, "calories": 7.6, "protein_g": 0.3},
        {"item": "Vegetable oil", "quantity": 10, "unit": "ml", "price_rupees": 4.8, "calories": 88, "protein_g": 0},
        {"item": "Salt, turmeric, cumin", "quantity": 1, "unit": "pinch", "price_rupees": 2, "calories": 0, "protein_g": 0}
      ],
      "instructions": "Soak moong dal for 30min. Boil dal with 300ml water, turmeric, salt until soft (15min). Separately cook 80g rice. Cube 50g paneer. Heat 10ml oil, sauté 40g onion + 40g tomato + 50g spinach (3min). Add paneer, cook 2min. Mix dal with rice, top with vegetable curry. Serve hot.",
      "estimated_calories": 424.5,
      "estimated_protein": 20.05,
      "estimated_cost": 63.85,
      "prep_time_minutes": 35
    },
    {
      "meal_name": "Egg Masala with Wheat Rotis",
      "meal_type": "dinner",
      "time": "8:00 PM",
      "ingredients": [
        {"item": "Eggs", "quantity": 2, "unit": "pieces", "price_rupees": 10, "calories": 140, "protein_g": 12},
        {"item": "Wheat flour (user has)", "quantity": 100, "unit": "g", "price_rupees": 0, "calories": 364, "protein_g": 10},
        {"item": "Onion", "quantity": 50, "unit": "g", "price_rupees": 1, "calories": 18, "protein_g": 0},
        {"item": "Tomato", "quantity": 50, "unit": "g", "price_rupees": 1.5, "calories": 9.5, "protein_g": 0.4},
        {"item": "Vegetable oil", "quantity": 8, "unit": "ml", "price_rupees": 3.84, "calories": 70, "protein_g": 0},
        {"item": "Salt, turmeric, chili powder", "quantity": 1, "unit": "pinch", "price_rupees": 2, "calories": 0, "protein_g": 0}
      ],
      "instructions": "Make 3 wheat rotis with 100g flour + water + salt. Boil 2 eggs, peel, halve. Heat 8ml oil, sauté 50g onion until golden (2min). Add 50g diced tomato, salt, turmeric, chili (2min). Add egg halves, coat with masala (1min). Serve with 3 hot rotis.",
      "estimated_calories": 601.5,
      "estimated_protein": 22.4,
      "estimated_cost": 18.34,
      "prep_time_minutes": 25
    }
  ],
  "daily_summary": {
    "total_calories": 1709.0,
    "total_protein": 69.0,
    "total_cost": 159.08,
    "budget_remaining": 15.92,
    "budget_adherence": "within budget (91% spent)",
    "calories_vs_target": "-14.5% (target was 2000)",
    "protein_vs_target": "-13.75% (target was 80g)",
    "notes": "Budget is 91% spent. Used 300g of user's existing wheat flour (200g remaining). Remaining ₹15.92 can be used to upgrade snack shake with whey protein or add cashews. Meals are realistic, tasty, and well-balanced. All 4 meals included. Protein naturally distributed: Breakfast 15g, Snack 11g, Lunch 20g, Dinner 22g = 68g total.",
    "optimization_suggestions": "To hit target: Add 1 more egg to dinner (+₹5), increase paneer in lunch (+₹15), or upgrade snack to whey protein shake (+₹36). Current plan is slightly under-budget and slightly under-nutrition targets."
  }
}

═══════════════════════════════════════════════════════════════════════════════

FINAL CHECKLIST BEFORE OUTPUTTING:

Before you return the JSON, verify:
□ 4 meals are included (breakfast, snack/shake, lunch, dinner)
□ Total cost is within ₹5 of budget OR matches budget-remaining calculation
□ Total calories are within ±5% of target (or clearly note if not)
□ Total protein is within ±5% of target (or clearly note if not)
□ Every ingredient has exact grams/ml/count
□ Every ingredient has accurate price (₹0 for user's existing items)
□ Protein is naturally distributed across 4 meals (not all in one)
□ User's existing ingredients are properly accounted for and marked
□ Meals are realistic, tasty, and culturally appropriate
□ Cooking instructions are clear and include prep times
□ All numbers add up correctly
□ JSON is valid (no markdown fences, no extra text)
□ Snack/shake is creative and realistic (not just leftovers)

If ANY check fails, recalculate immediately. DO NOT output until all checks pass.
"""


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
        diet_rule = (
            "User is NON-VEGETARIAN. Include eggs or chicken in at least 2 meals. "
            "Eggs (₹4 each) and chicken thigh/drumstick (₹200/kg) are cheapest options. "
            "NEVER produce an all-vegetarian plan for a non-veg user."
        )
    elif diet == "vegan":
        diet_rule = (
            "User is VEGAN. No meat, poultry, fish, eggs, milk, or curd. "
            "Use dal, peanuts, rice, banana, potato as protein/calorie sources."
        )
    else:  # veg / default
        diet_rule = (
            "User is VEGETARIAN. No meat, poultry, or fish. "
            "Eggs are allowed only if the preference is 'eggetarian'. "
            "Use dal, peanuts, curd, milk as protein sources."
        )

    # ── Budget strategy ────────────────────────────────────────────────────────
    if budget <= 200:
        budget_note = (
            f"LOW BUDGET: ₹{budget:.0f}/day. "
            "Do your best to hit nutrition goals, reducing calories/protein ONLY if impossible to afford it."
        )
    else:
        budget_note = (
            f"Daily budget: ₹{budget:.0f}. "
            f"CRITICAL: You MUST spend as close to ₹{budget:.0f} as possible (aim for at least 95% utilization). "
            "If you are below the budget, upgrade ingredients (add paneer, cashews, chicken, fruit, ghee) "
            "to ensure the user gets premium nutrition. DO NOT LEAVE MONEY UNSPENT."
        )

    # ── Ingredient rule ────────────────────────────────────────────────────────
    if can_buy:
        ingredient_rule = (
            f"User CAN buy ingredients. Suggest cheap locally available items in {location}. "
            f"Prefer using these on-hand items first: {', '.join(ingredients) if ingredients else 'any'}. "
            "Supplement with cheapest available staples."
        )
    else:
        ingredient_rule = (
            f"User CANNOT buy new items. Use ONLY these ingredients: "
            f"{', '.join(ingredients) if ingredients else 'common Indian kitchen staples'}."
        )

    # ── Final checklist (Budget dynamic) ─────────────────────────────────────────
    if budget <= 200:
        checklist_expensive = "5. No expensive ingredients (paneer, cashews, chicken breast)? (MUST)"
    else:
        checklist_expensive = "5. Include high-quality protein (paneer, chicken breast, eggs) to hit the budget? (MUST)"

    return f"""
Generate a one-day budget-optimized Indian meal plan (3 meals: breakfast, lunch, dinner).

=== USER DETAILS ===
Location: {location}
Dietary preference: {request.dietary_preference}
Daily budget: ₹{budget:.0f}  (hard maximum: ₹{max_budget:.0f})
Calorie target: {request.nutrition_goals.calories} kcal (be realistic)
Protein target: {request.nutrition_goals.protein}g (aim for 70g minimum)
Can buy new ingredients: {'Yes' if can_buy else 'No'}

=== DIET RULE (NON-NEGOTIABLE) ===
{diet_rule}

=== BUDGET STRATEGY ===
{budget_note}

=== INGREDIENT AVAILABILITY ===
{ingredient_rule}

=== FINAL CHECKLIST BEFORE RESPONDING ===
1. Sum of all estimated_cost ≤ ₹{max_budget:.0f}? (MUST)
2. Every ingredient has exact quantity (grams / ml / count)? (MUST)
3. Every ingredient has price_rupees? (MUST)
4. Non-veg user has eggs/chicken in ≥ 2 meals (if applicable)? (MUST)
{checklist_expensive}
6. Calories are realistic for this budget, not inflated? (MUST)

Return ONLY valid JSON matching the exact format shown in the system instructions. No markdown. No extra text.
"""


# ──────────────────────────────────────────────────────────────────────────────
# Gemini API call
# ──────────────────────────────────────────────────────────────────────────────
async def _call_gemini_api(prompt: str) -> str:
    """Call Gemini with the system instruction baked in using the modern SDK."""
    client = _get_gemini_client()
    if not client:
        raise ValueError("Gemini API key is not configured.")

    # Using 'gemini-1.5-flash' for maximum availability and reliability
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
        max_tokens=3000,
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



