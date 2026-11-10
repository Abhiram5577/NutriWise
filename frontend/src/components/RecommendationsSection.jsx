import React from 'react';
import './RecommendationsSection.css';

/**
 * RecommendationsSection — Clinical Nutrition Intervention Engine Display.
 * Renders ranked food recommendations tailored to address predicted nutrient risks
 * while respecting dietary patterns and allergen exclusions.
 */
export default function RecommendationsSection({
  data,
  loading,
  error,
  onRefresh,
}) {
  if (loading) {
    return (
      <div className="recommendations-container" id="recommendations-section">
        <div className="rec-header">
          <div className="rec-eyebrow">Personalized Clinical Nutrition Guidance</div>
          <h2 className="rec-title">Targeted Dietary Recommendations</h2>
        </div>
        <div className="rec-loading-grid">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="rec-card-skeleton">
              <div className="skeleton-line line-title"></div>
              <div className="skeleton-line line-sub"></div>
              <div className="skeleton-line line-body"></div>
              <div className="skeleton-line line-bar"></div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="recommendations-container" id="recommendations-section">
        <div className="rec-header">
          <div className="rec-eyebrow">Personalized Clinical Nutrition Guidance</div>
          <h2 className="rec-title">Targeted Dietary Recommendations</h2>
        </div>
        <div className="rec-alert-error">
          <span className="rec-alert-icon">⚠️</span>
          <div className="rec-alert-content">
            <strong>Unable to load food recommendations:</strong>
            <p>{error}</p>
            {onRefresh && (
              <button className="rec-retry-btn" onClick={onRefresh}>
                Retry Recommendation Inference
              </button>
            )}
          </div>
        </div>
      </div>
    );
  }

  if (!data) return null;

  const {
    recommendations = [],
    filter_summary = 'No dietary filters applied',
    excluded_count = 0,
    excluded_allergen = 0,
    excluded_diet = 0,
    warnings = [],
    insufficient_data = false,
    ranking_basis = 'nutrient_density_fallback',
  } = data;

  return (
    <section className="recommendations-container" id="recommendations-section">
      {/* ── Section Header ── */}
      <div className="rec-header">
        <div className="rec-header-left">
          <div className="rec-eyebrow">Evidence-Based Dietary Alignment</div>
          <h2 className="rec-title">
            Personalized <em>Nutritional Recommendations</em>
          </h2>
          <p className="rec-subtitle">
            Whole-food sources prioritized by risk-weighted micronutrient density to
            address your evaluated biomarkers and symptom markers.
          </p>
        </div>
        <div className="rec-header-badges">
          <span className={`rec-ranking-pill ${ranking_basis}`}>
            {ranking_basis === 'ml_risk_scores'
              ? '🎯 ML Risk Weighted'
              : '📊 Nutrient Density Fallback'}
          </span>
          {onRefresh && (
            <button className="rec-refresh-btn" onClick={onRefresh} title="Recompute recommendations">
              ↻ Refresh
            </button>
          )}
        </div>
      </div>

      {/* ── Filter & Safety Bar ── */}
      <div className="rec-safety-bar">
        <div className="rec-filter-info">
          <span className="rec-filter-label">Active Filter:</span>
          <span className="rec-filter-text">{filter_summary}</span>
        </div>
        <div className="rec-exclusions-count">
          {excluded_count > 0 ? (
            <span>
              🛡️ <strong>{excluded_count}</strong> foods excluded ({excluded_allergen} allergen, {excluded_diet} dietary pattern)
            </span>
          ) : (
            <span>🛡️ All catalog foods match dietary preferences</span>
          )}
        </div>
      </div>

      {/* ── Insufficient Data Callout ── */}
      {insufficient_data && (
        <div className="rec-alert-warning">
          <span className="rec-alert-icon">ℹ️</span>
          <div className="rec-alert-content">
            <strong>Baseline Nutrient Density Mode:</strong>
            <p>
              Risk probabilities have not yet been calibrated from food diary meals or symptoms.
              Recommendations below are ranked using general micronutrient density across all 5 supported targets.
              Log daily meals in your Food Diary to activate personalized risk weighting.
            </p>
          </div>
        </div>
      )}

      {/* ── Warnings / Limitations ── */}
      {warnings.length > 0 && (
        <div className="rec-warnings-card">
          <div className="rec-warnings-title">Clinical &amp; Catalog Considerations:</div>
          <ul className="rec-warnings-list">
            {warnings.map((w, idx) => (
              <li key={idx}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {/* ── Empty State ── */}
      {recommendations.length === 0 ? (
        <div className="rec-empty-state">
          <div className="rec-empty-icon">🥗</div>
          <h3>No Foods Match Your Strict Exclusions</h3>
          <p>
            Your current combination of dietary preferences ({filter_summary}) filtered out
            all items in the reference catalog. Adjust allergy or diet preferences if safe to view options.
          </p>
        </div>
      ) : (
        /* ── Recommendations Grid ── */
        <div className="rec-cards-grid">
          {recommendations.map((food, idx) => {
            const hasReasons = food.reasons && food.reasons.length > 0;
            return (
              <div key={food.id || idx} className="rec-food-card">
                <div className="rec-card-top">
                  <div className="rec-card-rank">#{idx + 1}</div>
                  <div className="rec-food-meta">
                    <h3 className="rec-food-name">{food.food_name}</h3>
                    <div className="rec-serving-pill">
                      Standard Serving: <strong>{food.serving_label}</strong>
                    </div>
                  </div>
                  <div className="rec-score-badge">
                    <span className="rec-score-num">{food.score}</span>
                    <span className="rec-score-label">Fit Score</span>
                  </div>
                </div>

                {/* Dietary Tags */}
                <div className="rec-tags-row">
                  {food.diet_tags?.map((tag) => (
                    <span key={tag} className="rec-diet-tag">
                      {tag}
                    </span>
                  ))}
                  {food.allergens?.length > 0 ? (
                    food.allergens.map((alg) => (
                      <span key={alg} className="rec-allergen-tag">
                        Contains {alg}
                      </span>
                    ))
                  ) : (
                    <span className="rec-allergen-free">No Major Allergens</span>
                  )}
                </div>

                {/* Why Recommended: Specific Targeted Deficiencies */}
                <div className="rec-reasons-section">
                  <div className="rec-reasons-title">
                    {hasReasons ? 'Why Recommended for You:' : 'Micronutrient Density Breakdown:'}
                  </div>
                  {hasReasons ? (
                    <div className="rec-reasons-list">
                      {food.reasons.map((r, rIdx) => (
                        <div key={rIdx} className="rec-reason-item">
                          <div className="rec-reason-header">
                            <span className="rec-reason-name">{r.display_name}</span>
                            <span className={`rec-risk-level-tag ${r.risk_level.toLowerCase()}`}>
                              {r.risk_level} Risk ({Math.round(r.risk_probability * 100)}%)
                            </span>
                          </div>
                          <div className="rec-reason-bar-wrapper">
                            <div
                              className="rec-reason-bar"
                              style={{ width: `${Math.min(100, r.percent_rda)}%` }}
                            ></div>
                          </div>
                          <div className="rec-reason-stats">
                            <span>
                              Provides <strong>{r.amount_per_serving} {r.unit}</strong> per serving
                            </span>
                            <span className="rec-pct-rda">{r.percent_rda}% RDA</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="rec-no-reasons">
                      High overall nutrient density across all evaluated vitamins and minerals.
                    </p>
                  )}
                </div>

                {/* All Known Nutrients Per Serving */}
                <div className="rec-nutrients-row">
                  <div className="rec-nutrients-label">All Available Nutrients / Serving:</div>
                  <div className="rec-nutrients-chips">
                    {Object.entries(food.nutrients_per_serving || {}).map(([k, val]) => (
                      <span key={k} className={`rec-nutr-chip ${val === null ? 'unknown' : 'known'}`}>
                        <span className="nutr-chip-key">{k.replace('_', ' ')}:</span>
                        <span className="nutr-chip-val">
                          {val !== null ? val : 'Unknown'}
                        </span>
                      </span>
                    ))}
                  </div>
                </div>

                {/* Data Limitations / Unknown Fields */}
                {food.data_limitations && food.data_limitations.length > 0 && (
                  <div className="rec-limitations-notice">
                    <span className="rec-limit-icon">⚠️</span>
                    <span className="rec-limit-text">
                      {food.data_limitations.join('; ')} (never assumed zero).
                    </span>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* ── Clinical Disclaimer ── */}
      <div className="rec-footer-disclaimer">
        <strong>Nutritional Advisory Note:</strong> These food recommendations are algorithmically generated
        dietary reflections designed to enhance nutrient variety. They are <strong>NOT</strong> medical prescriptions,
        therapeutic protocols, or clinical cures for diagnosed deficiencies. Always consult a physician or registered dietitian before major dietary changes.
      </div>
    </section>
  );
}
