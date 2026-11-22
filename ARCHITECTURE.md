# NutriWise Architecture

## Component diagram

```mermaid
flowchart LR
  User[User] --> UI[React 18 + Vite single-page app]
  UI --> Router[React Router pages and components]
  Router --> Axios[Shared Axios client]
  Axios -->|HTTP JSON + JWT bearer token| API[FastAPI backend]
  API --> Auth[JWT and bcrypt authentication]
  API --> ORM[SQLAlchemy models and sessions]
  ORM --> DB[(PostgreSQL by default; SQLite URL supported)]
  API --> Prediction[Prediction router]
  Prediction -->|HTTP request| MLAPI[Separate ML FastAPI service]
  Prediction -. if HTTP service unreachable .-> InProc[In-process predictor fallback]
  MLAPI --> Predictor[Feature integration and saved classifiers/scalers]
  InProc --> Predictor
  API --> FoodSvc[Nutrition service]
  FoodSvc --> OFF[Open Food Facts]
  FoodSvc -. fallback .-> FoodCatalog[Curated local food data]
  API --> RecipeSvc[Recipe service]
  RecipeSvc --> MealDB[TheMealDB]
  RecipeSvc -. fallback .-> RecipeCatalog[Curated local recipes]
```

## Request and data flow

1. The React app stores the JWT in browser `localStorage`. Its shared Axios instance sends requests to `VITE_API_URL`, or defaults to `http://localhost:8000`.
2. FastAPI route handlers use dependencies for database sessions and, for personal endpoints, `get_current_user` to decode the bearer token and load the user.
3. SQLAlchemy models map users and their profile, food, symptom, lab, and meal-plan records to database tables. Personal queries generally filter by the authenticated user's ID.
4. The prediction route reads profile, same-day diary entries, and symptoms, builds a payload, then forwards it to the ML API. On connection/timeout failures it attempts to load the same predictor in-process.
5. The ML integration transforms app-level values into model features; the predictor uses serialized model and scaler artifacts under `ml/`.
6. Recommendation service ranks a local catalog using returned risk data and dietary/allergen filters. Nutrition and recipe services may call external public APIs and use local fallback data.
7. The progress service aggregates historical diary and symptom rows into 4/8/12-week summaries. Its risk-index figure is formula-derived.

## Source locations

- Frontend route composition: `frontend/src/App.jsx`
- Authentication state and token storage: `frontend/src/context/AuthContext.jsx`
- API configuration: `frontend/src/api/client.js`
- Backend app, CORS, router registration: `backend/app/main.py`
- Database configuration/session factory: `backend/app/database.py`, `backend/app/config.py`
- API controllers: `backend/app/routers/`
- Database models and request/response schemas: `backend/app/models/`, `backend/app/schemas/`
- Business services: `backend/app/services/`
- ML API, integration, and predictor: `ml/src/api.py`, `ml/src/integration.py`, `ml/src/predictor.py`

## Deployment uncertainty

The source contains both an HTTP ML-service path and an in-process fallback. The backend defaults to port 8001 for the ML service, while `ml/src/api.py` runs on port 8000 in its `__main__` block; deployment configuration may override this. No container/orchestration files were found in the repository inventory, so the intended process topology could not be confirmed.
