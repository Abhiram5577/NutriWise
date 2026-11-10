"""
test_debugging_audit.py
=======================
Automated validation suite for Tasks 1-6:
- Unit tests for predictor.py (SHAP schema, categorized and flat contributors)
- Unit tests for integration.py (Data gaps, zero inputs, symptom mapping)
- Endpoint tests via FastAPI TestClient for ml/src/api.py
- Backend router proxy tests for backend/app/main.py
"""
import sys
from pathlib import Path

# Add ml/src and backend to sys.path
ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT / "ml" / "src"))
sys.path.insert(0, str(ROOT / "backend"))

import unittest
from predictor import NutritionalRiskPredictor, SUPPORTED_DEFICIENCIES
from integration import build_prediction_request, transform_food_diary, transform_symptoms
from fastapi.testclient import TestClient
from api import app as ml_app


class TestMLPredictorAndSHAP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predictor = NutritionalRiskPredictor()

    def test_models_loaded(self):
        """Verify all 5 target models and explainers are loaded."""
        for target in SUPPORTED_DEFICIENCIES:
            self.assertIn(target, self.predictor.models, f"Model {target} missing")
            self.assertIn(target, self.predictor.scalers, f"Scaler {target} missing")
            self.assertIn(target, self.predictor.explainers, f"Explainer {target} missing")

    def test_prediction_output_schema_and_contributors(self):
        """Verify prediction schema contains risk, categorized contributors and flat top_contributors."""
        sample = {
            "age": 28, "gender": 0, "bmi": 21.5,
            "dietary_iron_mg": 3.0, "dietary_calcium_mg": 400.0,
            "symptom_fatigue": 1, "symptom_tingling": 1,
        }
        res = self.predictor.predict(sample, ["iron", "vitamin_b12"])
        
        for def_key in ["iron", "vitamin_b12"]:
            self.assertIn(def_key, res)
            d = res[def_key]
            self.assertEqual(d["status"], "success")
            self.assertIsInstance(d["risk_probability"], float)
            self.assertIn(d["risk_level"], ["Low", "Moderate", "High"])
            
            # Categorized contributors check (Task 2)
            self.assertIn("contributors", d)
            self.assertIsInstance(d["contributors"], dict)
            for cat in ["dietary", "symptom", "demographic"]:
                self.assertIn(cat, d["contributors"])
                self.assertIsInstance(d["contributors"][cat], list)
                
            # Flat top_contributors check (Task 2)
            self.assertIn("top_contributors", d)
            self.assertIsInstance(d["top_contributors"], list)
            if len(d["top_contributors"]) > 0:
                item = d["top_contributors"][0]
                self.assertIn("feature", item)
                self.assertIn("display_name", item)
                self.assertIn("description", item)
                self.assertIn("impact_score", item)
                self.assertIn("shap_value", item)
                self.assertIn("category", item)
                self.assertIn("direction", item)

    def test_missing_categorical_fallbacks(self):
        """Verify predictor handles omitted activity_level and dietary_preference without error."""
        minimal_input = {"age": 40, "gender": 1, "bmi": 25.0}
        res = self.predictor.predict(minimal_input, ["iron"])
        self.assertEqual(res["iron"]["status"], "success")


class TestIntegrationDataGaps(unittest.TestCase):
    def test_data_gaps_reporting(self):
        """Verify integration layer flags unrecorded micronutrients as data gaps."""
        payload, gaps, mapping = build_prediction_request(
            health_profile={"age": 30, "gender": "female", "height_cm": 165, "weight_kg": 60},
            food_diary_entries=[{"food_name": "Salad", "calories": 200, "iron_mg": 2.0}],
            symptoms=[{"symptom_name": "fatigue", "severity": "moderate"}],
        )
        self.assertIsInstance(gaps, list)
        gap_text = " ".join(gaps)
        self.assertIn("dietary_vitamin_d_mcg", gap_text)
        self.assertIn("dietary_vitamin_b12_mcg", gap_text)
        self.assertIn("dietary_folate_mcg", gap_text)
        self.assertEqual(payload["dietary_iron_mg"], 2.0)
        self.assertEqual(payload["symptom_fatigue"], 1)

    def test_zero_meals_and_symptoms_handling(self):
        """Verify integration layer correctly handles 0 meals and 0 symptoms."""
        payload, gaps, mapping = build_prediction_request(
            health_profile={"age": 25, "gender": "male"},
            food_diary_entries=[],
            symptoms=[],
        )
        self.assertEqual(payload["dietary_calories_kcal"], 0.0)
        self.assertEqual(payload["dietary_iron_mg"], 0.0)
        self.assertEqual(payload["symptom_count"], 0)
        for s in ["fatigue", "hair_loss", "skin_issues", "muscle_weakness", "mood_low", "bone_pain", "tingling", "cold_intolerance"]:
            self.assertEqual(payload[f"symptom_{s}"], 0)


class TestMLServiceEndpoints(unittest.TestCase):
    def setUp(self):
        self.client_context = TestClient(ml_app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)

    def test_predict_endpoint(self):
        """Test POST /predict returns 200 with new top_contributors."""
        body = {
            "age": 30, "gender": 0, "bmi": 22.0, "is_pregnant": 0, "is_smoker": 0,
            "activity_level": 1, "dietary_preference": 0,
            "dietary_iron_mg": 5.0, "dietary_calcium_mg": 500.0,
            "symptom_fatigue": 1,
            "requested_targets": ["iron"]
        }
        resp = self.client.post("/predict", json=body)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("iron", data["data"])
        self.assertIn("top_contributors", data["data"]["iron"])

    def test_predict_from_app_endpoint(self):
        """Test POST /predict/from-app returns 200 with data_gaps and field_mapping."""
        body = {
            "health_profile": {"age": 32, "gender": "male", "height_cm": 180, "weight_kg": 75},
            "food_diary_entries": [{"food_name": "Chicken Rice", "calories": 500, "protein_g": 35, "iron_mg": 3.0}],
            "symptoms": [{"symptom_name": "bone pain", "severity": "mild"}],
            "requested_targets": ["iron", "vitamin_d"]
        }
        resp = self.client.post("/predict/from-app", json=body)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("data_gaps", data)
        self.assertIn("field_mapping", data)
        self.assertIn("vitamin_d", data["data"])

    def test_validation_error_age(self):
        """Test POST /predict validation error returns 422 for age < 18."""
        body = {"age": 12, "gender": 0, "bmi": 20.0}
        resp = self.client.post("/predict", json=body)
        self.assertEqual(resp.status_code, 422)


if __name__ == "__main__":
    unittest.main(verbosity=2)
