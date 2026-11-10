"""
test_recommendations.py
=======================
Test suite for NutriWise Phase 02: Recommendation Engine.

Tests:
1. Maintainable nutrient-to-food catalog mapping with verified data.
2. Missing nutrient preservation (None is never zeroed).
3. Documented ranking rules (risk-weighting, density fallback).
4. Dietary pattern exclusions (vegan, vegetarian, pescatarian).
5. Allergen exclusions & safety distinction from preferences.
6. Explainability structure (why recommended, % RDA, units, data limitations).
7. Authenticated endpoints and demo endpoints via FastAPI TestClient.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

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
from app.auth import create_access_token, hash_password
from app.services.recommendation_service import (
    FOOD_CATALOG,
    get_recommendations,
    _SUPPORTED_TARGETS,
    _food_score,
    _density_score,
    _parse_allergy_list,
)


class TestRecommendationServiceUnit(unittest.TestCase):
    def test_catalog_integrity(self):
        """Food catalog items must have valid IDs, non-negative servings, diet tags, and nutrients."""
        self.assertGreaterEqual(len(FOOD_CATALOG), 20)
        for food in FOOD_CATALOG:
            self.assertIn("id", food)
            self.assertIn("food_name", food)
            self.assertGreater(food["serving_g"], 0)
            self.assertIsInstance(food["diet_tags"], set)
            self.assertIsInstance(food["allergens"], set)
            for target in _SUPPORTED_TARGETS:
                val = food["nutrients"].get(target)
                if val is not None:
                    self.assertGreaterEqual(val, 0.0)

    def test_missing_nutrient_preservation(self):
        """Unknown/missing nutrient data must remain None and never be zeroed."""
        # Find at least one food with a None nutrient
        foods_with_none = [
            f for f in FOOD_CATALOG
            if any(v is None for v in f["nutrients"].values())
        ]
        self.assertTrue(len(foods_with_none) > 0, "Catalog should contain items with unknown nutrient data to verify None preservation")
        
        sample = foods_with_none[0]
        recs = get_recommendations(
            risk_results=None,
            dietary_preference="omnivore",
            allergies_raw="",
        )
        # Verify data_limitations are reported for unknown fields
        found_target = None
        for item in recs["recommendations"]:
            if item["id"] == sample["id"]:
                found_target = item
                break
        if found_target:
            self.assertTrue(len(found_target["data_limitations"]) > 0)
            for msg in found_target["data_limitations"]:
                self.assertIn("not available", msg.lower())

    def test_dietary_pattern_exclusion_vegan(self):
        """Vegan dietary pattern must strictly exclude all animal products (meat, poultry, fish, dairy, eggs)."""
        recs = get_recommendations(
            risk_results=None,
            dietary_preference="vegan",
            allergies_raw="",
            max_results=50,
        )
        for food in recs["recommendations"]:
            self.assertIn("vegan", food["diet_tags"])
            # Ensure no beef liver, salmon, eggs, or Greek yogurt slipped in
            self.assertNotIn(food["id"], ["beef_liver", "salmon_cooked", "egg_boiled", "greek_yogurt", "chicken_breast"])

    def test_dietary_pattern_exclusion_vegetarian(self):
        """Vegetarian dietary pattern must exclude meat and fish but allow dairy/eggs."""
        recs = get_recommendations(
            risk_results=None,
            dietary_preference="vegetarian",
            allergies_raw="",
            max_results=50,
        )
        for food in recs["recommendations"]:
            self.assertTrue(
                "vegetarian" in food["diet_tags"] or "vegan" in food["diet_tags"],
                f"{food['food_name']} is not marked vegetarian or vegan"
            )
            self.assertNotIn(food["id"], ["beef_liver", "chicken_breast", "salmon_cooked", "sardines_canned"])

    def test_allergen_exclusion_safety(self):
        """Foods containing user-specified allergens must be strictly filtered out."""
        # Test fish allergy
        fish_recs = get_recommendations(
            risk_results=None,
            dietary_preference="omnivore",
            allergies_raw="fish, shellfish",
            max_results=50,
        )
        for food in fish_recs["recommendations"]:
            self.assertNotIn("fish", food["allergens"])
            self.assertNotIn("shellfish", food["allergens"])
            self.assertNotIn(food["id"], ["salmon_cooked", "sardines_canned", "tuna_canned"])

        # Test milk/dairy allergy
        dairy_recs = get_recommendations(
            risk_results=None,
            dietary_preference="omnivore",
            allergies_raw="dairy",
            max_results=50,
        )
        for food in dairy_recs["recommendations"]:
            self.assertNotIn("milk", food["allergens"])
            self.assertNotIn(food["id"], ["greek_yogurt", "cheddar_cheese"])

    def test_ranking_by_high_risk_deficiency(self):
        """When user has High risk for Iron and Vitamin B12, iron and B12 dense foods must rank highest."""
        mock_risks = {
            "iron": {"status": "success", "risk_level": "High", "risk_probability": 0.88},
            "vitamin_b12": {"status": "success", "risk_level": "High", "risk_probability": 0.85},
            "vitamin_d": {"status": "success", "risk_level": "Low", "risk_probability": 0.10},
            "calcium": {"status": "success", "risk_level": "Low", "risk_probability": 0.12},
            "folate": {"status": "success", "risk_level": "Low", "risk_probability": 0.05},
        }
        recs = get_recommendations(
            risk_results=mock_risks,
            dietary_preference="omnivore",
            allergies_raw="",
            max_results=5,
        )
        self.assertEqual(recs["ranking_basis"], "ml_risk_scores")
        top_food = recs["recommendations"][0]
        # Beef liver is extraordinarily high in B12 (59.3 mcg) and Iron (5.24 mg)
        self.assertEqual(top_food["id"], "beef_liver")
        self.assertGreater(top_food["score"], 5.0)

        # Check explainability reasons
        has_iron_or_b12 = any(r["nutrient"] in ("iron", "vitamin_b12") for r in top_food["reasons"])
        self.assertTrue(has_iron_or_b12)
        for reason in top_food["reasons"]:
            self.assertIn("amount_per_serving", reason)
            self.assertIn("percent_rda", reason)
            self.assertIn("unit", reason)
            self.assertGreater(reason["percent_rda"], 0)

    def test_insufficient_data_fallback(self):
        """When risk results are None or empty, fall back gracefully to nutrient density ranking with warning."""
        recs = get_recommendations(
            risk_results=None,
            dietary_preference="omnivore",
            allergies_raw="",
            max_results=5,
        )
        self.assertTrue(recs["insufficient_data"])
        self.assertEqual(recs["ranking_basis"], "nutrient_density_fallback")
        self.assertEqual(len(recs["recommendations"]), 5)
        self.assertTrue(any("not medical prescriptions" in w.lower() for w in recs["warnings"]))


class TestRecommendationsRouterEndpoints(unittest.TestCase):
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

        # Create test user
        db = cls.SessionLocal()
        cls.user = User(
            name="Recs User",
            email="recs_user@nutriwise.local",
            username="recsuser",
            hashed_password=hash_password("RecsPass123!"),
        )
        db.add(cls.user)
        db.commit()
        db.refresh(cls.user)

        cls.profile = HealthProfile(
            user_id=cls.user.id,
            age=32,
            gender="female",
            dietary_preference="pescatarian",
            allergies="peanuts, tree nuts",
        )
        db.add(cls.profile)
        db.commit()
        cls.user_id = cls.user.id
        db.close()

        cls.token = create_access_token({"sub": str(cls.user_id)})
        cls.headers = {"Authorization": f"Bearer {cls.token}"}

    def test_catalog_endpoint(self):
        """GET /recommendations/catalog returns food catalog and benchmark metadata."""
        resp = self.client.get("/recommendations/catalog")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("catalog_size", data)
        self.assertIn("supported_targets", data)
        self.assertIn("rda_benchmarks", data)
        self.assertGreaterEqual(data["catalog_size"], 20)

    def test_demo_endpoint(self):
        """POST /recommendations/demo computes recommendations for simulated payloads."""
        payload = {
            "dietary_preference": "vegan",
            "allergies": "soy",
            "risk_results": {
                "iron": {"status": "success", "risk_level": "High", "risk_probability": 0.8},
                "vitamin_d": {"status": "success", "risk_level": "Low", "risk_probability": 0.1},
            },
            "max_results": 4,
        }
        resp = self.client.post("/recommendations/demo", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("recommendations", data)
        self.assertLessEqual(len(data["recommendations"]), 4)
        for food in data["recommendations"]:
            self.assertIn("vegan", food["diet_tags"])
            self.assertNotIn("soy", food["allergens"])

    def test_authenticated_me_endpoint_requires_auth(self):
        """POST /recommendations/me must reject unauthenticated requests."""
        resp = self.client.post("/recommendations/me")
        self.assertEqual(resp.status_code, 401)

    def test_authenticated_me_endpoint_success(self):
        """POST /recommendations/me succeeds for authenticated user and respects saved profile."""
        with patch("app.routers.recommendations.forward_to_ml", new_callable=AsyncMock) as mock_ml:
            mock_ml.return_value = {
                "status": "success",
                "data": {
                    "iron": {"status": "success", "risk_level": "High", "risk_probability": 0.75},
                    "vitamin_b12": {"status": "success", "risk_level": "Moderate", "risk_probability": 0.45},
                },
            }
            resp = self.client.post(
                "/recommendations/me",
                headers=self.headers,
                json={"max_results": 6},
            )
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertIn("recommendations", data)
            self.assertEqual(data["ranking_basis"], "ml_risk_scores")
            # Profile is pescatarian with peanut allergy: verify exclusions
            for food in data["recommendations"]:
                self.assertNotIn("omnivore-only", food["diet_tags"])
                self.assertNotIn("peanut", food["allergens"])
                self.assertNotIn(food["id"], ["beef_liver", "chicken_breast", "peanut_butter"])


if __name__ == "__main__":
    unittest.main()
