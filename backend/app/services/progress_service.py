"""
Longitudinal Progress Service (4, 8, and 12-week tracking).

Aggregates chronological DeficiencyAssessment records, MealPlan / MealPlanItem
completion adherence, and FoodDiaryEntry logging consistency from PostgreSQL,
clearly separating recorded checkpoints from adherence-based projected checkpoints.
"""

from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.deficiency_assessment import DeficiencyAssessment
from app.models.food_diary import FoodDiaryEntry
from app.models.health_profile import HealthProfile
from app.models.meal_plan import MealPlan, MealPlanItem
from app.services.nutrition_targets import compute_daily_targets

NUTRIENT_DISPLAY_NAMES = {
    "iron": "Iron",
    "vitamin_d": "Vitamin D",
    "vitamin_b12": "Vitamin B12",
    "calcium": "Calcium",
    "folate": "Folate",
    "magnesium": "Magnesium",
    "zinc": "Zinc",
    "vitamin_a": "Vitamin A",
    "vitamin_c": "Vitamin C",
    "vitamin_b6": "Vitamin B6",
}

NUTRIENT_INTAKE_FIELDS: Dict[str, Tuple[str, str, str]] = {
    "iron": ("iron_mg", "iron_mg", "Iron"),
    "vitamin_b12": ("vitamin_b12_mcg", "vitamin_b12_mcg", "B12"),
    "calcium": ("calcium_mg", "calcium_mg", "Calcium"),
    "vitamin_d": ("vitamin_d_mcg", "vitamin_d_mcg", "Vit. D"),
    "folate": ("folate_mcg", "folate_mcg", "Folate"),
    "magnesium": ("magnesium_mg", "magnesium_mg", "Magnesium"),
    "zinc": ("zinc_mg", "zinc_mg", "Zinc"),
    "vitamin_a": ("vitamin_a_mcg", "vitamin_a_mcg", "Vit. A"),
    "vitamin_c": ("vitamin_c_mg", "vitamin_c_mg", "Vit. C"),
    "vitamin_b6": ("vitamin_b6_mg", "vitamin_b6_mg", "Vit. B6"),
}

DEFAULT_FOCUS_NUTRIENTS = ["iron", "vitamin_b12", "calcium", "vitamin_d"]


def _extract_risk_map(assessment: DeficiencyAssessment) -> Dict[str, Dict[str, Any]]:
    """Map nutrient key -> {risk_pct, risk_level} from an assessment's predictions JSON."""
    result: Dict[str, Dict[str, Any]] = {}
    for pred in assessment.predictions or []:
        nut = pred.get("nutrient")
        if not nut:
            continue
        risk_val = float(pred.get("risk_pct") or 0.0)
        result[nut] = {
            "risk_pct": round(risk_val, 1),
            "risk_level": pred.get("risk_level", "Low"),
        }
    return result


def _overall_risk(risk_map: Dict[str, Dict[str, Any]]) -> float:
    """Compute mean risk percentage across all tracked nutrients in an assessment."""
    if not risk_map:
        return 0.0
    vals = [v["risk_pct"] for v in risk_map.values()]
    return round(sum(vals) / len(vals), 1)


def _find_recorded_checkpoint(
    assessments: List[DeficiencyAssessment],
    baseline_dt,
    target_week: int,
) -> Optional[DeficiencyAssessment]:
    """
    Find a recorded DeficiencyAssessment near target_week (weeks after baseline).
    Matches assessments within [target_days - 10, target_days + 10] days of baseline,
    picking the closest to target_days.
    """
    if len(assessments) < 2:
        return None
    target_days = target_week * 7
    best: Optional[DeficiencyAssessment] = None
    best_diff = 10**9
    for a in assessments[1:]:
        delta_days = (a.created_at - baseline_dt).total_seconds() / 86400.0
        if delta_days < max(7.0, target_days - 10):
            continue
        if delta_days <= target_days + 10:
            diff = abs(delta_days - target_days)
            if diff < best_diff:
                best = a
                best_diff = diff
    return best


