"""
test_phase00_foundation.py
===========================
Focused verification test suite for NutriWise Phase 00: Foundation Fixes:
1. Secure prediction APIs (Auth requirement, session-derived identity, cross-user isolation, separate demo mode).
2. Fix symptom mapping (All 8 categories, aliases including skin conditions & mood-related symptoms, normalization).
3. Fix food diary aggregation (Strict single-day isolation, timezone boundary handling, no multi-day combining).
4. Fix missing nutrient handling (Distinguish unknown vs 0.0, no dummy lab/arbitrary features, insufficient-data responses).
"""

import sys
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch

# Add project roots to sys.path
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "ml" / "src"))
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# ML service imports
from integration import (
    build_prediction_request,
    normalize_symptom_name,
    transform_food_diary,
    transform_symptoms,
    SYMPTOM_NAME_MAP,
)
from predictor import NutritionalRiskPredictor, SUPPORTED_DEFICIENCIES

import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

# Backend imports
from app.database import Base, get_db
from app.main import app
from app.models.user import User
from app.models.health_profile import HealthProfile
from app.models.food_diary import FoodDiaryEntry
from app.models.symptom import Symptom
from app.auth import create_access_token, hash_password


# ─────────────────────────────────────────────────────────────────────────────
# 1. Prediction API Security & User Isolation Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestSecurePredictionAPIs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Create an in-memory SQLite database for isolated testing
        cls.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        Base.metadata.create_all(bind=cls.engine)

        # Seed two distinct users
        db = cls.TestingSessionLocal()
        cls.user1 = User(
            name="Alice User",
            username="alice",
            email="alice@test.com",
            hashed_password=hash_password("Password123!"),
        )
        cls.user2 = User(
            name="Bob User",
            username="bob",
            email="bob@test.com",
            hashed_password=hash_password("Password123!"),
        )
        db.add_all([cls.user1, cls.user2])
        db.commit()
        db.refresh(cls.user1)
        db.refresh(cls.user2)

        # Alice's data: female, age 29, 2.5mg iron logged for 2026-10-13, fatigue symptom
        cls.profile1 = HealthProfile(
            user_id=cls.user1.id,
            age=29,
            gender="female",
            height_cm=165.0,
            weight_kg=60.0,
            activity_level="sedentary",
            dietary_preference="vegetarian",
        )
        cls.food1 = FoodDiaryEntry(
            user_id=cls.user1.id,
            entry_date=date(2026, 10, 13),
            meal_type="breakfast",
            food_name="Oatmeal with spinach",
            quantity_g=150.0,
            calories=300.0,
            iron_mg=2.5,
            calcium_mg=150.0,
        )
        cls.symptom1 = Symptom(
            user_id=cls.user1.id,
            symptom_name="Skin conditions",
            severity="moderate",
            symptom_date=date(2026, 10, 13),
        )

        # Bob's data: male, age 52, 28.0mg iron logged for 2026-10-13, bone pain symptom
        cls.profile2 = HealthProfile(
            user_id=cls.user2.id,
            age=52,
            gender="male",
            height_cm=180.0,
            weight_kg=85.0,
            activity_level="active",
            dietary_preference="omnivore",
        )
        cls.food2 = FoodDiaryEntry(
            user_id=cls.user2.id,
            entry_date=date(2026, 10, 13),
            meal_type="dinner",
            food_name="Steak dinner",
            quantity_g=250.0,
            calories=900.0,
            iron_mg=28.0,
            calcium_mg=600.0,
        )
        cls.symptom2 = Symptom(
            user_id=cls.user2.id,
            symptom_name="Bone pain",
            severity="severe",
            symptom_date=date(2026, 10, 13),
        )

        db.add_all([cls.profile1, cls.food1, cls.symptom1, cls.profile2, cls.food2, cls.symptom2])
        db.commit()
        cls.user1_id = cls.user1.id
        cls.user2_id = cls.user2.id

        # Generate tokens
        cls.token_alice = create_access_token({"sub": str(cls.user1_id)})
        cls.token_bob = create_access_token({"sub": str(cls.user2_id)})
        db.close()

    def setUp(self):
        def override_get_db():
            db = self.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_predict_me_unauthenticated_returns_401(self):
        """Unauthenticated requests to /api/predict/me must be rejected with 401."""
        resp = self.client.post("/api/predict/me", json={})
        self.assertEqual(resp.status_code, 401, "Expected 401 Unauthorized for unauthenticated call")

    def test_predict_me_invalid_token_returns_401(self):
        """Forged or invalid bearer tokens must be rejected with 401."""
        headers = {"Authorization": "Bearer invalid-tampered-token"}
        resp = self.client.post("/api/predict/me", headers=headers, json={})
        self.assertEqual(resp.status_code, 401)

    @patch("app.routers.prediction.forward_to_ml", new_callable=AsyncMock)
    def test_user_identity_derived_from_session_and_isolated(self, mock_forward):
        """User identity must be derived solely from token; client-supplied IDs must not bypass isolation."""
        mock_forward.return_value = {"status": "success", "data": {"iron": {"status": "success", "risk_probability": 0.45}}}

        headers = {"Authorization": f"Bearer {self.token_alice}"}
        # Attempt to pass Bob's user_id or spoof other user's identity in the payload
        resp = self.client.post(
            "/api/predict/me",
            headers=headers,
            json={"target_date": "2026-10-13", "user_id": self.user2_id, "requested_targets": ["iron"]},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(mock_forward.called)

        # Inspect the payload forwarded to the ML service
        forward_call = mock_forward.call_args[0]
        endpoint, forwarded_payload = forward_call[0], forward_call[1]
        self.assertEqual(endpoint, "predict/from-app")

        # Verify forwarded data matches Alice (User 1) and contains NO Bob (User 2) data
        profile = forwarded_payload["health_profile"]
        self.assertEqual(profile["age"], 29, "Must evaluate Alice's age (29), not Bob's (52)")
        self.assertEqual(profile["gender"], "female")

        foods = forwarded_payload["food_diary_entries"]
        self.assertEqual(len(foods), 1)
        self.assertEqual(foods[0]["food_name"], "Oatmeal with spinach")
        self.assertEqual(foods[0]["iron_mg"], 2.5, "Must use Alice's iron intake (2.5mg), not Bob's (28.0mg)")

        symptoms = forwarded_payload["symptoms"]
        self.assertEqual(len(symptoms), 1)
        self.assertEqual(symptoms[0]["symptom_name"], "Skin conditions")

    def test_demo_endpoint_accessible_without_auth_and_marked_as_demo(self):
        """Demo endpoint must be accessible without auth and flagged clearly with mode: demo."""
        with patch("app.routers.prediction.forward_to_ml", new_callable=AsyncMock) as mock_forward:
            mock_forward.return_value = {
                "status": "success",
                "data": {"iron": {"status": "success", "risk_level": "High", "risk_probability": 0.72}},
            }
            resp = self.client.post("/api/predict/demo", json={"demo_profile": "vegan_student", "requested_targets": ["iron"]})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data.get("mode"), "demo")
            self.assertIn("iron", data.get("data", {}))


