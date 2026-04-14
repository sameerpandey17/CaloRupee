import sys
import os

# Add the backend directory to sys.path so we can import app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.services.ai_service import BUDGET_SYSTEM_PROMPT

print("-" * 50)
print("PROMPT VERIFICATION")
print("-" * 50)
print(f"System Prompt Length: {len(BUDGET_SYSTEM_PROMPT)} characters")
print(f"Estimated Tokens (chars / 4): {len(BUDGET_SYSTEM_PROMPT) / 4:.0f}")
print("-" * 50)
# Print a bit of it to be sure
# print(BUDGET_SYSTEM_PROMPT[:500])