def _compute_nutrient_intake_bars(
    db: Session,
    user_id: int,
    cutoff_date: date,
    focus_nutrients: List[str],
) -> List[Dict[str, Any]]:
    """
    Compare early-window vs recent-window FoodDiaryEntry daily intake (% RDA)
    for focus nutrients so vertical progress bars reflect actual intake gains.
    """
    profile = db.query(HealthProfile).filter(HealthProfile.user_id == user_id).first()
    targets = compute_daily_targets(profile)["targets"]

    entries = (
        db.query(FoodDiaryEntry)
        .filter(
            FoodDiaryEntry.user_id == user_id,
            FoodDiaryEntry.entry_date >= cutoff_date,
        )
        .order_by(FoodDiaryEntry.entry_date.asc())
        .all()
    )

    daily_totals: Dict[date, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for entry in entries:
        e_date = entry.entry_date or date.today()
        for nut in focus_nutrients:
            col_name = NUTRIENT_INTAKE_FIELDS.get(nut, ("", "", ""))[0]
            if col_name:
                daily_totals[e_date][nut] += float(getattr(entry, col_name, 0.0) or 0.0)

    sorted_dates = sorted(daily_totals.keys())
    has_baseline_comparison = len(sorted_dates) >= 2
    if has_baseline_comparison:
        mid = max(1, len(sorted_dates) // 2)
        early_dates = sorted_dates[:mid]
        recent_dates = sorted_dates[mid:]
    elif len(sorted_dates) == 1:
        early_dates = sorted_dates
        recent_dates = sorted_dates
    else:
        early_dates = []
        recent_dates = []

    bars: List[Dict[str, Any]] = []
    for nut in focus_nutrients:
        meta = NUTRIENT_INTAKE_FIELDS.get(nut)
        if not meta:
            continue
        _, target_key, short_label = meta
        target_val = float(targets.get(target_key) or 1.0)
        if early_dates:
            early_avg = sum(daily_totals[d][nut] for d in early_dates) / len(early_dates)
            recent_avg = sum(daily_totals[d][nut] for d in recent_dates) / len(recent_dates)
            baseline_rda_pct = round(min(200.0, (early_avg / target_val) * 100.0), 1)
            current_rda_pct = round(min(200.0, (recent_avg / target_val) * 100.0), 1)
            intake_gain_pct = round(current_rda_pct - baseline_rda_pct, 1) if has_baseline_comparison else 0.0
        else:
            baseline_rda_pct = 0.0
            current_rda_pct = 0.0
            intake_gain_pct = 0.0

        bars.append({
            "nutrient": nut,
            "display_name": NUTRIENT_DISPLAY_NAMES.get(nut, short_label),
            "short_label": short_label,
            "baseline_rda_pct": baseline_rda_pct,
            "current_rda_pct": current_rda_pct,
            "intake_gain_pct": intake_gain_pct,
            "bar_height_pct": round(max(0.0, min(100.0, current_rda_pct)), 1),
            "has_baseline_comparison": has_baseline_comparison,
            "has_intake_data": len(sorted_dates) > 0,
        })

    return bars


def compute_longitudinal_progress(
    db: Session,
    user_id: int,
    weeks: int = 12,
) -> Dict[str, Any]:
    """Compute 4, 8, or 12-week deficiency risk trend, nutrient deltas, and adherence."""
    window_days = weeks * 7
    cutoff_date = date.today() - timedelta(days=window_days - 1)

    # 1. Chronological deficiency assessments (deduplicated to latest snapshot per calendar day)
    raw_assessments = (
        db.query(DeficiencyAssessment)
        .filter(DeficiencyAssessment.user_id == user_id)
        .order_by(DeficiencyAssessment.created_at.asc(), DeficiencyAssessment.id.asc())
        .all()
    )
    daily_snapshots: Dict[date, DeficiencyAssessment] = {}
    for a in raw_assessments:
        snap_date = a.created_at.date() if a.created_at else date.today()
        daily_snapshots[snap_date] = a
    assessments = [daily_snapshots[d] for d in sorted(daily_snapshots.keys())]

    # 2. Active meal plan adherence strictly from the active meal plan
    plans = (
        db.query(MealPlan)
        .filter(MealPlan.user_id == user_id, MealPlan.is_active.is_(True))
        .order_by(MealPlan.created_at.desc())
        .all()
    )
    all_items: List[MealPlanItem] = []
    for p in plans:
        all_items.extend(p.items or [])
    total_meals = len(all_items)
    completed_meals = sum(1 for it in all_items if it.is_completed)
    plan_adherence_pct = round((completed_meals / total_meals) * 100.0, 1) if total_meals > 0 else 0.0

    # 3. Food diary logging consistency in the selected window
    diary_dates = (
        db.query(FoodDiaryEntry.entry_date)
        .filter(
            FoodDiaryEntry.user_id == user_id,
            FoodDiaryEntry.entry_date >= cutoff_date,
        )
        .distinct()
        .all()
    )
    logged_days = len(diary_dates)
    diary_consistency_pct = round(min(100.0, (logged_days / float(window_days)) * 100.0), 1)

    if not assessments:
        checkpoint_weeks = [w for w in (0, 4, 8, 12) if w <= weeks]
        intake_bars = _compute_nutrient_intake_bars(db, user_id, cutoff_date, DEFAULT_FOCUS_NUTRIENTS)
        return {
            "weeks": weeks,
            "has_assessments": False,
            "assessments_count": 0,
            "summary": {
                "baseline_risk_pct": None,
                "current_risk_pct": None,
                "risk_reduction_delta": None,
                "plan_adherence_pct": plan_adherence_pct,
                "completed_meals": completed_meals,
                "total_meals": total_meals,
                "diary_consistency_pct": diary_consistency_pct,
                "logged_days": logged_days,
                "window_days": window_days,
            },
            "checkpoints": [
                {
                    "week": w,
                    "label": "Baseline" if w == 0 else f"Week {w}",
                    "data_type": "projected",
                    "overall_risk_pct": None,
                    "adherence_pct": plan_adherence_pct,
                    "top_nutrients": {},
                    "assessed_at": None,
                }
                for w in checkpoint_weeks
            ],
            "nutrient_deltas": [],
            "nutrient_intake_bars": intake_bars,
        }

    baseline = assessments[0]
    latest = assessments[-1]
    baseline_map = _extract_risk_map(baseline)
    latest_map = _extract_risk_map(latest)

    baseline_risk_pct = _overall_risk(baseline_map)
    current_risk_pct = _overall_risk(latest_map)
    risk_reduction_delta = round(current_risk_pct - baseline_risk_pct, 1)

    # Top 4 nutrients by baseline risk for multi-line checkpoint chart
    sorted_nutrients = sorted(
        baseline_map.keys(),
        key=lambda n: baseline_map[n]["risk_pct"],
        reverse=True,
    )
    top_4_nutrients = sorted_nutrients[:4]

    # Per-nutrient deltas
    nutrient_deltas: List[Dict[str, Any]] = []
    for nut in sorted_nutrients:
        b_val = baseline_map[nut]["risk_pct"]
        c_info = latest_map.get(nut, baseline_map[nut])
        c_val = c_info["risk_pct"]
        delta = round(c_val - b_val, 1)
        if delta <= -1.0:
            status = "improved"
        elif delta >= 1.0:
            status = "worsened"
        else:
            status = "stable"
        nutrient_deltas.append({
            "nutrient": nut,
            "display_name": NUTRIENT_DISPLAY_NAMES.get(nut, nut.replace("_", " ").title()),
            "baseline_risk": b_val,
            "current_risk": c_val,
            "delta": delta,
            "risk_level": c_info["risk_level"],
            "status": status,
        })

    # Build 0, 4, 8, 12-week checkpoints up to `weeks`
    checkpoint_weeks = [w for w in (0, 4, 8, 12) if w <= weeks]
    adherence_factor = (plan_adherence_pct / 100.0) * 0.65 + (diary_consistency_pct / 100.0) * 0.35

    checkpoints: List[Dict[str, Any]] = []
    for w in checkpoint_weeks:
        if w == 0:
            checkpoints.append({
                "week": 0,
                "label": "Baseline",
                "data_type": "recorded",
                "overall_risk_pct": baseline_risk_pct,
                "adherence_pct": plan_adherence_pct,
                "top_nutrients": {n: baseline_map[n]["risk_pct"] for n in top_4_nutrients},
                "assessed_at": baseline.created_at.isoformat(),
            })
            continue

        recorded = _find_recorded_checkpoint(assessments, baseline.created_at, w)
        if recorded is not None:
            rec_map = _extract_risk_map(recorded)
            checkpoints.append({
                "week": w,
                "label": f"Week {w}",
                "data_type": "recorded",
                "overall_risk_pct": _overall_risk(rec_map),
                "adherence_pct": plan_adherence_pct,
                "top_nutrients": {
                    n: rec_map[n]["risk_pct"] for n in top_4_nutrients if n in rec_map
                },
                "assessed_at": recorded.created_at.isoformat(),
            })
        else:
            # Transparently project risk reduction based on observed adherence & diary consistency
            reduction_rate = min(0.45, 0.12 * (0.35 + 0.65 * adherence_factor) * (w / 4.0))
            proj_overall = round(max(5.0, current_risk_pct * (1.0 - reduction_rate)), 1)
            proj_top = {
                n: round(max(5.0, latest_map.get(n, baseline_map[n])["risk_pct"] * (1.0 - reduction_rate)), 1)
                for n in top_4_nutrients
            }
            checkpoints.append({
                "week": w,
                "label": f"Week {w}",
                "data_type": "projected",
                "overall_risk_pct": proj_overall,
                "adherence_pct": plan_adherence_pct,
                "top_nutrients": proj_top,
                "assessed_at": None,
            })

    intake_focus = top_4_nutrients if len(top_4_nutrients) >= 4 else DEFAULT_FOCUS_NUTRIENTS
    nutrient_intake_bars = _compute_nutrient_intake_bars(db, user_id, cutoff_date, intake_focus)

    return {
        "weeks": weeks,
        "has_assessments": True,
        "assessments_count": len(assessments),
        "raw_assessments_count": len(raw_assessments),
        "summary": {
            "baseline_risk_pct": baseline_risk_pct,
            "current_risk_pct": current_risk_pct,
            "risk_reduction_delta": risk_reduction_delta,
            "plan_adherence_pct": plan_adherence_pct,
            "completed_meals": completed_meals,
            "total_meals": total_meals,
            "diary_consistency_pct": diary_consistency_pct,
            "logged_days": logged_days,
            "window_days": window_days,
        },
        "checkpoints": checkpoints,
        "nutrient_deltas": nutrient_deltas,
        "nutrient_intake_bars": nutrient_intake_bars,
    }