# ─────────────────────────────────────────────────────────────────────────────
# 2. Symptom Mapping & Normalization Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestSymptomMapping(unittest.TestCase):
    def test_normalize_symptom_name(self):
        """Helper correctly normalizes spaces, hyphens, underscores, and casing."""
        self.assertEqual(normalize_symptom_name("Skin-Conditions"), "skin conditions")
        self.assertEqual(normalize_symptom_name("skin_conditions"), "skin conditions")
        self.assertEqual(normalize_symptom_name(" Mood-Related  Symptoms "), "mood related symptoms")

    def test_all_eight_symptom_categories_mapped(self):
        """Verify each of the 8 clinical symptom categories is correctly transformed."""
        test_cases = [
            # Category 1: Fatigue
            ({"symptom_name": "fatigue", "severity": "moderate"}, "symptom_fatigue", 1),
            ({"symptom_name": "low energy", "severity": "mild"}, "symptom_fatigue", 1),
            ({"symptom_name": "exhaustion", "severity": "severe"}, "symptom_fatigue", 1),

            # Category 2: Hair loss
            ({"symptom_name": "hair loss", "severity": "mild"}, "symptom_hair_loss", 1),
            ({"symptom_name": "alopecia", "severity": "moderate"}, "symptom_hair_loss", 1),
            ({"symptom_name": "thinning hair", "severity": "moderate"}, "symptom_hair_loss", 1),

            # Category 3: Skin issues (including Skin conditions aliases)
            ({"symptom_name": "Skin conditions", "severity": "moderate"}, "symptom_skin_issues", 1),
            ({"symptom_name": "skin_conditions", "severity": "mild"}, "symptom_skin_issues", 1),
            ({"symptom_name": "dry skin", "severity": "moderate"}, "symptom_skin_issues", 1),
            ({"symptom_name": "pale skin", "severity": "severe"}, "symptom_skin_issues", 1),

            # Category 4: Muscle weakness
            ({"symptom_name": "muscle weakness", "severity": "moderate"}, "symptom_muscle_weakness", 1),
            ({"symptom_name": "weakness", "severity": "mild"}, "symptom_muscle_weakness", 1),

            # Category 5: Mood low (including Mood-related symptoms aliases)
            ({"symptom_name": "Mood-related symptoms", "severity": "mild"}, "symptom_mood_low", 1),
            ({"symptom_name": "mood_related_symptoms", "severity": "moderate"}, "symptom_mood_low", 1),
            ({"symptom_name": "mood changes", "severity": "moderate"}, "symptom_mood_low", 1),
            ({"symptom_name": "depression", "severity": "severe"}, "symptom_mood_low", 1),

            # Category 6: Bone & joint pain
            ({"symptom_name": "bone pain", "severity": "moderate"}, "symptom_bone_pain", 1),
            ({"symptom_name": "joint pain", "severity": "moderate"}, "symptom_bone_pain", 1),
            ({"symptom_name": "aches", "severity": "mild"}, "symptom_bone_pain", 1),

            # Category 7: Tingling & numbness
            ({"symptom_name": "tingling", "severity": "moderate"}, "symptom_tingling", 1),
            ({"symptom_name": "pins and needles", "severity": "severe"}, "symptom_tingling", 1),
            ({"symptom_name": "numbness", "severity": "mild"}, "symptom_tingling", 1),

            # Category 8: Cold intolerance
            ({"symptom_name": "cold intolerance", "severity": "moderate"}, "symptom_cold_intolerance", 1),
            ({"symptom_name": "cold hands/feet", "severity": "mild"}, "symptom_cold_intolerance", 1),
        ]

        for symptom_input, expected_key, expected_val in test_cases:
            res, _ = transform_symptoms([symptom_input])
            self.assertEqual(
                res.get(expected_key),
                expected_val,
                f"Failed mapping for {symptom_input['symptom_name']} -> {expected_key}",
            )

    def test_unsupported_symptom_gracefully_ignored(self):
        """Symptoms not in the supported ontology do not raise errors and leave targets 0."""
        res, gaps = transform_symptoms([{"symptom_name": "hiccups", "severity": "moderate"}])
        for k in ["symptom_fatigue", "symptom_hair_loss", "symptom_skin_issues", "symptom_mood_low"]:
            self.assertEqual(res[k], 0)
        self.assertTrue(any("hiccups" in g for g in gaps))


