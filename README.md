# 🥗 NutriWise — AI-Powered Nutrition Intelligence System

NutriWise is an enterprise-grade full-stack clinical nutrition intelligence platform. It analyzes multi-modal patient inputs (food diaries, physiological symptoms, and blood biomarkers) using machine learning to detect micronutrient and macronutrient deficiencies, deliver explainable AI insights (SHAP), and formulate personalized 7-day meal plans with integrated recipes and longitudinal adherence tracking.

---

## 📋 Technology Stack

| Layer | Technologies | Description |
|:---|:---|:---|
| **Frontend** | React 18, Vite 5, Axios, CSS Modules | Single-page application with responsive clinical telemetry views |
| **Backend API** | Python, FastAPI, Uvicorn, Pydantic v2 | High-performance asynchronous REST microservices with CORS & JWT security |
| **Database & ORM** | PostgreSQL ≥ 14, SQLAlchemy 2.0 | Normalized relational schema with strict cross-user data isolation |
| **Machine Learning** | XGBoost, Random Forest, Scikit-Learn, SHAP | Multi-target deficiency risk assessment with clinical biomarker calibration |
| **External Integrations** | OpenFoodFacts API, USDA FoodData Central, TheMealDB | Live food nutrient composition and verified culinary recipe instructions |
| **Testing** | Unittest, Pytest, Vitest, Locust/Stress Suites | Unit, end-to-end integration, performance stress, and frontend test suites |

---

## 🚀 Getting Started

### Prerequisites
- **Node.js** ≥ 18.x
- **Python** ≥ 3.10
- **PostgreSQL** ≥ 14.x

### 1. Repository Setup
```bash
git clone <your-repo-url>
cd NutriWise
```

### 2. Database Configuration
Create a local PostgreSQL database:
```sql
CREATE DATABASE nutriwise;
```

Configure your database connection in `backend/.env`:
```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/nutriwise
SECRET_KEY=generate-a-secure-secret-key-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

### 3. Backend Setup
```bash
cd backend

# Create and activate virtual environment
python -m venv venv

# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start backend server
uvicorn app.main:app --reload --port 8000
```
- API Base URL: `http://localhost:8000`
- Interactive OpenAPI Docs: `http://localhost:8000/docs`

### 4. Frontend Setup
```bash
cd frontend

# Install dependencies
npm install

# Start Vite development server
npm run dev
```
- Application UI: `http://localhost:5173`

---

## 🔍 Core API Architecture

### Authentication & User Security
| Method | Endpoint | Description |
|:---|:---|:---|
| `POST` | `/api/auth/register` | User account creation with salted bcrypt password hashing |
| `POST` | `/api/auth/login` | Issues authenticated JWT Bearer access token |
| `GET` | `/api/auth/me` | Fetches active authenticated user session |

### AI Deficiency Risk Assessment & ML Engine
| Method | Endpoint | Description |
|:---|:---|:---|
| `POST` | `/api/predict/me` | Evaluates personal deficiency risk using user diary, symptoms, and lab panels |
| `POST` | `/api/predict/demo` | Demonstrates clinical simulation archetypes |
| `POST` | `/api/predict` | Direct raw-feature inference pipeline |

### Personalized Dietary Guidance & Meal Planning
| Method | Endpoint | Description |
|:---|:---|:---|
| `GET` | `/api/recommendations/catalog` | Catalog of nutrient-dense whole foods and RDA thresholds |
| `POST` | `/api/recommendations/me` | Generates targeted recommendations filtered by diet preference and allergies |
| `GET` | `/api/meal-plans/current` | Retrieves the active personalized 7-day meal plan |
| `POST` | `/api/meal-plans/generate` | Generates a 7-day schedule with breakfast, lunch, dinner, snack, and superfoods |
| `GET` | `/api/recipes` | Searches recipes with preparation times, ingredients, and instructions |
| `GET` | `/api/recipes/{id}` | Retrieves full cooking instructions and clinical nutritional rationale |

### Biomarkers, Diary & Clinical Tracking
| Method | Endpoint | Description |
|:---|:---|:---|
| `GET` / `POST` | `/api/food-diary` | Daily meal logging with macro and micronutrient breakdown |
| `GET` / `POST` | `/api/health-profile` | Biometric profile: height, weight, activity, diet, and allergen restrictions |
| `GET` / `POST` | `/api/symptoms` | Clinical questionnaire tracking (fatigue, hair loss, muscle weakness, etc.) |
| `GET` / `POST` | `/api/lab-results` | Structured blood biomarker inputs (Vitamin D, B12, Iron, Calcium, Hb) |
| `GET` | `/api/progress/me` | Multi-week longitudinal adherence and risk reduction trajectory (4, 8, 12 weeks) |

---

## 📁 Repository Structure

```
NutriWise/
├── backend/
│   ├── app/
│   │   ├── main.py                  # Application entry point, CORS, lifespan, router registry
│   │   ├── auth.py                  # JWT creation, decoding, and get_current_user dependency
│   │   ├── database.py              # SQLAlchemy engine and session factory
│   │   ├── models/                  # SQLAlchemy ORM models (User, HealthProfile, FoodDiary, etc.)
│   │   ├── schemas/                 # Pydantic request and response schemas
│   │   ├── routers/                 # REST controllers (auth, diary, prediction, meal_plans, etc.)
│   │   └── services/                # Business logic (meal_planner, progress, recipes, nutrition)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                     # Axios API clients
│   │   ├── components/              # UI components (MealPlanner, LongitudinalTracker, Navbar)
│   │   ├── context/                 # Global state management (AuthContext)
│   │   └── pages/                   # Application views (Dashboard, AiInsights, FoodDiary, etc.)
│   ├── package.json
│   └── vite.config.js
├── ml/
│   ├── src/                         # ML pipeline: synthetic generator, feature engineering, predictor
│   ├── models/                      # Serialized models (.pkl) for 5 clinical deficiency targets
│   └── data/                        # Processed training and evaluation datasets
├── tests/
│   ├── test_foundation.py           # Core route and database model unit tests
│   ├── test_recommendations.py      # Recommendation catalog and allergen exclusion tests
│   ├── test_meal_and_progress_features.py # 7-day meal plan and progress tracking tests
│   ├── test_integration_pipeline.py # End-to-end user lifecycle pipeline test
│   └── test_performance_stress.py   # Concurrent load and latency benchmarking script
└── README.md
```

---

## 🧪 Testing and Quality Assurance

### Run Python Test Suite (31 Tests)
```bash
python -m unittest discover -s tests
```

### Run Performance & Latency Stress Benchmark
```bash
python tests/test_performance_stress.py
```

### Run Frontend Unit Tests
```bash
cd frontend
npm test
```

### Build Frontend Production Assets
```bash
cd frontend
npm run build
```

---

## 🔒 Security & Data Isolation
- **Authentication**: Salted bcrypt password hashing with short-lived JWT Bearer tokens.
- **Tenant Isolation**: All queries strictly enforce `user_id == current_user.id` filter guards.
- **Dietary Safety**: Strict allergen filtering guarantees zero allergen cross-contamination in generated meal plans and food recommendations.
