"""
Deficiency Risk Service:
- Caches a singleton DeficiencyRiskPredictor (loaded once at FastAPI startup).
- Aggregates HealthProfile, FoodDiaryEntry (7-day daily averages), active Symptoms,
  and latest LabResult biomarkers from PostgreSQL.
- Generates tailored, non-diagnostic dietary & clinical recommendations.
"""

import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.food_diary import FoodDiaryEntry
from app.models.health_profile import HealthProfile
from app.models.lab_result import LabResult
from app.models.symptom import Symptom

# Ensure ml/src is importable
ML_SRC_DIR = str((Path(__file__).resolve().parents[3] / "ml" / "src").resolve())
if ML_SRC_DIR not in sys.path:
    sys.path.insert(0, ML_SRC_DIR)

from predictor import DeficiencyRiskPredictor # type: ignore[import-not-found] # noqa: E402

_predictor_instance: Optional[DeficiencyRiskPredictor] = None


def get_predictor() -> DeficiencyRiskPredictor:
    """Return cached singleton DeficiencyRiskPredictor (loads models & TreeExplainers once)."""
    global _predictor_instance
    if _predictor_instance is None:
        _predictor_instance = DeficiencyRiskPredictor()
    return _predictor_instance


SEVERITY_SCORE_MAP: Dict[str, float] = {
    "none": 0.0,
    "mild": 1.0,
    "moderate": 2.0,
    "severe": 3.0,
}

RECOMMENDATION_CATALOG: Dict[str, Dict[str, Any]] = {
    "iron": {
        "title": "Boost Bioavailable Iron Intake",
        "omnivore_foods": ["lean beef", "chicken liver", "lentils", "spinach", "fortified oats"],
        "plant_foods": ["red lentils", "chickpeas", "pumpkin seeds", "tofu", "cooked spinach"],
        "tip": "Pair iron-rich meals with Vitamin C (lemon juice, bell peppers, citrus) and avoid tea or coffee within 1 hour of iron-rich meals.",
        "clinical_note": "If fatigue persists or risk remains elevated, discuss a Ferritin + CBC panel with your healthcare provider.",
    },
    "vitamin_d": {
        "title": "Support Vitamin D Status",
        "omnivore_foods": ["wild salmon", "mackerel", "egg yolks", "fortified milk", "UV-exposed mushrooms"],
        "plant_foods": ["fortified soy/almond milk", "fortified cereals", "UV-exposed maitake mushrooms"],
        "tip": "Combine dietary sources with safe 15-20 minute midday sun exposure where appropriate.",
        "clinical_note": "Consider checking serum 25(OH)D levels before starting high-dose supplementation.",
    },
    "vitamin_b12": {
        "title": "Ensure Consistent Vitamin B12 Intake",
        "omnivore_foods": ["clams", "salmon", "eggs", "Greek yogurt", "fortified nutritional yeast"],
        "plant_foods": ["fortified nutritional yeast", "B12-fortified plant milk", "fortified breakfast cereals"],
        "tip": "Vitamin B12 is primarily found in animal foods or fortified products; plant-based eaters benefit from daily fortified foods.",
        "clinical_note": "Discuss serum Vitamin B12 screening with a clinician if you experience tingling or persistent fatigue.",
    },
    "calcium": {
        "title": "Increase Daily Calcium-Rich Foods",
        "omnivore_foods": ["plain yogurt", "milk", "sardines with bones", "bok choy", "calcium-set tofu"],
        "plant_foods": ["calcium-set tofu", "fortified plant milk", "sesame/tahini", "kale", "bok choy"],
        "tip": "Spread calcium intake across 2–3 meals and pair with adequate Vitamin D for optimal intestinal absorption.",
        "clinical_note": "Long-term low calcium intake can affect bone mineral density even when serum calcium is normal.",
    },
    "folate": {
        "title": "Add Natural Folate-Rich Greens & Legumes",
        "omnivore_foods": ["spinach", "asparagus", "black-eyed peas", "lentils", "avocado"],
        "plant_foods": ["cooked spinach", "lentils", "edamame", "asparagus", "chickpeas"],
        "tip": "Lightly steam leafy greens instead of prolonged boiling to preserve heat-sensitive folate.",
        "clinical_note": "Adequate folate is especially important for individuals of reproductive age.",
    },
    "magnesium": {
        "title": "Increase Magnesium-Dense Whole Foods",
        "omnivore_foods": ["pumpkin seeds", "almonds", "black beans", "spinach", "dark chocolate (70%+)"],
        "plant_foods": ["pumpkin seeds", "chia seeds", "almonds", "black beans", "cooked spinach"],
        "tip": "Whole grains, seeds, and legumes provide steady magnesium alongside dietary fiber.",
        "clinical_note": "Discuss persistent muscle cramps or sleep disturbance with a healthcare professional.",
    },
    "zinc": {
        "title": "Include Bioavailable Zinc Sources",
        "omnivore_foods": ["oysters", "beef", "pumpkin seeds", "cashews", "chickpeas"],
        "plant_foods": ["pumpkin seeds", "hemp seeds", "chickpeas", "cashews", "oatmeal"],
        "tip": "Soaking or sprouting beans and grains reduces phytates and improves plant zinc absorption.",
        "clinical_note": "Avoid exceeding upper zinc limits with supplements without medical guidance, as excess zinc can impair copper absorption.",
    },
    "vitamin_a": {
        "title": "Add Carotenoid & Vitamin A Sources",
        "omnivore_foods": ["sweet potato", "carrots", "spinach", "eggs", "cantaloupe"],
        "plant_foods": ["baked sweet potato", "carrots", "butternut squash", "kale", "red bell peppers"],
        "tip": "Consume beta-carotene vegetables with a small amount of healthy fat (olive oil, avocado) to boost absorption.",
        "clinical_note": "Food-based beta-carotene avoids preformed Vitamin A toxicity risks.",
    },
    "vitamin_c": {
        "title": "Boost Fresh Vitamin C Intake",
        "omnivore_foods": ["red bell pepper", "kiwi", "oranges", "strawberries", "broccoli"],
        "plant_foods": ["red bell pepper", "amla/guava", "kiwi", "oranges", "strawberries"],
        "tip": "Eat Vitamin C-rich foods raw or lightly steamed, ideally alongside iron-rich plant meals.",
        "clinical_note": "Vitamin C supports immune function, collagen synthesis, and non-heme iron uptake.",
    },
    "vitamin_b6": {
        "title": "Include Vitamin B6-Rich Foods",
        "omnivore_foods": ["chickpeas", "salmon", "chicken breast", "bananas", "fortified oats"],
        "plant_foods": ["chickpeas", "pistachios", "bananas", "potatoes", "fortified oats"],
        "tip": "Vitamin B6 works alongside folate and B12 to support energy metabolism and neurotransmitter synthesis.",
        "clinical_note": "Consult a clinician before taking high-dose B6 supplements long-term.",
    },
}


