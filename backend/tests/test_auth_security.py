import os
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

def test_auth_bypass_when_secret_unset():
    # Ensure SUPABASE_JWT_SECRET is empty/unset
    old_secret = os.environ.get("SUPABASE_JWT_SECRET")
    os.environ["SUPABASE_JWT_SECRET"] = ""
    try:
        response = client.get("/api/meal-plans", headers={"Authorization": "Bearer arbitrary-token"})
        assert response.status_code == 500
        data = response.json()
        assert "Server configuration error" in data.get("detail", "")
    finally:
        if old_secret is not None:
            os.environ["SUPABASE_JWT_SECRET"] = old_secret
        else:
            os.environ.pop("SUPABASE_JWT_SECRET", None)
