# NutriWise Milestone 2 — FastAPI & PostgreSQL Integration Spec (`api_integration_spec.md`)

**Model:** [`backend/app/models/deficiency_assessment.py`](../../backend/app/models/deficiency_assessment.py) (`DeficiencyAssessment`)  
**Service:** [`backend/app/services/deficiency_service.py`](../../backend/app/services/deficiency_service.py) (`get_predictor`, `aggregate_user_data`, `generate_recommendations`)  
**Router:** [`backend/app/routers/deficiency_risk.py`](../../backend/app/routers/deficiency_risk.py)  
**Registration:** [`backend/app/main.py`](../../backend/app/main.py) (preloads `DeficiencyRiskPredictor` singleton in `lifespan`)

---

## 1. Database Table (`deficiency_assessments`)

Auto-created on FastAPI startup via `Base.metadata.create_all(bind=engine)` without altering any Milestone 1 tables (`users`, `health_profiles`, `food_items`, `food_diary_entries`, `symptoms`, `lab_results`):

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER` (PK) | Auto-increment ID |
| `user_id` | `INTEGER` (FK -> `users.id`, `ON DELETE CASCADE`) | Indexed owner ID |
| `created_at` | `DATETIME` (UTC) | Indexed timestamp |
| `top_risk_level` | `VARCHAR(20)` | `"High"`, `"Moderate"`, or `"Low"` |
| `data_snapshot` | `JSON` | Readiness summary (`profile_complete`, `food_diary_days`, `symptoms_count`, `blood_tests_count`, `latest_lab_date`, `biomarkers_mapped`) |
| `predictions` | `JSON` | Full 10-nutrient prediction list (initial/updated risk, SHAP `contributing_factors`, `lab_evidence`, `confidence_level`) |
| `recommendations` | `JSON` | Tailored dietary & clinical guidance list |

---

## 2. Registered Endpoints (`/api/deficiency-risk`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/deficiency-risk/assess` | JWT Bearer | Aggregates `HealthProfile`, 7-day avg `FoodDiaryEntry`, active `Symptom`, and latest `LabResult`; runs cached `DeficiencyRiskPredictor`; saves `DeficiencyAssessment`; returns assessment + readiness + recommendations. |
| `GET` | `/api/deficiency-risk/history` | JWT Bearer | Returns up to 20 saved assessments for `current_user`, ordered newest first. |
| `GET` | `/api/deficiency-risk/history/{assessment_id}` | JWT Bearer | Returns a single saved assessment owned by `current_user` (`404` if missing or owned by another user). |
| `POST` | `/api/deficiency-risk/predict` | Public (Pydantic validated) | Direct prediction endpoint for testing/demo payloads (`422` on invalid bounds, e.g., `age < 18`). |

---

## 3. PostgreSQL Data Aggregation & Missing-Data Handling

- **Health Profile Missing:** Defaults to `age=30`, `gender="female"`, sex-specific median height/weight; sets `readiness.profile_complete = false`.
- **Food Diary:** Averages daily totals across the last 7 days (falling back to latest logged days if none in the last 7 days); if 0 meals logged, dietary intakes default to `0.0` and `confidence_level` drops accordingly.
- **Symptoms:** Maps latest 14-day `Symptom` entries (`mild=1`, `moderate=2`, `severe=3`) to `fatigue`, `sleep_trouble`, `low_mood`, `concentration_trouble`, `appetite_change`.
- **Lab Results:** Takes the most recent `LabResult` per biomarker (`Hemoglobin`, `Ferritin`, `Serum Iron`, `Vitamin D`, `Vitamin B12`, `Folate`, `RBC Folate`, `Calcium`, `MCV`).

---

## 4. Manual PostgreSQL Verification Guide

Start the FastAPI server from `backend/`:
```powershell
cd backend
.\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

Verify PostgreSQL is active:
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health/db"
```

Test `POST /api/deficiency-risk/predict` directly:
```powershell
$body = '{"profile":{"age":29,"gender":"female","height_cm":163,"weight_kg":55},"dietary_intake":{"calories":1450,"iron_mg":6.5,"vitamin_d_mcg":2.1},"symptoms":{"fatigue":3},"lab_results":{"ferritin":9.5}}'
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/deficiency-risk/predict" -ContentType "application/json" -Body $body
```

Test authenticated `POST /api/deficiency-risk/assess` and `GET /api/deficiency-risk/history`:
```powershell
$login = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/auth/login" -ContentType "application/json" -Body '{"email":"YOUR_EMAIL","password":"YOUR_PASSWORD"}'
$headers = @{ Authorization = "Bearer $($login.access_token)" }
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/deficiency-risk/assess" -Headers $headers
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/api/deficiency-risk/history" -Headers $headers
```

---

## 5. Live PostgreSQL Verification Results

- **`POST /api/deficiency-risk/predict`:** HTTP `200`, `10` predictions, `inference_ms = 148.08 ms`, `blood_tests_applied = 1`, `top_risk_level = High`.
- **`POST /api/deficiency-risk/assess` (PostgreSQL):** HTTP `200`, `assessment_id = 1`, `inference_ms = 69.54 ms`, `readiness` (`profile_complete=True`, `dietary_preference=vegan`, `food_diary_days=1`, `food_entries_count=5`, `symptoms_count=3`, `blood_tests_count=3`), `high_risk_count = 8`, `low_risk_count = 2`, `blood_tests_applied = 2`.
- **`GET /api/deficiency-risk/history` (PostgreSQL):** HTTP `200`, returned persisted assessment `id = 1` with `data_snapshot`, `predictions`, and `recommendations`.