def aggregate_user_data(db: Session, user_id: int) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Aggregate HealthProfile, 7-day average FoodDiaryEntry intakes, active Symptoms,
    and latest LabResult biomarkers for `user_id`.
    Returns `(ml_payload, readiness_snapshot)`.
    """
    # 1. Health Profile
    hp = db.query(HealthProfile).filter(HealthProfile.user_id == user_id).first()
    medical_text = (hp.medical_conditions or "").lower() if hp else ""
    preg_text = (hp.pregnancy_status or "").lower() if hp else ""

    profile_payload = {
        "age": hp.age if (hp and hp.age is not None) else 30,
        "gender": hp.gender if (hp and hp.gender) else "female",
        "height_cm": hp.height_cm if (hp and hp.height_cm is not None) else None,
        "weight_kg": hp.weight_kg if (hp and hp.weight_kg is not None) else None,
        "is_pregnant": "pregnant" in preg_text and "not" not in preg_text,
        "anemia_history": "anemia" in medical_text,
        "thyroid_history": "thyroid" in medical_text,
        "dietary_preference": (hp.dietary_preference or "omnivore") if hp else "omnivore",
    }

    # 2. Food Diary (last 7 days, falling back to latest 7 logged days if empty in last 7 days)
    today = date.today()
    week_start = today - timedelta(days=6)
    entries = (
        db.query(FoodDiaryEntry)
        .filter(FoodDiaryEntry.user_id == user_id, FoodDiaryEntry.entry_date >= week_start, FoodDiaryEntry.entry_date <= today)
        .all()
    )
    if not entries:
        entries = (
            db.query(FoodDiaryEntry)
            .filter(FoodDiaryEntry.user_id == user_id)
            .order_by(FoodDiaryEntry.entry_date.desc())
            .limit(50)
            .all()
        )

    daily_totals: Dict[date, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    nutrient_fields = [
        "calories", "protein_g", "carbs_g", "fat_g", "fiber_g",
        "iron_mg", "vitamin_d_mcg", "vitamin_b12_mcg", "calcium_mg",
        "folate_mcg", "vitamin_a_mcg", "vitamin_c_mg",
    ]
    for e in entries:
        for f in nutrient_fields:
            daily_totals[e.entry_date][f] += float(getattr(e, f) or 0.0)

    num_days = len(daily_totals)
    dietary_intake: Dict[str, float] = {}
    if num_days > 0:
        for f in nutrient_fields:
            dietary_intake[f] = round(sum(day[f] for day in daily_totals.values()) / num_days, 3)
        # Estimate Mg/Zn/B6 proportionally from logged calories/protein if not tracked in FoodDiaryEntry
        cal_scale = dietary_intake["calories"] / 2000.0
        dietary_intake["magnesium_mg"] = round(260.0 * cal_scale, 2)
        dietary_intake["zinc_mg"] = round(9.0 * cal_scale, 2)
        dietary_intake["vitamin_b6_mg"] = round(1.6 * cal_scale, 2)
    else:
        for f in nutrient_fields + ["magnesium_mg", "zinc_mg", "vitamin_b6_mg"]:
            dietary_intake[f] = 0.0

    # 3. Active Symptoms (most recent 14 days, taking max severity per symptom)
    sym_cutoff = today - timedelta(days=14)
    symptoms_rows = (
        db.query(Symptom)
        .filter(Symptom.user_id == user_id, Symptom.symptom_date >= sym_cutoff)
        .order_by(Symptom.symptom_date.desc())
        .all()
    )
    if not symptoms_rows:
        symptoms_rows = (
            db.query(Symptom)
            .filter(Symptom.user_id == user_id)
            .order_by(Symptom.symptom_date.desc())
            .limit(20)
            .all()
        )

    symptom_scores: Dict[str, float] = {}
    for s in symptoms_rows:
        name = (s.symptom_name or "").strip().lower()
        score = SEVERITY_SCORE_MAP.get((s.severity or "").strip().lower(), 1.0)
        if "fatigue" in name or "tired" in name or "weak" in name:
            symptom_scores["fatigue"] = max(symptom_scores.get("fatigue", 0.0), score)
        elif "sleep" in name or "insomnia" in name:
            symptom_scores["sleep_trouble"] = max(symptom_scores.get("sleep_trouble", 0.0), score)
        elif "mood" in name or "depress" in name or "anxi" in name:
            symptom_scores["low_mood"] = max(symptom_scores.get("low_mood", 0.0), score)
        elif "brain" in name or "concentrat" in name or "fog" in name:
            symptom_scores["concentration_trouble"] = max(symptom_scores.get("concentration_trouble", 0.0), score)
        elif "appetite" in name:
            symptom_scores["appetite_change"] = max(symptom_scores.get("appetite_change", 0.0), score)

    # 4. Latest Lab Results per biomarker
    lab_rows = (
        db.query(LabResult)
        .filter(LabResult.user_id == user_id)
        .order_by(LabResult.test_date.desc(), LabResult.id.desc())
        .all()
    )
    lab_results: Dict[str, float] = {}
    latest_lab_date: Optional[str] = str(lab_rows[0].test_date) if lab_rows else None
    for lr in lab_rows:
        tname = (lr.test_name or "").strip().lower()
        val = float(lr.result_value)
        if ("hemoglobin" in tname or tname in ("hgb", "hb")) and "hemoglobin" not in lab_results:
            lab_results["hemoglobin"] = val
        elif "ferritin" in tname and "ferritin" not in lab_results:
            lab_results["ferritin"] = val
        elif "serum iron" in tname and "serum_iron" not in lab_results:
            lab_results["serum_iron"] = val
        elif ("vitamin d" in tname or "25(oh)d" in tname or "25-oh" in tname) and "vitamin_d" not in lab_results:
            lab_results["vitamin_d"] = val
        elif ("b12" in tname or "cobalamin" in tname) and "vitamin_b12" not in lab_results:
            lab_results["vitamin_b12"] = val
        elif "rbc folate" in tname and "rbc_folate" not in lab_results:
            lab_results["rbc_folate"] = val
        elif "folate" in tname and "folate" not in lab_results:
            lab_results["folate"] = val
        elif "calcium" in tname and "calcium" not in lab_results:
            lab_results["calcium"] = val
        elif "mcv" in tname and "mcv" not in lab_results:
            lab_results["mcv"] = val

    readiness = {
        "profile_complete": bool(hp and hp.age is not None and hp.gender is not None),
        "dietary_preference": profile_payload["dietary_preference"],
        "food_diary_days": num_days,
        "food_entries_count": len(entries),
        "avg_daily_calories": dietary_intake["calories"],
        "symptoms_count": len(symptoms_rows),
        "blood_tests_count": len(lab_rows),
        "latest_lab_date": latest_lab_date,
        "biomarkers_mapped": sorted(lab_results.keys()),
    }

    payload = {
        "profile": profile_payload,
        "dietary_intake": dietary_intake,
        "symptoms": symptom_scores,
        "lab_results": lab_results if lab_results else None,
    }
    return payload, readiness


def generate_recommendations(
    predictions: List[Dict[str, Any]],
    dietary_preference: str = "omnivore",
    max_items: int = 5,
) -> List[Dict[str, Any]]:
    """Generate practical, non-diagnostic recommendations for High/Moderate risk nutrients."""
    is_plant_based = dietary_preference.strip().lower() in ("vegan", "vegetarian")
    recs: List[Dict[str, Any]] = []

    for pred in predictions:
        if pred["risk_level"] not in ("High", "Moderate"):
            continue
        nutrient = pred["nutrient"]
        meta = RECOMMENDATION_CATALOG.get(nutrient)
        if not meta:
            continue
        foods = meta["plant_foods"] if is_plant_based else meta["omnivore_foods"]
        recs.append({
            "nutrient": nutrient,
            "risk_level": pred["risk_level"],
            "risk_pct": pred["risk_pct"],
            "title": meta["title"],
            "suggested_foods": foods,
            "absorption_tip": meta["tip"],
            "clinical_guidance": meta["clinical_note"],
        })
        if len(recs) >= max_items:
            break

    return recs
