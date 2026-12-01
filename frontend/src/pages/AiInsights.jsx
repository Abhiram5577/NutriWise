import { useState, useEffect, useMemo } from 'react';
import {
  assessDeficiencyRisk,
  getAssessmentHistory,
  getAssessmentById,
} from '../api/deficiencyRisk';
import { getHealthProfile } from '../api/healthProfile';
import { getFoodEntries } from '../api/foodDiary';
import { getSymptoms } from '../api/symptoms';
import { getLabResults } from '../api/labResults';
import InfoTooltip from '../components/InfoTooltip';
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

const FEATURE_LABELS = {
  iron_rda_ratio: 'Iron Intake vs. RDA',
  vitamin_d_rda_ratio: 'Vitamin D Intake vs. RDA',
  vitamin_b12_rda_ratio: 'Vitamin B12 Intake vs. RDA',
  calcium_rda_ratio: 'Calcium Intake vs. RDA',
  folate_rda_ratio: 'Folate Intake vs. RDA',
  magnesium_rda_ratio: 'Magnesium Intake vs. RDA',
  zinc_rda_ratio: 'Zinc Intake vs. RDA',
  vitamin_a_rda_ratio: 'Vitamin A Intake vs. RDA',
  vitamin_c_rda_ratio: 'Vitamin C Intake vs. RDA',
  vitamin_b6_rda_ratio: 'Vitamin B6 Intake vs. RDA',
  dietary_preference: 'Dietary Pattern',
  bmi: 'Body Mass Index (BMI)',
  age: 'Age',
  gender: 'Biological Sex',
  activity_level: 'Activity Level',
  smoking_status: 'Smoking Status',
  pregnancy_status: 'Pregnancy / Lactation Status',
};

