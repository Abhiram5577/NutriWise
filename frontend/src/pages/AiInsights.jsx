import { useState, useEffect, useMemo } from 'react';
import { Link } from 'react-router-dom';
import {
  assessDeficiencyRisk,
  getAssessmentHistory,
  getAssessmentById,
} from '../api/deficiencyRisk';
import { getHealthProfile } from '../api/healthProfile';
import { getFoodEntries } from '../api/foodDiary';
import { getSymptoms } from '../api/symptoms';
import { getLabResults } from '../api/labResults';
import './AiInsights.css';

const NUTRIENT_LABELS = {
  iron: 'Iron',
  vitamin_d: 'Vitamin D',
  vitamin_b12: 'Vitamin B12',
  calcium: 'Calcium',
  folate: 'Folate',
  magnesium: 'Magnesium',
  zinc: 'Zinc',
  vitamin_a: 'Vitamin A',
  vitamin_c: 'Vitamin C',
  vitamin_b6: 'Vitamin B6',
};

const NUTRIENT_COLORS = {
  iron: '#9B3B48',
  vitamin_d: '#C49346',
  vitamin_b12: '#6D28D9',
  calcium: '#1D4ED8',
  folate: '#2D6A4F',
  magnesium: '#0F766E',
  zinc: '#4338CA',
  vitamin_a: '#D97706',
  vitamin_c: '#EA580C',
  vitamin_b6: '#0284C7',
};

function NutrientIcon({ nutrientKey }) {
  const color = NUTRIENT_COLORS[nutrientKey] || '#2D6A4F';
  if (nutrientKey === 'iron') {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z" />
      </svg>
    );
  }
  if (nutrientKey === 'vitamin_d') {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
      </svg>
    );
  }
  if (nutrientKey === 'calcium') {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <polygon points="12 2 20 7 20 17 12 22 4 17 4 7 12 2" />
      </svg>
    );
  }
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="8" />
      <path d="M9 12h6M12 9v6" />
    </svg>
  );
}

