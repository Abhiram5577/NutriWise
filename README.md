# 🥗 NutriWise — AI-Powered Nutrition Intelligence System

A full-stack nutrition health application built with React, FastAPI, and PostgreSQL.

## 📋 Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18 + Vite 5 |
| Backend | Python + FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy 2.0 |
| API Communication | REST (Axios) |

## 🚀 Getting Started

### Prerequisites

- **Node.js** ≥ 18
- **Python** ≥ 3.10
- **PostgreSQL** ≥ 14

### 1. Clone and Navigate

```bash
git clone <your-repo-url>
cd NutriWise
```

### 2. Set Up PostgreSQL

Create a database named `nutriwise`:

```sql
CREATE DATABASE nutriwise;
```

Update `backend/.env` with your credentials if they differ from the defaults:

```
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/nutriwise
```

### 3. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (macOS/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start the server
uvicorn app.main:app --reload --port 8000
```

The API will be available at **http://localhost:8000**.
Interactive docs at **http://localhost:8000/docs**.

### 4. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

The app will be available at **http://localhost:5173**.

## 🔍 API Endpoints

### Health Checks
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Server health check |
| GET | `/api/health/db` | Database connectivity check |

### Authentication (JWT)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | User registration with bcrypt hashing |
| POST | `/api/auth/login` | User login returning JWT access token |
| GET | `/api/auth/me` | Fetch authenticated user details |

### ML Predictions & Risk Assessment
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/predict/me` | Run personalized deficiency risk analysis for authenticated user |
| POST | `/api/predict/demo` | Run simulated scenario assessment (demo archetypes) |
| POST | `/api/predict` | Direct raw-feature prediction endpoint |
| POST | `/api/predict/from-app` | Map app structures to features and compute deficiency risks |

### Personalized Dietary Recommendations
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/recommendations/catalog` | List food recommendation catalog & RDA benchmarks |
| POST | `/api/recommendations/me` | Generate personalized food recommendations from ML risk assessment |
| POST | `/api/recommendations/demo` | Generate simulated food recommendations based on preference & allergy filters |

### 7-Day Meal Planner (Phase 2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/meal-plan/current` | Retrieve the active 7-day personalized meal plan |
| POST | `/api/meal-plan/generate` | Generate a new 7-day deficiency-correcting meal plan |

### Recipe Integration (Phase 2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/recipes/search` | Search recipes matching food recommendations |
| GET | `/api/recipes/:id` | Get detailed preparation instructions and ingredients |

### Food Diary (CRUD)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/food-diary` | List entries |
| GET | `/api/food-diary/:id` | Get entry |
| POST | `/api/food-diary` | Create entry |
| PUT | `/api/food-diary/:id` | Update entry |
| DELETE | `/api/food-diary/:id` | Delete entry |

### Health Profile
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health-profile` | Get profile |
| POST | `/api/health-profile` | Create profile |
| PUT | `/api/health-profile` | Update profile |

### Symptoms
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/symptoms` | List symptoms |
| POST | `/api/symptoms` | Record symptom |
| DELETE | `/api/symptoms/:id` | Delete symptom |

### Lab Results
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/lab-results` | List results |
| POST | `/api/lab-results` | Add result |
| PUT | `/api/lab-results/:id` | Update result |
| DELETE | `/api/lab-results/:id` | Delete result |

## 📁 Project Structure

```
NutriWise/
├── frontend/           # React 18 + Vite 5 SPA
│   ├── src/
│   │   ├── api/        # Axios API client modules
│   │   ├── components/ # Reusable UI components & layouts
│   │   ├── context/    # Global state (AuthContext)
│   │   └── pages/      # Route pages (Dashboard, FoodDiary, HealthProfile, Symptoms, BloodTests, AiInsights)
│   └── ...
├── backend/            # Python FastAPI Backend
│   ├── app/
│   │   ├── models/     # SQLAlchemy ORM models
│   │   ├── schemas/    # Pydantic request/response schemas
│   │   ├── routers/    # Modular route controllers
│   │   └── services/   # Business logic (nutrition APIs, recommendation catalog)
│   └── requirements.txt
├── ml/                 # ML Nutritional Deficiency Detection Engine
│   ├── src/            # Feature engineering, SHAP explainability, model training, predictor
│   ├── models/         # Trained XGBoost & Random Forest models (.pkl)
│   └── data/           # NHANES synthetic demographic, dietary, and biomarker datasets
├── tests/              # Automated unit and integration test suite
└── README.md
```

## 🗄️ Database Tables

| Table | Purpose |
|-------|---------|
| `users` | User accounts, credentials, and authentication |
| `health_profiles` | Biometrics, dietary preferences, and allergies |
| `food_diary_entries` | Meal logs with macro and micronutrient breakdown |
| `symptoms` | Clinical health symptom tracking and severity scores |
| `lab_results` | Blood biomarker test values (Hb, Vit D, B12, Iron, Calcium) |
| `meal_plans` | Personalized 7-day deficiency-correcting meal plans |
| `meal_plan_days` | Daily meal slots (breakfast, lunch, dinner, snack) and recipes |

## 🔒 Environment Variables

All secrets are loaded from `.env` files. **Never commit real credentials.**

### Backend (`backend/.env`)
```
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/nutriwise
SECRET_KEY=your-secret-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
ML_SERVICE_URL=http://127.0.0.1:8001
NUTRITION_API_KEY=your-api-key
```

### Frontend (`frontend/.env`)
```
VITE_API_URL=http://localhost:8000
```

## 📌 Implementation Phases & Roadmap

### Phase 1: Foundation & Existing Issues Resolution (Completed)
- ✅ Standardized project architecture across frontend, backend, and ML services.
- ✅ Full JWT authentication and cross-user data isolation.
- ✅ Health profile, food diary CRUD, clinical symptoms, and lab results modules.
- ✅ Unified ML prediction integration with automatic in-process fallback and optional standalone microservice.
- ✅ Rule-based deficiency-to-food recommendation engine with dietary and allergen exclusions.
- ✅ Comprehensive automated test suite passing with 100% success rate across core routes and services.

### Phase 2: Feature Expansion & Design (In Progress)
- 🔄 **7-Day Personalized Meal Planner**: Daily breakfast, lunch, dinner, and snack suggestions addressing specific deficiency risks while respecting dietary restrictions and allergies.
- 🔄 **Recipe Recommendation Integration**: Direct links to open recipe sources providing step-by-step preparation instructions and local ingredient substitutions.
- 🔄 **Enhanced Health Dashboard**: Interactive nutrient intake trend charts (daily intake vs. RDA targets) and food diary calendar viewer.
- 🔄 **Longitudinal Progress Tracking**: Monitoring deficiency risk score improvements over 4, 8, and 12 weeks of plan adherence.
- 🔄 **Blood Test Document Upload**: Optional lab report PDF/image upload pipeline.
- 🔄 **Responsive UI Refinement**: Modernized navigation and tablet/mobile optimized layout.

### Phase 3: System Testing, Final QA & Documentation (Upcoming)
- End-to-end integration testing across all interactive workflows.
- Performance and API latency benchmarking under concurrent workloads.
- Comprehensive deployment guides, evaluation reports, and presentation artifacts.
