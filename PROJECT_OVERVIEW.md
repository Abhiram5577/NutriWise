# NutriWise Project Overview

## Purpose

NutriWise is a nutrition tracking and informational risk-insight application. Its implemented flows let users register, record basic health profile data, log foods, symptoms, and lab measurements, request model-generated nutrient-risk estimates, receive food suggestions, generate a seven-day meal plan, search recipes, and view calculated adherence summaries. The code presents risk estimates and dietary information; it should not be interpreted as a diagnosis.

## Technology

- **Frontend:** React 18, React Router, Axios, Vite, plain CSS.
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, Uvicorn.
- **Database:** SQLAlchemy supports PostgreSQL via psycopg and has a SQLite connection branch. The default configured URL is local PostgreSQL. Tables are created at application startup; no migration scripts were found in the repository inventory.
- **Authentication:** bcrypt password hashes and JWT bearer tokens.
- **Machine learning:** scikit-learn/Random Forest and XGBoost model artifacts, feature/scaler artifacts, and a separate FastAPI inference API. The backend also has an in-process predictor fallback.
- **External services:** Open Food Facts food lookup; TheMealDB recipe search. Local curated food/recipe fallbacks exist. README mentions USDA and Edamam, but active use of those services was not established in the inspected service code.

## User-facing screens

| Route | Screen | Main purpose |
|---|---|---|
| `/` | Dashboard | Navigation, API/database status, meal planner, progress tracker |
| `/food-diary` | Food Diary | Search foods and create/edit/delete daily entries |
| `/health-profile` | Health Profile | Create and update biometrics and diet preferences |
| `/symptoms` | Symptoms | Track symptom severity and dates |
| `/blood-tests` | Blood Tests | Record and manage lab results |
| `/ai-insights` | AI Insights | Request predictions and recommendations |
| `/login` | Login | Authenticate |
| `/register` | Register | Create an account |

Protected screens redirect to login when there is no authenticated user. The app has no explicit not-found route in `App.jsx`.

## Backend routes

Route decorators expose the following route groups (some groups have duplicate URL aliases):

- `/api/health`, `/api/health/db`, `/`
- `/api/auth/register`, `/api/auth/login`, `/api/auth/me`
- `/api/food-diary/` CRUD, `/date/{date}`, `/{id}`
- `/api/health-profile/` GET/POST/PUT
- `/api/symptoms/` CRUD and `/date/{date}`
- `/api/lab-results/` CRUD and `/date/{date}`
- `/api/nutrition/search`
- `/api/predict/me`, `/api/predict/demo`, `/api/predict`, `/api/predict/from-app` (some also have unprefixed aliases)
- `/api/recommendations/me`, `/api/recommendations/demo`, `/api/recommendations/catalog` (some also have unprefixed aliases)
- `/meal-plans/current`, `/meal-plans/generate` and additional `/api/meal-plans/...` aliases
- `/recipes`, `/recipes/{id}` and `/api/recipes/...` aliases
- `/progress/me`, `/api/progress/me`

## Database models

`User`, `HealthProfile`, `FoodDiaryEntry`, `Symptom`, `LabResult`, `MealPlan`, and `MealPlanDay`. Diary, symptom, lab, and plan records carry a user or plan foreign key. JSON columns store meal slots, daily nutrient estimates, and target deficiencies.

## Important limits of this review

This is a static source review. I did not start the app, connect to PostgreSQL, call external APIs, inspect the ignored `.env` contents, or run the tests. Thus the report describes implemented source paths, not verified deployment behavior. The repository has pre-existing uncommitted edits in `frontend/src/api/api.test.js` and `tests/test_performance_stress.py`; those were not changed.
