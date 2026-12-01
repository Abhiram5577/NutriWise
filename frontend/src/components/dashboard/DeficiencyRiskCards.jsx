/**
 * DeficiencyRiskCards — shows top High/Moderate nutrient risk cards
 * from the user's latest deficiency assessment.
 */
import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { getAssessmentHistory } from '../../api/deficiencyRisk';

const RISK_COLORS = {
  High: { bg: '#fff1f0', border: '#ffa39e', pill: '#ff4d4f', text: '#a8071a' },
  Moderate: { bg: '#fffbe6', border: '#ffe58f', pill: '#faad14', text: '#874d00' },
  Low: { bg: '#f6ffed', border: '#b7eb8f', pill: '#52c41a', text: '#135200' },
};

function NutrientLabel({ name }) {
  const labels = {
    iron: 'Iron', vitamin_d: 'Vitamin D', vitamin_b12: 'Vitamin B12',
    calcium: 'Calcium', folate: 'Folate', magnesium: 'Magnesium',
    zinc: 'Zinc', vitamin_a: 'Vitamin A', vitamin_c: 'Vitamin C', vitamin_b6: 'Vitamin B6',
  };
  return labels[name] || name;
}

export default function DeficiencyRiskCards() {
  const [cards, setCards] = useState([]);
  const [hasAssessment, setHasAssessment] = useState(false);
  const [loading, setLoading] = useState(true);
  const [assessedAt, setAssessedAt] = useState(null);

  useEffect(() => {
    getAssessmentHistory()
      .then((data) => {
        const history = Array.isArray(data) ? data : (data?.history || []);
        if (history.length === 0) { setLoading(false); return; }
        setHasAssessment(true);
        const latest = history[0];
        setAssessedAt(latest.created_at);
        const preds = Array.isArray(latest.predictions) ? latest.predictions : [];
        const prioritized = preds
          .filter((p) => p.risk_level === 'High' || p.risk_level === 'Moderate')
          .sort((a, b) => (b.risk_pct ?? 0) - (a.risk_pct ?? 0))
          .slice(0, 4);
        setCards(prioritized);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="glass-card widget-loading" aria-busy="true">
        <div className="widget-loading-inner">
          <div className="widget-spinner" />
          <span>Loading risk assessment…</span>
        </div>
      </div>
    );
  }

  if (!hasAssessment) {
    return (
      <div className="glass-card widget-empty">
        <div className="widget-empty-icon">🧬</div>
        <p className="widget-empty-text">
          No baseline AI assessment yet. Analyze your health profile, diet, and optional blood tests to uncover hidden risks.
        </p>
        <Link to="/ai-insights" className="btn btn-primary" style={{ marginTop: '0.75rem', fontSize: '0.85rem' }}>
          Run Baseline AI Assessment →
        </Link>
      </div>
    );
  }

  if (cards.length === 0) {
    return (
      <div className="glass-card widget-empty">
        <div className="widget-empty-icon">🛡️</div>
        <p className="widget-empty-text">
          All 10 tracked micronutrients are currently Low Risk based on your latest assessment.
        </p>
        <Link to="/ai-insights" className="btn btn-secondary" style={{ marginTop: '0.75rem', fontSize: '0.85rem' }}>
          View Full Report →
        </Link>
      </div>
    );
  }

  return (
    <div className="glass-card dr-risk-section">
      <div className="dr-risk-header">
        <div>
          <div className="eyebrow-label">Predictive Intelligence</div>
          <h3 className="dr-risk-title">Deficiency Risk Overview</h3>
          {assessedAt && (
            <p className="dr-risk-subtitle">
              Last assessed: {new Date(assessedAt).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}
            </p>
          )}
        </div>
        <Link to="/ai-insights" className="btn btn-secondary" style={{ fontSize: '0.8rem', padding: '0.4rem 0.9rem', alignSelf: 'flex-start' }}>
          Full Report →
        </Link>
      </div>
      <div className="dr-risk-cards-row">
        {cards.map((p) => {
          const col = RISK_COLORS[p.risk_level] || RISK_COLORS.Low;
          return (
            <div
              key={p.nutrient}
              className="dr-risk-card"
              style={{ background: col.bg, borderColor: col.border }}
            >
              <div className="dr-risk-card-top">
                <span className="dr-risk-nutrient"><NutrientLabel name={p.nutrient} /></span>
                <span className="dr-risk-pill" style={{ background: col.pill, color: '#fff' }}>
                  {p.risk_level}
                </span>
              </div>
              <div className="dr-risk-pct" style={{ color: col.text }}>
                {Math.round(p.risk_pct ?? 0)}%
              </div>
              <div className="dr-risk-label">risk probability</div>
              {p.blood_test_used && (
                <div className="dr-risk-lab-badge">🩸 Lab-confirmed</div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
