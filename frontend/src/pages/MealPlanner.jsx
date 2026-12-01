import { useState, useEffect, useCallback } from 'react';
import {
  getCurrentMealPlan,
  generateMealPlan,
  toggleMealItem,
  replaceMealItem,
  logMealToDiary,
} from '../api/mealPlans';
import RecipeModal from '../components/dashboard/RecipeModal';
import './ShowcasePages.css';

const MEAL_SLOTS = [
  { key: 'Breakfast', icon: '🥣' },
  { key: 'Lunch', icon: '🥗' },
  { key: 'Snack', icon: '🍎' },
  { key: 'Dinner', icon: '🍲' },
];

const SHORT_DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export default function MealPlanner() {
  const [plan, setPlan] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState(null);
  const [activeDay, setActiveDay] = useState(1);
  const [actionBusy, setActionBusy] = useState({});
  const [logNotice, setLogNotice] = useState(null);
  const [recipeModal, setRecipeModal] = useState(null);

  const loadPlan = useCallback(() => {
    setLoading(true);
    getCurrentMealPlan()
      .then((res) => setPlan(res))
      .catch(() => setError('Could not load meal plan.'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    loadPlan();
  }, [loadPlan]);

  async function handleGenerate() {
    setGenerating(true);
    setError(null);
    try {
      const res = await generateMealPlan();
      setPlan(res);
      setActiveDay(1);
    } catch {
      setError('Failed to generate 7-day meal plan.');
    } finally {
      setGenerating(false);
    }
  }

  async function handleToggle(itemId) {
    setActionBusy((s) => ({ ...s, [itemId]: 'toggle' }));
    try {
      const updated = await toggleMealItem(itemId);
      setPlan((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          adherence: updated.adherence ?? prev.adherence,
          days: (prev.days || []).map((d) => ({
            ...d,
            meals: (d.meals || []).map((m) =>
              m.id === itemId
                ? { ...m, is_completed: updated.is_completed, completed_at: updated.completed_at }
                : m
            ),
          })),
        };
      });
    } catch { /* silent */ }
    setActionBusy((s) => ({ ...s, [itemId]: null }));
  }

  async function handleReplace(itemId) {
    setActionBusy((s) => ({ ...s, [itemId]: 'replace' }));
    try {
      const updated = await replaceMealItem(itemId);
      const newItem = updated?.item;
      if (newItem) {
        setPlan((prev) => {
          if (!prev) return prev;
          return {
            ...prev,
            adherence: updated.adherence ?? prev.adherence,
            days: (prev.days || []).map((d) => {
              if (!(d.meals || []).some((m) => m.id === itemId)) return d;
              return {
                ...d,
                total_calories: updated.day_total_calories ?? d.total_calories,
                meals: d.meals.map((m) => (m.id === itemId ? { ...m, ...newItem } : m)),
              };
            }),
          };
        });
      }
    } catch { /* silent */ }
    setActionBusy((s) => ({ ...s, [itemId]: null }));
  }

  async function handleLogToDiary(itemId) {
    setActionBusy((s) => ({ ...s, [itemId]: 'log' }));
    setLogNotice(null);
    try {
      const updated = await logMealToDiary(itemId);
      setPlan((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          adherence: updated.adherence ?? prev.adherence,
          days: (prev.days || []).map((d) => ({
            ...d,
            meals: (d.meals || []).map((m) =>
              m.id === itemId
                ? {
                    ...m,
                    is_logged_today: true,
                    is_completed: updated.is_completed ?? true,
                  }
                : m
            ),
          })),
        };
      });
      setLogNotice({
        type: updated.already_logged ? 'info' : 'success',
        text: updated.message || 'Logged to Food Diary.',
      });
    } catch {
      setLogNotice({ type: 'error', text: 'Could not log meal to Food Diary.' });
    }
    setActionBusy((s) => ({ ...s, [itemId]: null }));
  }

  const days = Array.isArray(plan?.days) ? plan.days : [];
  const currentDay = days.find((d) => d.day_number === activeDay) || days[0];
  const dayMeals = currentDay?.meals || [];

  const dayTotals = dayMeals.reduce(
    (acc, m) => ({
      calories: acc.calories + (m.calories || 0),
      protein: acc.protein + (m.protein_g || 0),
      carbs: acc.carbs + (m.carbs_g || 0),
      fat: acc.fat + (m.fat_g || 0),
    }),
    { calories: 0, protein: 0, carbs: 0, fat: 0 }
  );

  const calTarget = plan?.daily_calorie_target || 2000;
  const macroTargets = plan?.macro_targets || {
    protein_g: Math.round((calTarget * 0.25) / 4),
    carbs_g: Math.round((calTarget * 0.45) / 4),
    fat_g: Math.round((calTarget * 0.30) / 9),
  };
  const calPct = Math.min(100, Math.round((dayTotals.calories / calTarget) * 100));
  const proPct = Math.min(100, Math.round((dayTotals.protein / (macroTargets.protein_g || 75)) * 100));
  const carbPct = Math.min(100, Math.round((dayTotals.carbs / (macroTargets.carbs_g || 240)) * 100));
  const fatPct = Math.min(100, Math.round((dayTotals.fat / (macroTargets.fat_g || 65)) * 100));

  return (
    <div className="page-container fade-in">
      {recipeModal && (
        <RecipeModal
          itemId={recipeModal.itemId}
          mealName={recipeModal.mealName}
          onClose={() => setRecipeModal(null)}
        />
      )}

      <div className="page-header-row">
        <div>
          <h1 className="page-title">7-Day Meal Planner</h1>
          <p className="page-subtitle">
            A personalized meal plan designed to address your nutritional needs.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={handleGenerate}
          disabled={generating}
        >
          {generating ? 'Generating…' : days.length > 0 ? '↻ Regenerate 7-Day Plan' : '+ Generate 7-Day Plan'}
        </button>
      </div>

      {error && <div className="hp-alert hp-alert--error">{error}</div>}
      {logNotice && (
        <div
          className={`hp-alert ${
            logNotice.type === 'error' ? 'hp-alert--error' : 'hp-alert--success'
          }`}
        >
          {logNotice.text}
        </div>
      )}

      {loading ? (
        <div className="nw-card widget-loading">
          <div className="widget-loading-inner">
            <div className="widget-spinner" />
            <span>Loading 7-day meal plan…</span>
          </div>
        </div>
      ) : days.length === 0 ? (
        <div className="nw-card widget-empty">
          <div className="widget-empty-icon">🗓️</div>
          <p className="widget-empty-text">
            No active 7-day meal plan yet. Generate one tailored to your deficiency risks and dietary preferences.
          </p>
          <button type="button" className="btn btn-primary" style={{ marginTop: '1rem' }} onClick={handleGenerate} disabled={generating}>
            {generating ? 'Generating…' : '+ Generate 7-Day Plan'}
          </button>
        </div>
      ) : (
        <>
          {/* Horizontal 7-Day Selector Bar */}
          <div className="mp-days-bar">
            {days.map((d) => {
              const completed = (d.meals || []).filter((m) => m.is_completed).length;
              const total = (d.meals || []).length;
              return (
                <button
                  key={d.day_number}
                  type="button"
                  className={`mp-day-pill ${activeDay === d.day_number ? 'active' : ''}`}
                  onClick={() => setActiveDay(d.day_number)}
                >
                  <span className="mp-day-name">{SHORT_DAYS[d.day_number - 1] || `Day ${d.day_number}`}</span>
                  <span className="mp-day-sub">{completed}/{total} done</span>
                </button>
              );
            })}
          </div>

          {/* 2-Column Layout: Left Meals Stack + Right Nutrition Summary */}
          <div className="mp-layout-grid">
            <div className="mp-meals-stack">
              {MEAL_SLOTS.map((slot) => {
                const slotMeals = dayMeals.filter((m) => m.meal_slot === slot.key);
                return slotMeals.map((item) => {
                  const busy = actionBusy[item.id];
                  return (
                    <div key={item.id} className={`nw-card mp-meal-row-card ${item.is_completed ? 'done' : ''}`}>
                      <div className="mp-meal-top">
                        <div className="mp-meal-left">
                          <span className="mp-meal-icon-box" aria-hidden="true">{slot.icon}</span>
                          <div>
                            <div className="mp-meal-slot">{slot.key}</div>
                            <div className="mp-meal-name">{item.meal_name}</div>
                            {item.target_nutrients?.length > 0 && (
                              <div className="meal-plan-card-tags" style={{ marginTop: '0.35rem' }}>
                                {item.target_nutrients.slice(0, 4).map((t) => (
                                  <span key={t} className="meal-plan-nutrient-tag">{t}</span>
                                ))}
                              </div>
                            )}
                          </div>
                        </div>
                        <span className="mp-meal-kcal">{Math.round(item.calories || 0)} kcal</span>
                      </div>

                      <div className="mp-meal-actions">
                        <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
                          <button
                            type="button"
                            className={`btn ${item.is_completed ? 'btn-secondary' : 'btn-primary'}`}
                            style={{ padding: '0.38rem 0.85rem', fontSize: '0.8rem' }}
                            onClick={() => handleToggle(item.id)}
                            disabled={!!busy}
                          >
                            {busy === 'toggle' ? '…' : item.is_completed ? '✓ Done' : 'Mark Done'}
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            style={{ padding: '0.38rem 0.85rem', fontSize: '0.8rem' }}
                            onClick={() => handleReplace(item.id)}
                            disabled={!!busy}
                          >
                            {busy === 'replace' ? '…' : '↻ Replace'}
                          </button>
                          <button
                            type="button"
                            className={`btn ${item.is_logged_today ? 'btn-secondary' : 'btn-primary'}`}
                            style={{ padding: '0.38rem 0.85rem', fontSize: '0.8rem' }}
                            onClick={() => handleLogToDiary(item.id)}
                            disabled={!!busy || !!item.is_logged_today}
                            title={
                              item.is_logged_today
                                ? "Already logged to today's Food Diary"
                                : "Log calories, macros & micronutrients to today's Food Diary"
                            }
                          >
                            {busy === 'log'
                              ? 'Logging…'
                              : item.is_logged_today
                              ? '✓ Logged to Diary'
                              : '+ Log to Food Diary'}
                          </button>
                        </div>

                        <button
                          type="button"
                          className="btn btn-ghost"
                          style={{ padding: '0.38rem 0.75rem', fontSize: '0.82rem', fontWeight: 700 }}
                          onClick={() => setRecipeModal({ itemId: item.id, mealName: item.meal_name })}
                        >
                          View Recipe →
                        </button>
                      </div>
                    </div>
                  );
                });
              })}
            </div>

            {/* Right: Nutrition Summary Card */}
            <div className="nw-card mp-summary-card">
              <h3 style={{ marginBottom: '0.35rem' }}>
                {SHORT_DAYS[(currentDay?.day_number || 1) - 1]} — Nutrition Summary
              </h3>
              <p style={{ fontSize: '0.82rem', marginBottom: '1.15rem' }}>
                Weekly Adherence:{' '}
                <strong>
                  {Math.round(plan?.adherence?.adherence_pct ?? 0)}%
                </strong>{' '}
                <span style={{ color: 'var(--text-muted)' }}>
                  ({plan?.adherence?.completed_meals ?? 0}/{plan?.adherence?.total_meals ?? 0} meals)
                </span>
                <span style={{ display: 'block', fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.15rem' }}>
                  {plan?.adherence?.completed_meals ?? 0} of {plan?.adherence?.total_meals ?? 0} meals completed
                </span>
              </p>

              <div className="dash-nutrient-bars">
                <div className="dash-nutrient-row">
                  <span className="dash-nutrient-name">Calories</span>
                  <div className="dash-nutrient-track">
                    <div className="dash-nutrient-fill" style={{ width: `${calPct}%`, backgroundColor: '#167A45' }} />
                  </div>
                  <span className="dash-nutrient-pct">{Math.round(dayTotals.calories)}</span>
                </div>
                <div className="dash-nutrient-row">
                  <span className="dash-nutrient-name">Protein</span>
                  <div className="dash-nutrient-track">
                    <div className="dash-nutrient-fill" style={{ width: `${proPct}%`, backgroundColor: '#167A45' }} />
                  </div>
                  <span className="dash-nutrient-pct">{Math.round(dayTotals.protein)}g</span>
                </div>
                <div className="dash-nutrient-row">
                  <span className="dash-nutrient-name">Carbs</span>
                  <div className="dash-nutrient-track">
                    <div className="dash-nutrient-fill" style={{ width: `${carbPct}%`, backgroundColor: '#D97706' }} />
                  </div>
                  <span className="dash-nutrient-pct">{Math.round(dayTotals.carbs)}g</span>
                </div>
                <div className="dash-nutrient-row">
                  <span className="dash-nutrient-name">Fats</span>
                  <div className="dash-nutrient-track">
                    <div className="dash-nutrient-fill" style={{ width: `${fatPct}%`, backgroundColor: '#0284C7' }} />
                  </div>
                  <span className="dash-nutrient-pct">{Math.round(dayTotals.fat)}g</span>
                </div>
              </div>

              {plan?.target_deficiencies?.length > 0 && (
                <div style={{ marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid var(--border-subtle)' }}>
                  <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-muted)', marginBottom: '0.45rem' }}>
                    TARGETED DEFICIENCIES
                  </div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
                    {plan.target_deficiencies.map((d) => (
                      <span key={d} className="food-recs-filter-badge">{d}</span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