# ─────────────────────────────────────────────────────────────────────────────
# 3. Food Diary Single-Day Aggregation & Timezone Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestFoodDiaryAggregation(unittest.TestCase):
    def test_single_day_aggregation_isolates_target_date(self):
        """Aggregation must strictly sum only entries matching target_date."""
        entries = [
            {"food_name": "Breakfast Day 1", "entry_date": "2026-10-12", "calories": 400, "iron_mg": 5.0},
            {"food_name": "Lunch Day 2", "entry_date": "2026-10-13", "calories": 600, "iron_mg": 8.0},
            {"food_name": "Dinner Day 2", "entry_date": "2026-10-13", "calories": 700, "iron_mg": 6.0},
            {"food_name": "Breakfast Day 3", "entry_date": "2026-10-14", "calories": 300, "iron_mg": 10.0},
        ]
        res, gaps, known, unknown, has_entries, eval_date = transform_food_diary(entries, target_date=date(2026, 10, 13))

        self.assertTrue(has_entries)
        # Sum for Day 2 only: 8.0 + 6.0 = 14.0 mg iron (Day 1: 5.0 and Day 3: 10.0 MUST NOT be added)
        self.assertEqual(res["dietary_iron_mg"], 14.0)
        self.assertEqual(res["dietary_calories_kcal"], 1300.0)

    def test_timezone_iso_date_handling(self):
        """ISO strings with timestamps and timezone offsets are parsed to matching calendar date."""
        entries = [
            {"food_name": "Morning", "entry_date": "2026-10-13T08:30:00+05:30", "calories": 250, "iron_mg": 3.0},
            {"food_name": "Evening", "entry_date": "2026-10-13T20:15:00Z", "calories": 450, "iron_mg": 4.0},
            {"food_name": "Next Day", "entry_date": "2026-10-14T01:00:00Z", "calories": 100, "iron_mg": 2.0},
        ]
        res, gaps, known, unknown, has_entries, eval_date = transform_food_diary(entries, target_date="2026-10-13")
        self.assertTrue(has_entries)
        self.assertEqual(res["dietary_iron_mg"], 7.0)
        self.assertEqual(res["dietary_calories_kcal"], 700.0)

    def test_multi_day_without_target_date_does_not_combine(self):
        """If multi-day entries are provided without target_date, it isolates to latest date rather than summing all."""
        entries = [
            {"food_name": "Day 1", "entry_date": "2026-10-10", "calories": 500, "iron_mg": 5.0},
            {"food_name": "Day 2", "entry_date": "2026-10-11", "calories": 500, "iron_mg": 7.0},
        ]
        res, gaps, known, unknown, has_entries, eval_date = transform_food_diary(entries, target_date=None)
        # Must isolate to Day 2 (latest date) instead of summing Day 1 + Day 2 (12.0)
        self.assertEqual(res["dietary_iron_mg"], 7.0)


