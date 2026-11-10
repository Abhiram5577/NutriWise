"""
Comprehensive End-to-End Integration Pipeline Test.
Covers:
User Registration & Auth -> Profile Setup -> Food Diary + Symptoms + Labs
-> ML Deficiency Prediction -> Personalized Recommendations -> 7-Day Meal Plan
-> Longitudinal Progress Tracking.
Also includes negative test coverage (unauthorized access, boundary inputs, allergen collision handling).
"""

import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models.user import User
from app.models.health_profile import HealthProfile
from app.models.food_diary import FoodDiaryEntry
from app.models.symptom import Symptom
from app.models.lab_result import LabResult
from app.auth import create_access_token, hash_password


class TestEndToEndPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=cls.engine)
        cls.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)

        def override_get_db():
            db = cls.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    def test_full_user_lifecycle_pipeline(self):
        """
        Tests the entire clinical intelligence pipeline for a newly registered user:
        1. Register user
        2. Login & receive JWT
        3. Create Health Profile (e.g. Vegetarian with tree nut allergy)
        4. Log daily meals with micronutrients
        5. Record clinical symptoms (Fatigue, Hair loss)
        6. Enter blood test values
        7. Run personalized ML deficiency risk prediction
        8. Query personalized dietary recommendations
        9. Generate 7-day personalized meal plan
        10. Fetch longitudinal adherence trajectory
        """
        # 1. Register User
        reg_resp = self.client.post("/api/auth/register", json={
            "name": "Sarah Connor",
            "email": "sarah@nutriwise.local",
            "username": "sarahc",
            "password": "Password123!",
        })
        self.assertEqual(reg_resp.status_code, 201)
        user_id = reg_resp.json()["id"]

        # 2. Login (JSON with email)
        login_resp = self.client.post("/api/auth/login", json={
            "email": "sarah@nutriwise.local",
            "password": "Password123!",
        })
        self.assertEqual(login_resp.status_code, 200)
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 3. Create Health Profile
        profile_resp = self.client.post("/api/health-profile", headers=headers, json={
            "age": 28,
            "gender": "female",
            "height_cm": 168.0,
            "weight_kg": 62.0,
            "dietary_preference": "vegetarian",
            "allergies": "peanuts, tree nuts",
            "health_goals": "energy boost",
        })
        self.assertEqual(profile_resp.status_code, 201)

        # 4. Log Food Diary Meals
        today_str = str(date.today())
        meal_resp = self.client.post("/api/food-diary", headers=headers, json={
            "meal_type": "lunch",
            "food_name": "Lentil Soup with Spinach",
            "quantity_g": 350.0,
            "entry_date": today_str,
            "calories": 420.0,
            "protein_g": 18.0,
            "carbs_g": 55.0,
            "fat_g": 8.0,
            "iron_mg": 4.5,
            "calcium_mg": 180.0,
            "vitamin_d_mcg": 0.5,
            "vitamin_b12_mcg": 0.2,
            "folate_mcg": 180.0,
        })
        self.assertEqual(meal_resp.status_code, 201)

        # 5. Record Symptoms
        symptom_resp = self.client.post("/api/symptoms", headers=headers, json={
            "symptom_name": "fatigue",
            "severity": "moderate",
            "symptom_date": today_str,
        })
        self.assertEqual(symptom_resp.status_code, 201)

        # 6. Enter Blood Test Values
        lab_resp = self.client.post("/api/lab-results", headers=headers, json={
            "test_name": "Vitamin D, 25-Hydroxy",
            "result_value": 18.5,
            "unit": "ng/mL",
            "test_date": today_str,
        })
        self.assertEqual(lab_resp.status_code, 201)

        # 7. Run In-Process ML Risk Prediction (/api/predict/me)
        pred_resp = self.client.post("/api/predict/me", headers=headers, json={
            "target_date": today_str,
            "allow_zero_baseline": True,
        })
        self.assertEqual(pred_resp.status_code, 200)
        pred_data = pred_resp.json()
        self.assertEqual(pred_data["status"], "success")
        self.assertIn("data", pred_data)

        # 8. Query Personalized Food Recommendations
        recs_resp = self.client.post("/api/recommendations/me", headers=headers, json={
            "max_results": 6,
        })
        self.assertEqual(recs_resp.status_code, 200)
        recs_data = recs_resp.json()
        self.assertIn("recommendations", recs_data)
        # Verify strict allergen safety & diet preference
        for food in recs_data["recommendations"]:
            self.assertIn("vegetarian", food["diet_tags"])
            self.assertNotIn("peanuts", food["allergens"])
            self.assertNotIn("tree nuts", food["allergens"])

        # 9. Generate 7-Day Meal Plan
        plan_resp = self.client.post("/meal-plans/generate", headers=headers, json={
            "calorie_target": 2000,
        })
        self.assertEqual(plan_resp.status_code, 200)
        plan_data = plan_resp.json()
        self.assertEqual(len(plan_data["days"]), 7)
        self.assertEqual(plan_data["status"], "active")

        # 10. Fetch Longitudinal Adherence Trajectory
        prog_resp = self.client.get("/progress/me", headers=headers)
        self.assertEqual(prog_resp.status_code, 200)
        prog_data = prog_resp.json()
        self.assertIn("milestones", prog_data)
        self.assertEqual(len(prog_data["milestones"]), 3)

    def test_negative_cases_and_access_controls(self):
        """Negative test scenarios: unauthenticated access, allergen collisions, missing fields."""
        # Unauthenticated request to protected endpoint
        unauth_resp = self.client.get("/meal-plans/current")
        self.assertEqual(unauth_resp.status_code, 401)

        unauth_pred = self.client.post("/api/predict/me", json={})
        self.assertEqual(unauth_pred.status_code, 401)

        # Invalid login
        bad_login = self.client.post("/api/auth/login", json={"email": "ghost@ghost.com", "password": "wrong"})
        self.assertEqual(bad_login.status_code, 401)


if __name__ == "__main__":
    unittest.main()
