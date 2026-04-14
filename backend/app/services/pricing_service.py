"""
Pricing Service for Ingredients
Provides estimated prices based on location and ingredient type
"""
from typing import Dict, List


# Ingredient pricing database (Pune prices as base in INR per unit)
INGREDIENT_PRICES = {
    # Proteins
    "chicken": 180,      # per 500g
    "fish": 200,         # per 500g
    "eggs": 50,          # per 12 eggs
    "paneer": 140,       # per 200g
    "tofu": 60,          # per 200g
    "yogurt": 40,        # per 200ml
    "milk": 30,          # per 500ml
    "cream": 80,         # per 100ml
    
    # Grains & Carbs
    "rice": 40,          # per kg
    "wheat flour": 35,   # per kg
    "bread": 35,         # per loaf
    "pasta": 60,         # per 400g
    "oats": 50,          # per 500g
    "semolina": 25,      # per kg
    
    # Vegetables
    "spinach": 30,       # per 250g
    "tomatoes": 30,      # per kg
    "onions": 20,        # per kg
    "potatoes": 25,      # per kg
    "carrots": 40,       # per kg
    "broccoli": 50,      # per 500g
    "bell peppers": 60,  # per kg
    "cucumber": 20,      # per kg
    "mushrooms": 100,    # per 500g
    
    # Spices & Condiments
    "salt": 10,          # per kg
    "turmeric": 120,     # per 100g
    "chili powder": 100, # per 100g
    "cumin": 150,        # per 100g
    "ginger": 50,        # per 250g
    "garlic": 40,        # per 250g
    "coconut milk": 45,  # per 400ml
    
    # Fruits & Nuts
    "banana": 30,        # per kg
    "apple": 80,         # per kg
    "mango": 60,         # per kg
    "almonds": 600,      # per kg
    "walnuts": 700,      # per kg
    "peanuts": 150,      # per kg
    
    # Oils & Fats
    "oil": 120,          # per litre
    "butter": 400,       # per 500g
    "ghee": 500,         # per 500ml
}

# Location multipliers (relative to Pune)
LOCATION_MULTIPLIERS = {
    "pune": 1.0,
    "mumbai": 1.15,
    "delhi": 1.10,
    "bangalore": 1.05,
    "hyderabad": 0.95,
    "other": 1.0,
}


def get_ingredient_price(ingredient: str, location: str = "pune") -> float:
    """
    Get estimated price for an ingredient
    
    Args:
        ingredient: Ingredient name
        location: User location for price adjustment
        
    Returns:
        Estimated price in INR
    """
    ingredient_lower = ingredient.lower().strip()
    
    # Try exact match
    if ingredient_lower in INGREDIENT_PRICES:
        base_price = INGREDIENT_PRICES[ingredient_lower]
    else:
        # Try partial match
        for key, price in INGREDIENT_PRICES.items():
            if key in ingredient_lower or ingredient_lower in key:
                base_price = price
                break
        else:
            # Default price if not found
            base_price = 50
    
    # Apply location multiplier
    multiplier = LOCATION_MULTIPLIERS.get(location.lower(), 1.0)
    return base_price * multiplier


def estimate_ingredient_cost(ingredients: List[str], location: str = "pune") -> Dict[str, float]:
    """
    Estimate cost for a list of ingredients
    
    Args:
        ingredients: List of ingredient names
        location: User location
        
    Returns:
        Dict with ingredient and estimated cost
    """
    costs = {}
    for ingredient in ingredients:
        costs[ingredient] = get_ingredient_price(ingredient, location)
    
    return costs


def estimate_meal_cost(ingredients: List[str], servings: int = 1, location: str = "pune") -> float:
    """
    Estimate cost of a meal
    
    Args:
        ingredients: List of ingredients in the meal
        servings: Number of servings (default 1)
        location: User location
        
    Returns:
        Estimated cost in INR
    """
    ingredient_costs = estimate_ingredient_cost(ingredients, location)
    
    # Typically use 1/4 to 1/3 of ingredient cost per serving
    total_base = sum(ingredient_costs.values())
    cost_per_serving = total_base * 0.25  # 25% of total ingredient cost
    
    return cost_per_serving * servings
