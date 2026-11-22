# Bug Report and Audit Findings

Static review only: no application startup, DB connection, external API call, or automated test execution was performed. Severity reflects likely effect if the described path is exercised.

## Confirmed source-level issues

| ID | Problem | Affected files | Severity | Evidence / reproduction | Recommended fix | Regression risk |
|---|---|---|---|---|---|---|
| NW-001 | Meal-plan response can reject a generated plan with no target deficiencies. | `backend/app/models/meal_plan.py`, `backend/app/routers/meal_plans.py`, `backend/app/schemas/meal_plan.py` | High | Generate with an empty/default request: service can persist `plan_data["target_deficiencies"]` as null, while `MealPlanResponse.target_deficiencies` is a required `List[str]`. FastAPI response validation may produce 500. | Align persistence and response contract: normalize missing targets to an empty list or make response nullable, based on intended API contract; add endpoint coverage. | Medium: consumers may rely on nullable vs empty semantics. |
| NW-002 | Remote recipe results may not open in recipe detail endpoint. | `backend/app/services/recipe_service.py`, `backend/app/routers/recipes.py`, `frontend/src/components/MealPlanner.jsx` | Medium | Search can return TheMealDB IDs such as `themealdb_<id>`. `get_recipe_by_id` searches only `LOCAL_RECIPES`; request the returned remote ID to observe not-found. | Resolve remote IDs through TheMealDB lookup, or prevent UI from treating remote results as locally resolvable. | Medium: affects recipe result behavior and external service dependency. |
| NW-003 | Progress “projected deficiency risk” is a heuristic, not a measured or ML-derived risk trajectory. | `backend/app/services/progress_service.py`, `frontend/src/components/LongitudinalTracker.jsx` | Medium | Inspect formula: baseline is fixed at 65 and reduction depends on adherence; lab rows are imported but unused. UI describes the value as a model prediction. | Reconcile label and calculation with product intent; explain the metric as an estimate if retained, or use validated data/model if intended. | Medium/high: changing meaning or scale affects users and UI consumers. |
| NW-004 | Duplicate route aliases expose the same operations under inconsistent URL prefixes. | `backend/app/routers/meal_plans.py`, `recipes.py`, `progress.py`, `prediction.py`, `recommendations.py` | Low | Route decorators combine router prefixes with both `/api/...` and unprefixed paths. OpenAPI/runtime has multiple aliases for the same handlers. | Choose and document one canonical route prefix, preserving compatibility aliases only if required. | Medium: removing aliases can break existing callers. |

## Confirmed configuration/source mismatches

| ID | Problem | Affected files | Severity | Evidence / reproduction | Recommended fix | Regression risk |
|---|---|---|---|---|---|---|
| NW-005 | Default ML service URL and standalone launch port disagree. | `backend/app/routers/prediction.py`, `ml/src/api.py` | High | Backend defaults to `http://127.0.0.1:8001`; ML module's `__main__` launches Uvicorn on port 8000, also the backend README port. In-process fallback may conceal the mismatch when artifacts are available. | Define one explicit service launch/configuration contract and document it; verify both separate-service and fallback paths. | Medium: deployment/process changes can affect inference availability. |
| NW-006 | Personal prediction and recommendation payloads omit saved lab results. | `backend/app/routers/prediction.py`, `backend/app/routers/recommendations.py`, `backend/app/models/lab_result.py`, `ml/src/integration.py` | Medium | Routes query health profile, diary, and symptoms; neither queries `LabResult`. README says lab panels participate in risk assessment. | Confirm intended model inputs and either wire validated lab features or correct product documentation/UI claims. | High: model feature semantics and output can materially change. |
| NW-007 | ML API CORS permits all origins with credentials. | `ml/src/api.py` | Medium | Middleware has `allow_origins=["*"]` and `allow_credentials=True`. | Restrict origins to intended clients and verify browser behavior. | Low/medium: may block currently relied-on origins until configured. |
| NW-008 | Known development JWT secret is used when configuration is absent. | `backend/app/config.py` | High in deployed environment; Low locally | `SECRET_KEY` defaults to `dev-secret-key-change-in-production`. Actual ignored environment overrides were not inspected. | Fail closed for non-development deployments and keep the development fallback limited to local use. | Medium: startup behavior changes when deployment configuration is incomplete. |

## Suspected / runtime-dependent concerns

| ID | Concern | Affected files | Severity | What remains unverified |
|---|---|---|---|---|
| NW-009 | Dependency compatibility, startup, and actual database behavior may differ from README. | `backend/requirements.txt`, `backend/app/database.py`, `.env` | Medium | No environment contents were read; no installation or startup was run. SQLAlchemy connection code rewrites PostgreSQL URL to psycopg v3 and includes a SQLite branch. |
| NW-010 | Production CORS may be too narrow or misconfigured. | `backend/app/main.py`, `frontend/src/api/client.js`, `frontend/vite.config.js` | Medium | Backend allows only localhost Vite origins; deployment origin and `VITE_API_URL` are unknown. |
| NW-011 | Frontend endpoint integration may have unhandled edge cases beyond source-obvious mismatches. | `frontend/src/api/`, `frontend/src/pages/`, backend routers | Medium | No browser interaction or frontend build/tests were run. |
| NW-012 | ML artifact loading may fail depending on Python/library versions or working directory. | `ml/src/predictor.py`, `ml/models/`, `ml/data/artifacts/`, `backend/app/routers/prediction.py` | High if inference is unavailable | Large serialized assets are present, but loading and inference were not exercised. |

## Security observations

Personal data routes inspected generally scope database queries by the authenticated user's ID. Public demo/direct prediction routes accept supplied data and should remain clearly separated from personal records. JWT localStorage storage increases exposure to any same-origin script injection; no XSS was identified in this static pass, so this is an architectural consideration rather than a confirmed exploit. Password hashing truncates encoded input at bcrypt's 72-byte limit; passwords sharing the same first 72 UTF-8 bytes will hash equivalently. Whether the UI/schema limits password length was not fully verified here.

## Unverified

I did not run tests or servers, connect to PostgreSQL, inspect `.env` values, validate all UI states, contact third-party services, or verify deployed settings. The workspace already had modifications to `frontend/src/api/api.test.js` and `tests/test_performance_stress.py`; they were left unchanged.
