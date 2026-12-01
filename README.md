# NutriWise

**AI-Powered Nutrition & Deficiency Risk Intelligence**

NutriWise is a full-stack nutritional intelligence platform that combines daily food diary tracking, clinical lab biomarker parsing, symptom logging, and multi-modal machine learning to detect micronutrient deficiency risks early and translate them into restriction-aware food recommendations, supplement guidance, and personalized 7-day meal plans.

---

## Key Features

- **10-Micronutrient Food Diary**: Log daily meals via **USDA FoodData Central**, **OpenFoodFacts** fallback search, or manual entry, tracking calories, macros, fiber, and 10 key micronutrients (*Iron, Vitamin D, Vitamin B12, Calcium, Folate, Magnesium, Zinc, Vitamin A, Vitamin C, Vitamin B6*) against personalized RDA targets.
- **Multi-Modal AI Deficiency Risk Assessment**: Combines dietary intake, 10 clinical symptoms, health profile biometrics, and blood test biomarkers (with PDF lab report upload and manual entry/editing) to predict deficiency risk percentages with partial-day confidence calibration.
- **Restriction-Aware Food Recommendations & Supplement Guidance**: Recommends nutrient-dense whole foods and structured supplement guidance filtered strictly by dietary preference (*Omnivore, Vegetarian, Eggetarian, Vegan, Pescatarian, Keto, Paleo*) and allergen exclusions, with live USDA per-100g verification.
- **7-Day Personalized Meal Planner**: Generates balanced 7-day meal plans tailored to detected deficiencies and dietary restrictions, featuring meal completion tracking, smart single-meal replacement, one-click **Log to Food Diary** (with same-day duplicate protection), and a full **Recipe Modal**.
- **Longitudinal Progress Tracking (4 / 8 / 12 Weeks)**: Tracks recorded vs. projected deficiency risk trajectories, active-plan adherence (`%` and `X/Y meals`), food diary consistency, and baseline-to-current micronutrient intake gains.
- **Personal Health Dashboard**: Displays quick-start onboarding checklists for new accounts, KPI cards, daily nutrient summaries, deficiency risk cards, and a heat-mapped Food Diary Calendar.
- **Account & Security**: JWT access + refresh token rotation, password complexity enforcement, and `token_version` session invalidation across all other tabs/devices upon password change.

---

## Tech Stack

- **Frontend**: React 18, React Router v6, Vite 5, Axios, Vitest
- **Backend**: FastAPI, Uvicorn, SQLAlchemy 2.0, Pydantic v2, Alembic, `python-jose` (HS256 JWT), `bcrypt`, `pypdf`, `httpx`
- **Database**: PostgreSQL 16 (production & primary dev) with automatic SQLite fallback (`nutriwise_dev.db`) for offline local development
- **Machine Learning**: `ml/` pipeline (scikit-learn / trained deficiency risk models & clinical biomarker integration)
- **External APIs**: USDA FoodData Central, OpenFoodFacts, TheMealDB (recipe lookup fallback)
- **Containerization & Cloud**: Docker, Docker Compose (`docker-compose.prod.yml`), Nginx reverse proxy, HIPAA-aware deployment guide (`DEPLOYMENT.md`)

---

## Project Structure

```text
NutriWise/
├── backend/
│   ├── alembic/                 # Database migrations
│   ├── app/
│   │   ├── models/              # SQLAlchemy ORM models (User, HealthProfile, FoodDiaryEntry, LabResult, MealPlan, etc.)
│   │   ├── routers/             # FastAPI route handlers (/api/auth, /api/food-diary, /api/deficiency-risk, etc.)
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   ├── services/            # Business logic (ML inference, nutrition targets, meal planner, progress, USDA/OpenFoodFacts)
│   │   ├── auth.py              # JWT creation, verification, token_version checks, password hashing
│   │   ├── config.py            # Environment-backed Settings
│   │   ├── database.py          # PostgreSQL + SQLite fallback engine & session management
│   │   └── main.py              # FastAPI app, CORS, startup schema checks, router mounting
│   ├── tests/
│   │   └── load_stress_test.py  # Async load & latency benchmark suite (10/25/50 concurrent requests)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                 # Axios client + module API wrappers
│   │   ├── components/          # AppLayout, Navbar, InfoTooltip, dashboard widgets, RecipeModal
│   │   ├── constants/           # Shared dietary, allergen, goal, and activity options
│   │   ├── context/             # AuthContext
│   │   └── pages/               # Dashboard, FoodDiary, Symptoms, BloodTests, AiInsights, FoodRecommendations, MealPlanner, ProgressTracking, HealthProfile, Onboarding, Profile, Settings, Notifications
│   ├── Dockerfile
│   ├── package.json
│   └── vite.config.js
├── ml/                          # ML datasets, training scripts, saved models, and documentation
├── docker-compose.prod.yml      # Production PostgreSQL + FastAPI + Nginx frontend stack
├── DEPLOYMENT.md                # HIPAA-aware cloud deployment & hardening checklist
└── README.md
```