function formatStamp(isoString) {
  const dt = isoString ? new Date(isoString) : new Date();
  return dt.toLocaleString('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function getRiskLevelFromPct(pct) {
  if (pct >= 60) return 'High';
  if (pct >= 30) return 'Moderate';
  return 'Low';
}

export default function AiInsights() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [predictions, setPredictions] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [selectedNutrient, setSelectedNutrient] = useState('iron');
  const [lastAssessedAt, setLastAssessedAt] = useState(null);
  const [activeAssessmentId, setActiveAssessmentId] = useState(null);

  const [myStats, setMyStats] = useState({
    profile: false,
    entries: 0,
    foodDays: 0,
    symptoms: 0,
    labs: 0,
    latestLabDate: null,
  });

  const [assessmentHistory, setAssessmentHistory] = useState([]);

  async function refreshHistory() {
    try {
      const rows = await getAssessmentHistory();
      if (Array.isArray(rows)) {
        setAssessmentHistory(rows);
        return rows;
      }
    } catch {
      // ignore if no history yet
    }
    return [];
  }

  // Load user's PostgreSQL data readiness + assessment history on mount
  useEffect(() => {
    async function init() {
      try {
        const [p, f, s, l, hist] = await Promise.allSettled([
          getHealthProfile(),
          getFoodEntries(),
          getSymptoms(),
          getLabResults(),
          getAssessmentHistory(),
        ]);

        const entriesList = f.status === 'fulfilled' && Array.isArray(f.value) ? f.value : [];
        const uniqueDays = new Set(entriesList.map((e) => e.entry_date).filter(Boolean)).size;
        const labsList = l.status === 'fulfilled' && Array.isArray(l.value) ? l.value : [];
        const sortedLabs = [...labsList].sort((a, b) => (a.test_date < b.test_date ? 1 : -1));
        const profileObj = p.status === 'fulfilled' ? p.value : null;

        setMyStats({
          profile: Boolean(profileObj && profileObj.age && profileObj.gender),
          entries: entriesList.length,
          foodDays: uniqueDays,
          symptoms: s.status === 'fulfilled' && Array.isArray(s.value) ? s.value.length : 0,
          labs: labsList.length,
          latestLabDate: sortedLabs[0]?.test_date || null,
        });

        const historyRows = hist.status === 'fulfilled' && Array.isArray(hist.value) ? hist.value : [];
        setAssessmentHistory(historyRows);

        if (historyRows.length > 0) {
          const latest = historyRows[0];
          const preds = Array.isArray(latest.predictions) ? latest.predictions : [];
          setPredictions(preds);
          setRecommendations(Array.isArray(latest.recommendations) ? latest.recommendations : []);
          setActiveAssessmentId(latest.id);
          setLastAssessedAt(formatStamp(latest.created_at));
          if (preds.length > 0) {
            setSelectedNutrient(preds[0].nutrient);
          }
        }
      } catch {
        // leave empty readiness state
      }
    }
    init();
  }, []);

  async function handleRunAssessment() {
    setLoading(true);
    setError(null);
    try {
      const res = await assessDeficiencyRisk();
      const preds = Array.isArray(res.predictions) ? res.predictions : [];
      setPredictions(preds);
      setRecommendations(Array.isArray(res.recommendations) ? res.recommendations : []);
      setActiveAssessmentId(res.assessment_id || null);
      setLastAssessedAt(formatStamp(res.created_at));

      if (res.readiness) {
        setMyStats((prev) => ({
          ...prev,
          profile: Boolean(res.readiness.profile_complete),
          entries: res.readiness.food_entries_count ?? prev.entries,
          foodDays: res.readiness.food_diary_days ?? prev.foodDays,
          symptoms: res.readiness.symptoms_count ?? prev.symptoms,
          labs: res.readiness.blood_tests_count ?? prev.labs,
          latestLabDate: res.readiness.latest_lab_date ?? prev.latestLabDate,
        }));
      }

      if (preds.length > 0) {
        setSelectedNutrient(preds[0].nutrient);
      }
      await refreshHistory();
    } catch (err) {
      setError(err.response?.data?.detail || 'Unable to run deficiency risk assessment.');
    } finally {
      setLoading(false);
    }
  }

  async function handleSelectHistory(assessmentId) {
    setLoading(true);
    setError(null);
    try {
      const item = await getAssessmentById(assessmentId);
      const preds = Array.isArray(item.predictions) ? item.predictions : [];
      setPredictions(preds);
      setRecommendations(Array.isArray(item.recommendations) ? item.recommendations : []);
      setActiveAssessmentId(item.id);
      setLastAssessedAt(formatStamp(item.created_at));
      if (preds.length > 0) {
        setSelectedNutrient(preds[0].nutrient);
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not load saved assessment.');
    } finally {
      setLoading(false);
    }
  }

  function handleDownloadHistoryItem(item) {
    const blob = new Blob([JSON.stringify(item, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `nutriwise-assessment-${item.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const overallRisk = useMemo(() => {
    if (predictions.length === 0) return { pct: 0, level: 'Low' };
    const avg = Math.round(predictions.reduce((s, r) => s + (r.risk_pct || 0), 0) / predictions.length);
    const hasHigh = predictions.some((r) => r.risk_level === 'High');
    const level = hasHigh && avg >= 40 ? 'High' : getRiskLevelFromPct(avg);
    return { pct: avg, level };
  }, [predictions]);

  const selectedResult = useMemo(
    () => predictions.find((p) => p.nutrient === selectedNutrient) || predictions[0] || null,
    [predictions, selectedNutrient]
  );

  const gaugeRadius = 64;
  const gaugeArc = Math.PI * gaugeRadius;
  const gaugeOffset = gaugeArc - (Math.min(Math.max(overallRisk.pct, 0), 100) / 100) * gaugeArc;

  return (
    <div className="page-container dr-page">
      {/* Page Header */}
      <header className="dr-header fade-in">
        <div className="dr-header-left">
          <div className="dr-header-icon" aria-hidden="true">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 3l1.9 4.5L18.5 9l-4.6 1.5L12 15l-1.9-4.5L5.5 9l4.6-1.5L12 3z" />
              <path d="M5 17l.9 2.1L8 20l-2.1.9L5 23l-.9-2.1L2 20l2.1-.9L5 17z" />
            </svg>
          </div>
          <div>
            <h1 className="dr-title">Deficiency Risk Assessment</h1>
            <p className="dr-subtitle">
              Get personalized nutritional deficiency risk estimates, contributing factors, and practical recommendations.
            </p>
          </div>
        </div>
      </header>

      {error && (
        <div className="dr-error-banner fade-in">
          <span>!</span>
          <span>{error}</span>
        </div>
      )}

      {/* 3-Column Deficiency Risk Assessment Workspace */}
      <div className="dr-workspace">
        {/* Left Column: Your Data for Assessment */}
        <aside className="glass-card dr-card dr-data-card fade-in">
          <h2 className="dr-card-title">Your Data for Assessment</h2>

          <div className="dr-source-list">
            <Link to="/health-profile" className="dr-source-item">
              <div className="dr-source-left">
                <span className="dr-source-icon" aria-hidden="true">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                    <circle cx="12" cy="7" r="4" />
                  </svg>
                </span>
                <div>
                  <div className="dr-source-name">Health Profile</div>
                  <div className="dr-source-meta">
                    {myStats.profile ? 'Age, gender, height, weight ready' : 'Add biometrics & lifestyle'}
                  </div>
                </div>
              </div>
              <span className={`dr-check-circle ${myStats.profile ? 'dr-check-circle--done' : ''}`} aria-hidden="true">
                ✓
              </span>
            </Link>

            <Link to="/food-diary" className="dr-source-item">
              <div className="dr-source-left">
                <span className="dr-source-icon" aria-hidden="true">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2" />
                    <path d="M7 2v20" />
                    <path d="M21 15V2v0a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7" />
                  </svg>
                </span>
                <div>
                  <div className="dr-source-name">Food Diary</div>
                  <div className="dr-source-meta">
                    {myStats.entries > 0 ? `${myStats.entries} meals (${myStats.foodDays}d)` : 'No meals logged yet'}
                  </div>
                </div>
              </div>
              <span className={`dr-check-circle ${myStats.entries > 0 ? 'dr-check-circle--done' : ''}`} aria-hidden="true">
                ✓
              </span>
            </Link>

            <Link to="/symptoms" className="dr-source-item">
              <div className="dr-source-left">
                <span className="dr-source-icon" aria-hidden="true">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M9 11l3 3L22 4" />
                    <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" />
                  </svg>
                </span>
                <div>
                  <div className="dr-source-name">Symptoms</div>
                  <div className="dr-source-meta">
                    {myStats.symptoms > 0 ? `${myStats.symptoms} symptoms recorded` : 'No symptoms recorded'}
                  </div>
                </div>
              </div>
              <span className={`dr-check-circle ${myStats.symptoms > 0 ? 'dr-check-circle--done' : ''}`} aria-hidden="true">
                ✓
              </span>
            </Link>

            <Link to="/blood-tests" className="dr-source-item">
              <div className="dr-source-left">
                <span className="dr-source-icon" aria-hidden="true">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M10 2v7.527a2 2 0 0 1-.211.896L4.72 20.55a1 1 0 0 0 .9 1.45h12.76a1 1 0 0 0 .9-1.45l-5.069-10.127A2 2 0 0 1 14 9.527V2" />
                    <path d="M8.5 2h7" />
                  </svg>
                </span>
                <div>
                  <div className="dr-source-name">
                    Blood Tests <span className="dr-optional-tag">(Optional)</span>
                  </div>
                  <div className="dr-source-meta">
                    {myStats.latestLabDate ? `${myStats.labs} results • ${myStats.latestLabDate}` : 'Optional lab biomarkers'}
                  </div>
                </div>
              </div>
              <span className={`dr-check-circle ${myStats.labs > 0 ? 'dr-check-circle--done' : ''}`} aria-hidden="true">
                ✓
              </span>
            </Link>
          </div>

          <button
            type="button"
            className="btn btn-primary dr-run-btn"
            onClick={handleRunAssessment}
            disabled={loading}
          >
            {loading ? 'Running Assessment…' : 'Run Assessment'}
          </button>

          <div className="dr-last-run">
            {lastAssessedAt ? `Last assessment: ${lastAssessedAt}` : 'Click Run Assessment to evaluate'}
          </div>
        </aside>

        {/* Center Column: Overall Risk + Deficiency Risk by Nutrient */}
        <main className="dr-center-col fade-in fade-in-delay-1">
          {/* Top Overall Risk Card */}
          <section className="glass-card dr-card">
            <h2 className="dr-card-title">Nutritional Deficiency Risk Assessment</h2>
            <div className="dr-overall-body">
              <div className="dr-gauge-wrap">
                <svg className="dr-gauge-svg" width="160" height="96" viewBox="0 0 160 96">
                  <defs>
                    <linearGradient id="drGaugeGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                      <stop offset="0%" stopColor="#4CAF50" />
                      <stop offset="50%" stopColor="#E5A93B" />
                      <stop offset="100%" stopColor="#D94E41" />
                    </linearGradient>
                  </defs>
                  <path
                    d="M 16 82 A 64 64 0 0 1 144 82"
                    fill="none"
                    stroke="#E5ECE7"
                    strokeWidth="12"
                    strokeLinecap="round"
                  />
                  <path
                    d="M 16 82 A 64 64 0 0 1 144 82"
                    fill="none"
                    stroke="url(#drGaugeGrad)"
                    strokeWidth="12"
                    strokeLinecap="round"
                    strokeDasharray={gaugeArc}
                    strokeDashoffset={gaugeOffset}
                  />
                </svg>
                <div className="dr-gauge-center">
                  <div className="dr-gauge-label">Overall Risk</div>
                  <span className={`dr-risk-pill dr-risk-pill--${overallRisk.level.toLowerCase()}`}>
                    {overallRisk.level}
                  </span>
                  <div className="dr-gauge-pct">({overallRisk.pct}%)</div>
                </div>
              </div>

              <div className="dr-overall-callout">
                <span className="dr-callout-icon" aria-hidden="true">i</span>
                <p>
                  {predictions.length === 0
                    ? 'Click "Run Assessment" to analyze your Health Profile, Food Diary, Symptoms, and optional Blood Tests.'
                    : overallRisk.level === 'High'
                      ? 'Elevated nutritional deficiency risk detected. Review contributing factors and prioritize targeted meals.'
                      : overallRisk.level === 'Moderate'
                        ? 'You have a moderate risk of certain nutritional deficiencies. Review the details below and follow the recommendations.'
                        : 'Your current nutritional risk profile looks balanced. Keep maintaining diverse, nutrient-dense meals.'}
                </p>
              </div>
            </div>
          </section>

          {/* Deficiency Risk by Nutrient Table */}
          <section className="glass-card dr-card">
            <h2 className="dr-card-title">Deficiency Risk by Nutrient</h2>

            {loading && predictions.length === 0 ? (
              <div className="dr-loading-box">Calculating nutrient risk estimates…</div>
            ) : predictions.length === 0 ? (
              <div className="dr-loading-box">No assessment loaded yet. Click Run Assessment to begin.</div>
            ) : (
              <div className="dr-table-wrap">
                <table className="dr-nutrient-table">
                  <thead>
                    <tr>
                      <th>Nutrient</th>
                      <th>Risk Level</th>
                      <th>Probability</th>
                      <th>Confidence</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {predictions.map((row) => {
                      const isSelected = (selectedResult?.nutrient || selectedNutrient) === row.nutrient;
                      const levelSlug = (row.risk_level || 'Low').toLowerCase();
                      const pct = Math.round(row.risk_pct ?? (row.updated_risk || 0) * 100);
                      return (
                        <tr
                          key={row.nutrient}
                          className={`dr-nutrient-row ${isSelected ? 'dr-nutrient-row--selected' : ''}`}
                          onClick={() => setSelectedNutrient(row.nutrient)}
                        >
                          <td>
                            <div className="dr-nutrient-name">
                              <NutrientIcon nutrientKey={row.nutrient} />
                              <span>{NUTRIENT_LABELS[row.nutrient] || row.nutrient}</span>
                            </div>
                            {row.blood_test_used && (
                              <span className="dr-lab-badge" title={row.lab_evidence}>
                                Lab Evidence
                              </span>
                            )}
                          </td>
                          <td>
                            <span className={`dr-risk-pill dr-risk-pill--${levelSlug}`}>
                              {row.risk_level}
                            </span>
                          </td>
                          <td className="dr-prob-cell">{pct}%</td>
                          <td>
                            <span className="dr-conf-tag">{row.confidence_level || 'Moderate'}</span>
                          </td>
                          <td>
                            <div className="dr-status-track">
                              <div
                                className={`dr-status-fill dr-status-fill--${levelSlug}`}
                                style={{ width: `${Math.max(8, pct)}%` }}
                              />
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            <div className="dr-disclaimer-box">
              <span className="dr-callout-icon" aria-hidden="true">i</span>
              <span>
                These are risk estimates, not a medical diagnosis. Please consult a healthcare professional for proper evaluation.
              </span>
            </div>
          </section>
        </main>

        {/* Right Column: Stacked Cards */}
        <aside className="dr-right-col fade-in fade-in-delay-2">
          {/* 1. Contributing Factors */}
          <section className="glass-card dr-card">
            <div className="dr-panel-head">
              <h2 className="dr-card-title" style={{ marginBottom: 0 }}>
                Contributing Factors ({NUTRIENT_LABELS[selectedResult?.nutrient || selectedNutrient] || selectedNutrient})
              </h2>
            </div>

            <div className="dr-factors-list">
              {selectedResult?.blood_test_used && selectedResult?.lab_evidence && (
                <div className="dr-factor-item dr-factor-item--lab">
                  <span className="dr-factor-cat">lab evidence</span>
                  <span className="dr-factor-text">{selectedResult.lab_evidence}</span>
                </div>
              )}

              {selectedResult?.contributing_factors?.length > 0 ? (
                selectedResult.contributing_factors.slice(0, 5).map((c, idx) => {
                  const cat = (c.category || 'dietary').toLowerCase();
                  const impactArrow = c.impact === 'reduces_risk' ? '↓' : '↑';
                  return (
                    <div key={idx} className={`dr-factor-item dr-factor-item--${cat}`}>
                      <span className="dr-factor-cat">
                        {cat} {impactArrow}
                      </span>
                      <span className="dr-factor-text">{c.description || c.feature}</span>
                    </div>
                  );
                })
              ) : (
                <p className="dr-empty-note">
                  Run an assessment and select any nutrient row to inspect SHAP and biomarker drivers.
                </p>
              )}
            </div>
          </section>

          {/* 2. Personalized Recommendations */}
          <section className="glass-card dr-card">
            <h2 className="dr-card-title">Personalized Recommendations</h2>
            {recommendations.length > 0 ? (
              <ul className="dr-rec-list">
                {recommendations.map((rec, idx) => (
                  <li key={idx} className="dr-rec-item">
                    <span className="dr-check-circle dr-check-circle--done dr-check-circle--sm" aria-hidden="true">✓</span>
                    <div>
                      <div className="dr-rec-title">
                        {rec.title} ({NUTRIENT_LABELS[rec.nutrient] || rec.nutrient} • {rec.risk_pct}%)
                      </div>
                      {Array.isArray(rec.suggested_foods) && rec.suggested_foods.length > 0 && (
                        <div className="dr-rec-detail">
                          <strong>Foods:</strong> {rec.suggested_foods.slice(0, 4).join(', ')}
                        </div>
                      )}
                      {rec.absorption_tip && <div className="dr-rec-detail">{rec.absorption_tip}</div>}
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="dr-empty-note">
                Tailored food and absorption recommendations will appear here after running an assessment.
              </p>
            )}
          </section>

          {/* 3. Previous Assessments */}
          <section className="glass-card dr-card">
            <div className="dr-panel-head">
              <h2 className="dr-card-title" style={{ marginBottom: 0 }}>Previous Assessments</h2>
            </div>

            {assessmentHistory.length === 0 ? (
              <p className="dr-empty-note">Run an assessment to save a snapshot in PostgreSQL.</p>
            ) : (
              <div className="dr-history-list">
                {assessmentHistory.slice(0, 5).map((item) => {
                  const isCurrent = activeAssessmentId === item.id;
                  const level = item.top_risk_level || 'Low';
                  return (
                    <div
                      key={item.id}
                      className={`dr-history-row ${isCurrent ? 'dr-history-row--active' : ''}`}
                    >
                      <span className="dr-history-date">{formatStamp(item.created_at)}</span>
                      <span className={`dr-risk-pill dr-risk-pill--${level.toLowerCase()}`}>
                        {level}
                      </span>
                      <div className="dr-history-actions">
                        <button
                          type="button"
                          className="dr-icon-btn"
                          title="Load saved assessment"
                          aria-label={`Load assessment ${item.id}`}
                          onClick={() => handleSelectHistory(item.id)}
                        >
                          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                            <circle cx="12" cy="12" r="3" />
                          </svg>
                        </button>
                        <button
                          type="button"
                          className="dr-icon-btn"
                          title="Download JSON report"
                          aria-label={`Download assessment ${item.id}`}
                          onClick={() => handleDownloadHistoryItem(item)}
                        >
                          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                            <polyline points="7 10 12 15 17 10" />
                            <line x1="12" y1="15" x2="12" y2="3" />
                          </svg>
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