function formatFeatureLabel(raw) {
  if (!raw) return 'Contributing Factor';
  const key = String(raw).trim().toLowerCase();
  if (FEATURE_LABELS[key]) return FEATURE_LABELS[key];
  if (key.endsWith('_rda_ratio')) {
    const nut = key.replace('_rda_ratio', '');
    return `${NUTRIENT_LABELS[nut] || nut.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())} Intake vs. RDA`;
  }
  if (key.startsWith('symptom_')) {
    const sym = key.replace('symptom_', '').replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
    return `Symptom: ${sym}`;
  }
  return String(raw)
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function getBarColor(riskLevel) {
  if (riskLevel === 'High') return '#DC2626';
  if (riskLevel === 'Moderate') return '#D97706';
  return '#167A45';
}

function getPillClass(riskLevel) {
  if (riskLevel === 'High') return 'pill-high';
  if (riskLevel === 'Moderate') return 'pill-moderate';
  return 'pill-low';
}

function formatShortDate(iso) {
  if (!iso) return 'Latest';
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export default function AiInsights() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [predictions, setPredictions] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [selectedNutrient, setSelectedNutrient] = useState('iron');
  const [activeAssessmentId, setActiveAssessmentId] = useState(null);
  const [assessmentHistory, setAssessmentHistory] = useState([]);
  const [explainOpen, setExplainOpen] = useState(true);

  const [readiness, setReadiness] = useState({
    profile: false,
    foodDays: 0,
    symptoms: 0,
    labs: 0,
    dataSufficiencyWarning: null,
  });

  async function refreshHistory() {
    try {
      const rows = await getAssessmentHistory();
      if (Array.isArray(rows)) {
        setAssessmentHistory(rows);
        return rows;
      }
    } catch { /* ignore */ }
    return [];
  }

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
        const profileObj = p.status === 'fulfilled' ? p.value : null;

        setReadiness({
          profile: Boolean(profileObj && profileObj.age && profileObj.gender),
          foodDays: uniqueDays,
          symptoms: s.status === 'fulfilled' && Array.isArray(s.value) ? s.value.length : 0,
          labs: labsList.length,
        });

        const historyRows = hist.status === 'fulfilled' && Array.isArray(hist.value) ? hist.value : [];
        setAssessmentHistory(historyRows);
        if (historyRows.length > 0) {
          const latest = historyRows[0];
          const preds = Array.isArray(latest.predictions) ? latest.predictions : [];
          setPredictions(preds);
          setRecommendations(Array.isArray(latest.recommendations) ? latest.recommendations : []);
          setActiveAssessmentId(latest.id);
          if (latest.data_snapshot?.data_sufficiency_warning) {
            setReadiness((prev) => ({
              ...prev,
              dataSufficiencyWarning: latest.data_snapshot.data_sufficiency_warning,
            }));
          }
          if (preds.length > 0) setSelectedNutrient(preds[0].nutrient);
        }
      } catch { /* ignore */ }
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
      setReadiness((prev) => ({
        ...prev,
        dataSufficiencyWarning: res.readiness?.data_sufficiency_warning || null,
      }));
      if (preds.length > 0) setSelectedNutrient(preds[0].nutrient);
      await refreshHistory();
    } catch (err) {
      setError(err.response?.data?.detail || 'Unable to run deficiency risk assessment.');
    } finally {
      setLoading(false);
    }
  }

  async function handleSelectHistory(id) {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const item = await getAssessmentById(Number(id));
      const preds = Array.isArray(item.predictions) ? item.predictions : [];
      setPredictions(preds);
      setRecommendations(Array.isArray(item.recommendations) ? item.recommendations : []);
      setActiveAssessmentId(item.id);
      if (preds.length > 0) setSelectedNutrient(preds[0].nutrient);
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not load saved assessment.');
    } finally {
      setLoading(false);
    }
  }

  const sortedPredictions = useMemo(
    () => [...predictions].sort((a, b) => (b.risk_pct || 0) - (a.risk_pct || 0)),
    [predictions]
  );

  const overallRiskPct = useMemo(() => {
    if (predictions.length === 0) return 0;
    return Math.round(predictions.reduce((s, r) => s + (r.risk_pct || 0), 0) / predictions.length);
  }, [predictions]);

  const overallLevel = overallRiskPct >= 60 ? 'High' : overallRiskPct >= 30 ? 'Moderate' : 'Low';
  const activePred = predictions.find((p) => p.nutrient === selectedNutrient) || sortedPredictions[0];

  const ringRadius = 58;
  const ringCirc = 2 * Math.PI * ringRadius;
  const ringOffset = ringCirc - (Math.min(100, overallRiskPct) / 100) * ringCirc;

  return (
    <div className="page-container fade-in">
      {/* ── Page Header ── */}
      <div className="page-header-row">
        <div>
          <h1 className="page-title">AI Insights</h1>
          <p className="page-subtitle">Your personalized nutritional deficiency risk assessment.</p>
        </div>

        <div className="ai-header-controls">
          {assessmentHistory.length > 0 && (
            <select
              className="dash-timeframe-select"
              value={activeAssessmentId || ''}
              onChange={(e) => handleSelectHistory(e.target.value)}
              aria-label="Select assessment date"
            >
              {assessmentHistory.map((h) => (
                <option key={h.id} value={h.id}>
                  Assessment: {formatShortDate(h.created_at)}
                </option>
              ))}
            </select>
          )}

          <button
            type="button"
            className="btn btn-primary"
            onClick={handleRunAssessment}
            disabled={loading}
            id="run-assessment-btn"
          >
            {loading ? 'Analyzing…' : 'Run Assessment'}
          </button>
        </div>
      </div>

      {/* Data Readiness Strip */}
      <div className="ai-readiness-strip">
        <span className={`ai-ready-chip ${readiness.profile ? 'ready' : ''}`}>
          {readiness.profile ? '✓' : '○'} Health Profile
        </span>
        <span className={`ai-ready-chip ${readiness.foodDays > 0 ? 'ready' : ''}`}>
          {readiness.foodDays > 0 ? '✓' : '○'} Food Diary ({readiness.foodDays}d)
        </span>
        <span className={`ai-ready-chip ${readiness.symptoms > 0 ? 'ready' : ''}`}>
          {readiness.symptoms > 0 ? '✓' : '○'} Symptoms ({readiness.symptoms})
        </span>
        <span className={`ai-ready-chip ${readiness.labs > 0 ? 'ready' : ''}`}>
          {readiness.labs > 0 ? '✓' : '○'} Blood Tests ({readiness.labs})
        </span>
      </div>

      {error && <div className="hp-alert hp-alert--error">{error}</div>}
      {readiness.dataSufficiencyWarning && (
        <div className="fd-readonly-banner" style={{ marginBottom: '1rem' }}>
          ℹ️ {readiness.dataSufficiencyWarning}
        </div>
      )}

      {predictions.length === 0 ? (
        <div className="nw-card widget-empty">
          <div className="widget-empty-icon">✨</div>
          <p className="widget-empty-text">
            No deficiency risk assessment yet. Click <strong>Run Assessment</strong> to analyze your profile, food diary, symptoms, and lab results.
          </p>
        </div>
      ) : (
        <>
          {/* ── Main Assessment Card (Donut Left + Progress Bars Right) ── */}
          <div className="nw-card ai-main-card">
            <div className="ai-main-grid">
              {/* Left: Overall Risk Donut */}
              <div className="ai-donut-panel">
                <svg width="160" height="160" viewBox="0 0 160 160" aria-label="Overall deficiency risk">
                  <circle cx="80" cy="80" r={ringRadius} fill="none" stroke="#EDF2EF" strokeWidth="13" />
                  <circle
                    cx="80"
                    cy="80"
                    r={ringRadius}
                    fill="none"
                    stroke={getBarColor(overallLevel)}
                    strokeWidth="13"
                    strokeLinecap="round"
                    strokeDasharray={ringCirc}
                    strokeDashoffset={ringOffset}
                    transform="rotate(-90 80 80)"
                  />
                  <text x="80" y="76" textAnchor="middle" fontSize="30" fontWeight="800" fill="#14221B">
                    {overallRiskPct}%
                  </text>
                  <text x="80" y="96" textAnchor="middle" fontSize="12" fontWeight="600" fill="#52635A">
                    Overall Risk
                  </text>
                </svg>

                <span className={`status-pill ${getPillClass(overallLevel)}`} style={{ marginTop: '0.5rem' }}>
                  {overallLevel} Risk Profile
                  <InfoTooltip
                    title="Risk classification thresholds"
                    text="Low (< 35%), Moderate (35%–69%), High (≥ 70%). Confidence reflects how many data sources (Profile, Food Diary, Symptoms, Blood Tests) contributed to your assessment."
                  />
                </span>
              </div>

              {/* Right: Deficiency Risk (By Nutrient) */}
              <div className="ai-bars-panel">
                <h3 className="ai-bars-title">
                  Deficiency Risk <span className="dash-card-muted">(By Nutrient)</span>
                  <InfoTooltip
                    title="Prediction confidence & risk levels"
                    text="Click any nutrient row to inspect its top ML risk factors. Logging Food Diary meals, symptoms, and blood test values raises model confidence from Low to High."
                  />
                </h3>
                <div className="ai-nutrient-list">
                  {sortedPredictions.map((pred) => {
                    const pct = Math.round(pred.risk_pct || 0);
                    const isSelected = pred.nutrient === activePred?.nutrient;
                    return (
                      <button
                        key={pred.nutrient}
                        type="button"
                        className={`ai-nutrient-row ${isSelected ? 'selected' : ''}`}
                        onClick={() => setSelectedNutrient(pred.nutrient)}
                      >
                        <span className="ai-nutrient-name">
                          {NUTRIENT_LABELS[pred.nutrient] || pred.nutrient}
                          {pred.confidence_level && (
                            <span style={{ display: 'block', fontSize: '0.7rem', color: 'var(--text-muted)', fontWeight: 500 }}>
                              Confidence: {pred.confidence_level}
                            </span>
                          )}
                        </span>
                        <div className="dash-nutrient-track">
                          <div
                            className="dash-nutrient-fill"
                            style={{ width: `${pct}%`, backgroundColor: getBarColor(pred.risk_level) }}
                          />
                        </div>
                        <span className="ai-nutrient-pct">{pct}%</span>
                        <span className={`status-pill ${getPillClass(pred.risk_level)}`}>
                          {pred.risk_level}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>

          {/* ── Bottom Collapsible Explanation Bar ── */}
          <div className="nw-card ai-explain-card">
            <button
              type="button"
              className="ai-explain-header"
              onClick={() => setExplainOpen((o) => !o)}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem' }}>
                <span>💡</span>
                <strong>
                  Key Factors (Top Contributors — {NUTRIENT_LABELS[activePred?.nutrient] || activePred?.nutrient})
                </strong>
              </div>
              <span className="ai-explain-toggle">
                {explainOpen ? 'Hide Explanation ⌃' : 'View Explanation ⌄'}
              </span>
            </button>

            {explainOpen && activePred && (
              <div className="ai-explain-body fade-in">
                {activePred.lab_evidence && (
                  <div className="ai-lab-note">
                    🩸 <strong>Lab Evidence:</strong> {activePred.lab_evidence}
                  </div>
                )}

                <div className="ai-factors-grid">
                  {(activePred.contributing_factors || []).map((f, idx) => (
                    <div key={idx} className="ai-factor-chip">
                      <strong>{formatFeatureLabel(f.feature || f.factor || f.name)}</strong>
                      <span>
                        {f.impact || f.description || (f.shap_value != null ? `Risk impact: ${f.shap_value > 0 ? '+' : ''}${Number(f.shap_value).toFixed(2)}` : 'Model contributor')}
                      </span>
                    </div>
                  ))}
                </div>

                {recommendations.length > 0 && (
                  <div className="ai-recs-summary">
                    <strong>Actionable Dietary &amp; Supplement Guidance:</strong>
                    <ul>
                      {recommendations.slice(0, 4).map((rec, i) => {
                        if (typeof rec === 'string') return <li key={i}>{rec}</li>;
                        const headline = rec.title || NUTRIENT_LABELS[rec.nutrient] || 'Dietary Guidance';
                        const tip = rec.absorption_tip || rec.clinical_guidance || rec.recommendation || rec.message || '';
                        const foods = Array.isArray(rec.suggested_foods) && rec.suggested_foods.length > 0
                          ? ` Top sources: ${rec.suggested_foods.slice(0, 3).join(', ')}.`
                          : '';
                        const supp = rec.supplement_guidance;
                        return (
                          <li key={i}>
                            <strong>{headline}:</strong> {tip}{foods}
                            {supp && (
                              <div style={{ marginTop: '0.25rem', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                                💊 <strong>Supplement option:</strong> {supp.recommended_form} ({supp.typical_rda_range}). {supp.caution_note}
                              </div>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
