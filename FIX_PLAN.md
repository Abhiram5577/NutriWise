# NutriWise Fix Plan

This plan prioritizes user-visible failures and deployment/security correctness while preserving current behavior. It is a review proposal; no code changes have been made.

| Priority | Issue IDs | Work | Acceptance evidence | Regression risk |
|---|---|---|---|---|
| P0 | NW-005, NW-008 | Make ML service topology and secret configuration explicit for each environment. Confirm expected backend and ML ports; prevent production startup with a known secret. | Documented launch settings; backend-to-ML health/inference request succeeds using intended mode; missing production secret fails clearly. | Medium: environment configuration and startup behavior change. |
| P1 | NW-001 | Align meal-plan target-deficiency model/schema contract. | Default plan generation returns a valid response and persists consistent target data. | Medium: null/empty contract changes can affect clients. |
| P1 | NW-006 | Decide whether lab results are model inputs; reconcile implementation and user-facing claims. | Either supported lab measurements are passed through an explicit tested mapping, or docs/UI accurately state their current role. | High: prediction semantics change if data is incorporated. |
| P1 | NW-002 | Make recipe search and detail behavior consistent for local and remote IDs. | Search each source, open a returned result, and confirm detail content is available or action is clearly unavailable. | Medium. |
| P2 | NW-003 | Clarify or replace the progress risk-index calculation and labels. | UI wording matches documented calculation; deterministic examples explain values and missing-data behavior. | Medium/high: users may interpret metric differently. |
| P2 | NW-007, NW-010 | Set intentional CORS origins for backend and ML service deployment environments. | Browser requests succeed from configured frontend origin; unconfigured origins are rejected. | Low/medium. |
| P3 | NW-004 | Establish canonical route prefixes and inventory API clients against registered routes. | OpenAPI route list is unambiguous; frontend calls match; any retained aliases are intentional and documented. | Medium if aliases are removed. |
| P3 | NW-009, NW-011, NW-012 | After confirming environment setup, perform a controlled startup and integration verification; then address observed failures. | Backend, database, ML inference, frontend build, and core user flows are verified in the supported environment. | Depends on findings; avoid changing existing behavior without evidence. |

## Suggested implementation order

1. Confirm the expected local/deployment process layout from existing configuration and README expectations.
2. Fix the meal-plan response contract and recipe detail mismatch as bounded functional defects.
3. Confirm whether saved lab data is meant to affect estimates before changing prediction behavior.
4. Align progress terminology with the actual calculation.
5. Tighten deployment configuration (secret and CORS) with environment-aware settings.
6. Reconcile route aliases and documentation after checking existing consumers.
7. Verify the resulting flows in a configured environment, including auth isolation, CRUD, plan generation, recipe details, and prediction fallback.

## Scope guardrails

This plan does not propose a rewrite or new product features. Any behavior change to model inputs, risk labels, route compatibility, or deployment requirements should be reviewed against intended requirements before implementation.
