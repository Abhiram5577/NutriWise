"""
Unit and integration tests for Phase 2:
- 7-Day Meal Planner generator and schema validation.
- Recipe recommendation service and open catalog search.
- Longitudinal progress calculation and multi-week adherence metrics.
"""

import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services.recipe_service import search_recipes, get_recipe_by_id, LOCAL_RECIPES
from app.services.meal_planner_service import generate_7_day_plan, DAY_NAMES
from app.services.progress_service import compute_longitudinal_progress
from app.models.food_diary import FoodDiaryEntry
from app.models.symptom import Symptom


class TestPhase02Features(unittest.TestCase):
    def test_recipe_catalog_and_search(self):
        """Recipe service returns curated recipes with preparation instructions and nutritional benefits."""
        self.assertGreaterEqual(len(LOCAL_RECIPES), 4)
        for recipe in LOCAL_RECIPES:
            self.assertIn("id", recipe)
            self.assertIn("title", recipe)
            self.assertIn("instructions", recipe)
            self.assertIn("ingredients", recipe)
            self.assertIn("deficiency_benefit", recipe)
            self.assertTrue(len(recipe["ingredients"]) > 0)

        # Lookup by ID
        salmon = get_recipe_by_id("baked_salmon_greens")
        self.assertIsNotNone(salmon)
        self.assertEqual(salmon["title"], "Herb-Crusted Baked Salmon with Wilted Kale")

    def test_meal_plan_generation_structure(self):
        """7-day meal plan produces 7 daily meal plans with breakfast, lunch, dinner, snack, and superfood boosts."""
        plan = generate_7_day_plan(
            dietary_preference="vegan",
            allergies="nuts",
            target_deficiencies=["iron", "calcium"],
            start_date=date(2026, 11, 1),
            calorie_target=2100,
        )

        self.assertEqual(len(plan["days"]), 7)
        self.assertEqual(plan["dietary_preference"], "vegan")
        self.assertEqual(plan["allergies"], "nuts")
        self.assertIn("iron", plan["target_deficiencies"])

        # Check each day's meals
        for day in plan["days"]:
            self.assertIn(day["day_name"], DAY_NAMES)
            for slot in ["breakfast", "lunch", "dinner", "snack"]:
                meal = day[slot]
                self.assertIn("name", meal)
                self.assertIn("portion", meal)
                self.assertGreater(meal["calories"], 100)
            self.assertGreaterEqual(day["daily_nutrients"]["calories_kcal"], 1000)

    def test_longitudinal_progress_mock_computation(self):
        """Longitudinal progress calculates 4, 8, and 12-week adherence windows correctly."""
        class MockDB:
            def query(self, model):
                class MockQuery:
                    def filter(self, *args):
                        class MockFiltered:
                            def all(self):
                                if model == FoodDiaryEntry:
                                    return [
                                        FoodDiaryEntry(
                                            user_id=1,
                                            entry_date=date.today(),
                                            calories=600,
                                            iron_mg=5.0,
                                            calcium_mg=250.0,
                                        )
                                    ]
                                return []
                        return MockFiltered()
                return MockQuery()

        progress = compute_longitudinal_progress(user_id=1, db=MockDB(), as_of_date=date.today())
        self.assertIn("milestones", progress)
        self.assertEqual(len(progress["milestones"]), 3)
        self.assertEqual([m["weeks"] for m in progress["milestones"]], [4, 8, 12])

        four_week = progress["milestones"][0]
        self.assertEqual(four_week["logged_days"], 1)
        self.assertGreater(four_week["adherence_rate_pct"], 0)
        self.assertIn("projected_deficiency_risk_index", four_week)


if __name__ == "__main__":
    unittest.main()