---

## Getting Started

### Prerequisites

- **Python** 3.11+
- **Node.js** 18+ and `npm`
- **PostgreSQL** 16+ (optional for local dev; falls back to SQLite if PostgreSQL is not running)

### Environment Variables (`backend/.env`)

Create `backend/.env` based on `backend/app/config.py`:

```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/nutriwise
SECRET_KEY=replace-with-a-strong-256-bit-secret-key
ENVIRONMENT=development
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
USDA_API_KEY=DEMO_KEY
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### Local Development Setup

**1. Backend (FastAPI / Uvicorn)**

```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --reload-dir app --port 8000
```

**2. Frontend (Vite / React)**

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

### Production Deployment (Docker Compose)

Configure `.env.production` from `.env.production.example` and launch the stack:

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

For TLS termination, database encryption, audit logging, and cloud hardening details, see [DEPLOYMENT.md](DEPLOYMENT.md).

---

## Core API Endpoints

| Module | Endpoints |
| :--- | :--- |
| **Health** | `GET /api/health` |
| **Auth & Account** | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/refresh`, `GET /api/auth/me`, `PUT /api/auth/me`, `POST /api/auth/change-password`, `DELETE /api/auth/me` |
| **Health Profile** | `GET /api/health-profile`, `POST /api/health-profile`, `PUT /api/health-profile` |
| **Food Diary & Nutrition** | `GET /api/nutrition/search`, `GET /api/food-diary`, `POST /api/food-diary`, `PUT /api/food-diary/{id}`, `DELETE /api/food-diary/{id}`, `GET /api/food-diary/summary?days=30` |
| **Symptoms & Blood Tests** | `GET /api/symptoms`, `POST /api/symptoms`, `PUT /api/symptoms/{id}`, `DELETE /api/symptoms/{id}`, `GET /api/lab-results/`, `POST /api/lab-results/batch`, `POST /api/lab-results/parse-pdf`, `PUT /api/lab-results/{id}`, `DELETE /api/lab-results/{id}` |
| **AI Deficiency Risk** | `POST /api/deficiency-risk/assess`, `GET /api/deficiency-risk/history`, `GET /api/deficiency-risk/{id}` |
| **Food Recommendations** | `GET /api/food-recommendations/`, `GET /api/food-recommendations/verify-food` |
| **Meal Planner & Recipes** | `POST /api/meal-plans/generate`, `GET /api/meal-plans/current`, `PATCH /api/meal-plans/items/{id}/toggle`, `PATCH /api/meal-plans/items/{id}/replace`, `POST /api/meal-plans/items/{id}/log-diary`, `GET /api/recipes/for-meal/{id}` |
| **Progress Tracking** | `GET /api/progress/longitudinal?weeks=12` |

---

## Testing & Load Benchmarks

### Frontend Build & Unit Tests

```bash
npm --prefix frontend run build
npm --prefix frontend test -- --run
```

### Backend Async Load & Stress Test

Run the concurrency benchmark (`10`, `25`, and `50` concurrent requests across 6 core endpoints) against PostgreSQL:

```bash
backend/venv/Scripts/python backend/tests/load_stress_test.py
```

Verified benchmark run against `localhost:5432/nutriwise` achieved **100.0% success rate** across all 6 tested endpoints (`/api/health`, `/api/food-diary/summary`, `/api/deficiency-risk/history`, `/api/food-recommendations/`, `/api/meal-plans/current`, `/api/progress/longitudinal`) at 10, 25, and 50 concurrent requests (`~7–25 ms` P50 on `/api/health`, `~34–470 ms` P50 on authenticated database-backed endpoints).

---

## Medical Disclaimer

NutriWise is intended for informational and educational wellness tracking only. It does not provide medical advice, clinical diagnosis, or treatment. Always consult a qualified healthcare professional before making dietary changes or starting supplements based on lab results or deficiency risk estimates.
