import { useState, useEffect, useMemo } from 'react';
import { getFoodRecommendations, verifyFoodNutrients } from '../api/foodRecommendations';
import './ShowcasePages.css';

const FOOD_ICONS = {
  iron: '🥬',
  vitamin_d: '☀️',
  vitamin_b12: '🥛',
  calcium: '🧀',
  folate: '🫘',
  magnesium: '🎃',
  zinc: '🥜',
  vitamin_a: '🥕',
  vitamin_c: '🍋',
  vitamin_b6: '🍌',
};

export default function FoodRecommendations() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedFilter, setSelectedFilter] = useState('All');
  const [verifyState, setVerifyState] = useState({});

  useEffect(() => {
    getFoodRecommendations()
      .then((d) => setData(d))
      .catch(() => setError('Could not load food recommendations.'))
      .finally(() => setLoading(false));
  }, []);

  const recs = useMemo(
    () => (Array.isArray(data?.deficiency_recommendations) ? data.deficiency_recommendations : []),
    [data]
  );

  const filterTabs = useMemo(
    () => ['All', ...recs.map((r) => r.display_name || r.nutrient)],
    [recs]
  );

  const visibleFoods = useMemo(() => {
    const out = [];
    recs.forEach((rec) => {
      const label = rec.display_name || rec.nutrient;
      if (selectedFilter !== 'All' && label !== selectedFilter) return;
      (rec.recommended_foods || []).forEach((food) => {
        out.push({
          ...food,
          nutrientKey: rec.nutrient,
          nutrientLabel: label,
          pairingTip: rec.pairing_tip,
        });
      });
    });
    return out;
  }, [recs, selectedFilter]);

  async function handleVerify(food) {
    const q = food.lookup_query || food.name;
    setVerifyState((s) => ({ ...s, [q]: { loading: true, data: null, error: null } }));
    try {
      const res = await verifyFoodNutrients(q);
      setVerifyState((s) => ({ ...s, [q]: { loading: false, data: res, error: null } }));
    } catch {
      setVerifyState((s) => ({ ...s, [q]: { loading: false, data: null, error: 'Verification failed.' } }));
    }
  }

  const filters = data?.applied_filters || {};
  const DIET_WORDS = new Set(['vegan', 'vegetarian', 'eggetarian', 'pescatarian', 'omnivore', 'non_vegetarian', 'non-vegetarian']);
  const dietLabel = filters.dietary_preference
    ? String(filters.dietary_preference).replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
    : '';
  const safeAllergens = (filters.excluded_allergens || [])
    .filter((a) => !DIET_WORDS.has(String(a).toLowerCase()))
    .map((a) => String(a).replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()));

  return (
    <div className="page-container fade-in">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Food Recommendations</h1>
          <p className="page-subtitle">
            Nutrient-rich foods based on your deficiency risks and dietary preferences.
          </p>
        </div>
      </div>

      {/* Filter Pills + Dietary/Allergy Badges */}
      <div className="fr-filter-bar">
        <div className="fr-pills-row">
          {filterTabs.map((tab) => (
            <button
              key={tab}
              type="button"
              className={`fr-pill ${selectedFilter === tab ? 'active' : ''}`}
              onClick={() => setSelectedFilter(tab)}
            >
              {tab}
            </button>
          ))}
        </div>

        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
          {dietLabel && (
            <span className="food-recs-filter-badge">✓ Diet: {dietLabel}</span>
          )}
          {safeAllergens.map((a) => (
            <span key={a} className="food-recs-filter-badge food-recs-filter-badge--allergy">
              ⚠ No {a}
            </span>
          ))}
        </div>
      </div>

      {loading && (
        <div className="nw-card widget-loading">
          <div className="widget-loading-inner">
            <div className="widget-spinner" />
            <span>Loading personalized food recommendations…</span>
          </div>
        </div>
      )}

      {error && <div className="nw-card widget-error">{error}</div>}

      {!loading && !error && visibleFoods.length === 0 && (
        <div className="nw-card widget-empty">
          <div className="widget-empty-icon">🥗</div>
          <p className="widget-empty-text">
            {data?.message || 'Run an AI Deficiency Risk Assessment first to unlock targeted food recommendations.'}
          </p>
        </div>
      )}

      {!loading && !error && visibleFoods.length > 0 && (
        <>
          <div className="fr-grid-4">
            {visibleFoods.map((food, idx) => {
              const q = food.lookup_query || food.name;
              const vs = verifyState[q] || {};
              const per100g = vs.data?.food?.per_100g;
              return (
                <div key={`${food.nutrientKey}-${food.name}-${idx}`} className="nw-card fr-food-card">
                  <div className="fr-food-visual" aria-hidden="true">
                    {FOOD_ICONS[food.nutrientKey] || '🌿'}
                  </div>
                  <h3 className="fr-food-title">{food.name}</h3>
                  <div className="fr-food-nutrients">
                    {food.nutrientLabel} · {food.nutrient_amount} {food.unit}
                  </div>
                  {food.serving_size && (
                    <div className="fr-food-serving">Serving: {food.serving_size}</div>
                  )}
                  <p className="fr-food-note">{food.bioavailability_note || food.pairingTip}</p>

                  <button
                    type="button"
                    className="btn btn-secondary food-recs-verify-btn"
                    onClick={() => handleVerify(food)}
                    disabled={vs.loading}
                  >
                    {vs.loading ? 'Verifying…' : '🔬 Verify Live (USDA)'}
                  </button>

                  {vs.data && (
                    <div className="verify-popup fade-in">
                      <div className="verify-popup-header">
                        <strong>{vs.data.food?.food_name || q}</strong>
                        <button
                          type="button"
                          className="verify-popup-close"
                          onClick={() => setVerifyState((s) => ({ ...s, [q]: {} }))}
                        >
                          ✕
                        </button>
                      </div>
                      {per100g ? (
                        <div className="verify-popup-grid" style={{ marginTop: '0.4rem' }}>
                          <div className="verify-row"><span>Calories</span><strong>{Math.round(per100g.calories || 0)} kcal</strong></div>
                          <div className="verify-row"><span>Iron</span><strong>{Number(per100g.iron_mg || 0).toFixed(2)} mg</strong></div>
                          <div className="verify-row"><span>Calcium</span><strong>{Math.round(per100g.calcium_mg || 0)} mg</strong></div>
                          <div className="verify-row"><span>Vit C</span><strong>{Number(per100g.vitamin_c_mg || 0).toFixed(1)} mg</strong></div>
                        </div>
                      ) : (
                        <p className="verify-popup-src">No live USDA match found.</p>
                      )}
                    </div>
                  )}
                  {vs.error && <div className="widget-error" style={{ fontSize: '0.78rem' }}>{vs.error}</div>}
                </div>
              );
            })}
          </div>

          {/* Structured Supplement Guidance */}
          {recs.some((r) => (selectedFilter === 'All' || (r.display_name || r.nutrient) === selectedFilter) && r.supplement_guidance) && (
            <div className="nw-card" style={{ marginTop: '1.25rem', padding: '1.35rem 1.5rem' }}>
              <h3 style={{ marginBottom: '0.3rem' }}>💊 Supplement Guidance (Non-Diagnostic Reference)</h3>
              <p style={{ fontSize: '0.84rem', marginBottom: '1rem' }}>
                Food-first nutrition is always preferred; consult a healthcare professional before starting supplements.
              </p>
              <div className="lp-deltas-grid">
                {recs
                  .filter((r) => (selectedFilter === 'All' || (r.display_name || r.nutrient) === selectedFilter) && r.supplement_guidance)
                  .map((r) => (
                    <div key={r.nutrient} className="lp-delta-chip" style={{ padding: '0.9rem' }}>
                      <div className="lp-delta-chip-top" style={{ marginBottom: '0.35rem' }}>
                        <span className="lp-delta-name">{r.display_name || r.nutrient}</span>
                        <span className={`status-pill ${r.risk_level === 'High' ? 'pill-high' : r.risk_level === 'Moderate' ? 'pill-moderate' : 'pill-low'}`}>
                          {r.risk_level}
                        </span>
                      </div>
                      <p style={{ fontSize: '0.8rem', margin: '0.2rem 0' }}>
                        <strong>Form:</strong> {r.supplement_guidance.recommended_form}
                      </p>
                      <p style={{ fontSize: '0.8rem', margin: '0.2rem 0' }}>
                        <strong>Typical RDA:</strong> {r.supplement_guidance.typical_rda_range}
                      </p>
                      <p style={{ fontSize: '0.8rem', margin: '0.2rem 0' }}>
                        <strong>Timing:</strong> {r.supplement_guidance.timing_and_pairing}
                      </p>
                      <p style={{ fontSize: '0.76rem', color: 'var(--text-muted)', margin: '0.3rem 0 0' }}>
                        ⚠ {r.supplement_guidance.caution_note}
                      </p>
                    </div>
                  ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
