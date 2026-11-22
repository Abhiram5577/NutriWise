# Feature Status

Status reflects source inspection only; application execution and tests were not run.

| Feature | Status | Evidence / limitation |
|---|---|---|
| Registration, login, current-user session | Implemented in source | FastAPI auth routes, bcrypt/JWT utilities, React auth context and forms. Browser stores bearer token in localStorage. |
| Health profile management | Implemented in source | Authenticated GET/POST/PUT backed by one profile per user. |
| Food diary | Implemented in source | Authenticated list/date/read/create/update/delete; UI supports food search and manual nutrient entry. |
| Symptom tracking | Implemented in source | Authenticated date/list/create/update/delete. |
| Lab result tracking | Implemented in source | Authenticated list/date/create/update/delete. Lab rows are not queried by the personal prediction payload. |
| Food nutrient search | Implemented with fallback | Service calls Open Food Facts and supplements with local curated entries. Network behavior not verified. |
| Personal ML risk estimates | Implemented in source; runtime unverified | Backend builds data from profile, same-day diary, and symptoms; HTTP ML service with in-process fallback. Lab measurements are omitted. |
| Demo/direct inference | Implemented in source | Public endpoints accept request-supplied payloads. |
| Food recommendations | Implemented in source | Local catalog, ranking and diet/allergen filters; personal route obtains risk estimates. |
| Seven-day meal plans | Implemented in source; response edge case | Generator persists plan and days. `target_deficiencies` may be null while response schema requires a list. |
| Recipe search | Implemented with fallback; details incomplete for remote results | Local recipe catalog and TheMealDB search. Detail lookup only searches local catalog, so returned remote IDs may not resolve. |
| Progress/adherence dashboard | Implemented in source; modeled risk is heuristic | Computes 4/8/12-week summaries. Risk index uses a fixed baseline and adherence formula, not a trained prediction. |
| API/database status widget | Implemented in source | Calls health endpoints. API health checks server liveness; DB check separately tests connectivity. |
| Frontend standalone recommendation/catalog/demo views | Apparently unused | API clients exist, but inspected routed pages did not import these clients/components as active screens. |
| Frontend direct prediction client methods | Apparently unused | API module exposes direct/demo/from-app methods; AI Insights imports personal and demo methods (usage should be confirmed in page flow); other methods were not observed in route UI. |
| Nutrition API client | Used | Food Diary imports nutrition search API. |
| Progress and meal-plan clients | Used | Dashboard mounts LongitudinalTracker and MealPlanner. |

## Frontend inventory

Pages: `Dashboard`, `FoodDiary`, `HealthProfile`, `Symptoms`, `BloodTests`, `AiInsights`, `Login`, `Register`.

Components: `Navbar`, `HealthStatus`, `MealPlanner`, `LongitudinalTracker`, `RecommendationsSection`.

API modules: auth, health profile, food diary, lab results, symptoms, nutrition, prediction, recommendations, meal plans, recipes, progress.