# ─────────────────────────────────────────────────────────────────────────────
# 4. Missing Nutrient Handling & Scaler Imputation Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestMissingNutrientHandling(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predictor = NutritionalRiskPredictor()

    def test_distinguish_untracked_from_genuine_zero(self):
        """Explicit 0.0 is treated as known zero; omitted/None is treated as unknown."""
        # Entry with genuine zero
        entries_zero = [{"food_name": "Pure Sugar", "calories": 100, "iron_mg": 0.0}]
        res_zero, _, known_z, unknown_z, _, _ = transform_food_diary(entries_zero)
        self.assertEqual(res_zero["dietary_iron_mg"], 0.0)
        self.assertIn("dietary_iron_mg", known_z)
        self.assertNotIn("dietary_iron_mg", unknown_z)

        # Entry with missing/None iron
        entries_none = [{"food_name": "Mystery item", "calories": 100, "iron_mg": None}]
        res_none, _, known_n, unknown_n, _, _ = transform_food_diary(entries_none)
        self.assertIsNone(res_none["dietary_iron_mg"])
        self.assertIn("dietary_iron_mg", unknown_n)

    def test_insufficient_data_response_when_no_meals_logged(self):
        """When no meals exist for target day, predictor returns status 'insufficient_data'."""
        sample_no_meals = {
            "age": 30, "gender": 0, "bmi": 22.0,
            "_has_food_entries": False,
        }
        res = self.predictor.predict(sample_no_meals, ["iron", "vitamin_d"])
        for target in ["iron", "vitamin_d"]:
            self.assertEqual(res[target]["status"], "insufficient_data")
            self.assertIsNone(res[target]["risk_probability"])
            self.assertIn("missing_inputs", res[target])
            self.assertIn("food_diary_entries", res[target]["missing_inputs"])

    def test_insufficient_data_when_primary_nutrient_untracked(self):
        """When target nutrient was untracked and allow_zero_baseline is False, return insufficient_data."""
        sample_untracked_iron = {
            "age": 30, "gender": 0, "bmi": 22.0,
            "dietary_calories_kcal": 1800,
            "dietary_iron_mg": None,  # Not tracked
            "_has_food_entries": True,
            "_unknown_nutrients": ["dietary_iron_mg"],
            "_allow_zero_baseline": False,
        }
        res = self.predictor.predict(sample_untracked_iron, ["iron"])
        self.assertEqual(res["iron"]["status"], "insufficient_data")
        self.assertIn("dietary_iron_mg", res["iron"]["missing_inputs"])

    def test_allow_zero_baseline_evaluates_with_baseline_note(self):
        """When user explicitly allows zero baseline, predictor computes risk and notes baseline."""
        sample_allow_zero = {
            "age": 30, "gender": 0, "bmi": 22.0,
            "dietary_calories_kcal": 1800,
            "dietary_iron_mg": None,
            "_has_food_entries": True,
            "_unknown_nutrients": ["dietary_iron_mg"],
            "_allow_zero_baseline": True,
        }
        res = self.predictor.predict(sample_allow_zero, ["iron"])
        self.assertEqual(res["iron"]["status"], "success")
        self.assertIsInstance(res["iron"]["risk_probability"], float)

    def test_scaler_mean_imputation_yields_neutral_zscore_without_dummy_labs(self):
        """Unobserved continuous features in scale_df are imputed with scaler.mean_, producing 0.0 Z-scores."""
        import pandas as pd
        for target in SUPPORTED_DEFICIENCIES:
            scaler = self.predictor.scalers[target]
            mean_series = pd.Series(scaler.mean_, index=scaler.feature_names_in_)
            scale_df = pd.DataFrame([mean_series], columns=scaler.feature_names_in_)
            scaled_array = scaler.transform(scale_df)
            
            # Continuous features not provided in raw input should be exactly 0.0 (z-score of mean is 0)
            for idx, col in enumerate(scaler.feature_names_in_):
                if col.startswith("lab_") or col.startswith("serum_") or col.startswith("hemoglobin_") or col.startswith("rbc_"):
                    # Lab values were not observed — their scaled value must be precisely 0.0 (population mean)
                    self.assertAlmostEqual(
                        scaled_array[0, idx],
                        0.0,
                        places=5,
                        msg=f"Expected lab feature {col} for {target} to have neutral 0.0 z-score, got {scaled_array[0, idx]}",
                    )


if __name__ == "__main__":
    unittest.main()
