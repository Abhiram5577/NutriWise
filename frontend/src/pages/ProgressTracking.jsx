import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { getLongitudinalProgress } from '../api/progress';
import InfoTooltip from '../components/InfoTooltip';
import './ShowcasePages.css';

export default function ProgressTracking() {
  const [weeks, setWeeks] = useState(12);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    getLongitudinalProgress(weeks)
      .then((res) => setData(res))
      .catch(() => setError('Could not load longitudinal progress.'))
      .finally(() => setLoading(false));
  }, [weeks]);

  const summary = data?.summary || {};
  const checkpoints = data?.checkpoints || [];
  const deltas = data?.nutrient_deltas || [];
  const intakeBars = data?.nutrient_intake_bars || [];

  const W = 460;
  const H = 185;
  const padX = 40;
  const padY = 26;
  const plotW = W - padX * 2;
  const plotH = H - padY * 2;

  const toX = (i) =>
    checkpoints.length <= 1 ? padX + plotW / 2 : padX + (i / (checkpoints.length - 1)) * plotW;
  const toY = (pct) => H - padY - (Math.min(100, Math.max(0, pct)) / 100) * plotH;

  const hasAnyIntake = intakeBars.some((b) => b.has_intake_data);
  const topBars = intakeBars.length > 0 ? intakeBars.slice(0, 4) : deltas.slice(0, 4);
  const recordedCount = checkpoints.filter((c) => c.data_type !== 'projected').length;
  const loggedDays = summary.logged_days ?? 0;
  const isSparseTrend = Boolean(data?.has_assessments) && (recordedCount < 2 || loggedDays < 3);

  return (
    <div className="page-container fade-in">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Progress Tracking</h1>
          <p className="page-subtitle">
            Track your deficiency risk, nutrient intake, and plan adherence over time.
          </p>
        </div>

        <select
          className="dash-timeframe-select"
          value={weeks}
          onChange={(e) => setWeeks(Number(e.target.value))}
          aria-label="Tracking duration"
        >
          <option value={4}>Last 4 Weeks</option>
          <option value={8}>Last 8 Weeks</option>
          <option value={12}>Last 12 Weeks</option>
        </select>
      </div>

      {loading && (
        <div className="nw-card widget-loading">
          <div className="widget-loading-inner">
            <div className="widget-spinner" />
            <span>Loading {weeks}-week progress…</span>
          </div>
        </div>
      )}

      {error && <div className="nw-card widget-error">{error}</div>}

      {!loading && !error && data && (
        <>
          {/* 3 Top KPI Cards */}
          <div className="dash-kpi-grid">
            <div className="nw-card dash-kpi-card">
              <div className="dash-kpi-icon dash-kpi-icon--green">🛡️</div>
              <div className="dash-kpi-body">
                <span className="dash-kpi-label">Deficiency Risk</span>
                <div className="dash-kpi-value-row">
                  <strong className="dash-kpi-value">
                    {data.has_assessments ? `${summary.baseline_risk_pct}% → ${summary.current_risk_pct}%` : '—'}
                  </strong>
                  {summary.risk_reduction_delta != null && (
                    <span className={`status-pill ${summary.risk_reduction_delta <= 0 ? 'pill-low' : 'pill-high'}`}>
                      {summary.risk_reduction_delta <= 0 ? `↓ ${Math.abs(summary.risk_reduction_delta)}%` : `↑ ${summary.risk_reduction_delta}%`}
                    </span>
                  )}
                </div>
              </div>
            </div>

            <div className="nw-card dash-kpi-card">
              <div className="dash-kpi-icon dash-kpi-icon--blue">🎯</div>
              <div className="dash-kpi-body">
                <span className="dash-kpi-label">Plan Adherence</span>
                <div className="dash-kpi-value-row">
                  <strong className="dash-kpi-value">{summary.plan_adherence_pct ?? 0}%</strong>
                  <span className="status-pill pill-low">
                    {summary.completed_meals ?? 0}/{summary.total_meals ?? 0} meals
                  </span>
                </div>
              </div>
            </div>

            <div className="nw-card dash-kpi-card">
              <div className="dash-kpi-icon dash-kpi-icon--amber">📅</div>
              <div className="dash-kpi-body">
                <span className="dash-kpi-label">Tracking Duration</span>
                <div className="dash-kpi-value-row">
                  <strong className="dash-kpi-value">{weeks} Weeks</strong>
                  <span className="status-pill pill-low">
                    Diary: {summary.diary_consistency_pct ?? 0}%
                  </span>
                </div>
              </div>
            </div>
          </div>

          {!data.has_assessments ? (
            <div className="nw-card widget-empty">
              <div className="widget-empty-icon">📈</div>
              <p className="widget-empty-text">
                Run your baseline assessment on AI Insights to unlock longitudinal risk trend charts.
              </p>
              <Link to="/ai-insights" className="btn btn-primary" style={{ marginTop: '0.85rem' }}>
                Run Assessment →
              </Link>
            </div>
          ) : (
            <div className="pt-charts-grid">
              {/* Left: Deficiency Risk Trend */}
              <div className="nw-card">
                <div className="dash-card-header">
                  <h3>
                    Deficiency Risk Trend
                    <InfoTooltip
                      title="Recorded vs. projected checkpoints"
                      text="Recorded checkpoints (solid line) reflect distinct-day assessments. Projected checkpoints (dashed line) estimate future trend from your active meal plan adherence and diary consistency."
                    />
                  </h3>
                  <span style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>Solid: Recorded · Dashed: Projected</span>
                </div>

                <svg viewBox={`0 0 ${W} ${H}`} width="100%" height="185" aria-label="Deficiency risk trend">
                  {[25, 50, 75].map((tick) => (
                    <line key={tick} x1={padX} y1={toY(tick)} x2={W - padX} y2={toY(tick)} stroke="#ECF2EE" strokeWidth="1" />
                  ))}

                  {checkpoints.map((cp, i) => {
                    if (i === 0) return null;
                    const prev = checkpoints[i - 1];
                    const isProj = cp.data_type === 'projected';
                    return (
                      <line
                        key={`seg-${i}`}
                        x1={toX(i - 1)}
                        y1={toY(prev.overall_risk_pct ?? 0)}
                        x2={toX(i)}
                        y2={toY(cp.overall_risk_pct ?? 0)}
                        stroke="#167A45"
                        strokeWidth="2.8"
                        strokeDasharray={isProj ? '6 4' : undefined}
                      />
                    );
                  })}

                  {checkpoints.map((cp, i) => {
                    const x = toX(i);
                    const y = toY(cp.overall_risk_pct ?? 0);
                    const isProj = cp.data_type === 'projected';
                    return (
                      <g key={cp.label}>
                        <circle
                          cx={x}
                          cy={y}
                          r="5"
                          fill={isProj ? '#FFFFFF' : '#167A45'}
                          stroke="#167A45"
                          strokeWidth="2.5"
                        />
                        <text x={x} y={y - 10} textAnchor="middle" fontSize="11" fontWeight="700" fill="#14221B">
                          {cp.overall_risk_pct}%
                        </text>
                        <text x={x} y={H - 5} textAnchor="middle" fontSize="10.5" fontWeight="600" fill="#52635A">
                          {cp.label === 'Baseline' ? 'Start' : cp.label}
                        </text>
                      </g>
                    );
                  })}
                </svg>
                {isSparseTrend && (
                  <div className="dash-sparse-hint">
                    Log at least <strong>3 days of meals</strong> ({loggedDays}/3) and{' '}
                    <strong>2 AI assessments</strong> ({recordedCount}/2) to replace projected estimates with full recorded trend curves.
                  </div>
                )}
              </div>

              {/* Right: Nutrient Intake Improvement Vertical Bars */}
              <div className="nw-card">
                <div className="dash-card-header">
                  <h3>
                    Nutrient Intake Improvement
                    <InfoTooltip
                      title="Nutrient intake RDA calculation"
                      text="Compares your early-window vs. recent-window Food Diary average daily intake as a percentage of your personalized RDA target."
                    />
                  </h3>
                  <span style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>
                    {hasAnyIntake ? 'Baseline vs. Current RDA %' : 'No Food Diary logs yet'}
                  </span>
                </div>

                {!hasAnyIntake ? (
                  <div style={{ padding: '1.5rem 0.5rem', textAlign: 'center', color: 'var(--text-secondary)', fontSize: '0.86rem' }}>
                    <p style={{ marginBottom: '0.75rem' }}>
                      Log meals in your Food Diary to measure actual baseline-to-current micronutrient intake gains.
                    </p>
                    <Link to="/food-diary" className="btn btn-secondary" style={{ fontSize: '0.82rem' }}>
                      Go to Food Diary →
                    </Link>
                  </div>
                ) : (
                  <div className="pt-vbars">
                    {topBars.map((item) => {
                      const barPct =
                        typeof item.bar_height_pct === 'number'
                          ? Math.max(item.current_rda_pct > 0 ? 6 : 0, Math.min(100, Math.round(item.bar_height_pct)))
                          : 0;
                      const topLabel = item.has_baseline_comparison
                        ? `${item.intake_gain_pct >= 0 ? '+' : ''}${Math.round(item.intake_gain_pct)}%`
                        : `${Math.round(item.current_rda_pct ?? 0)}% RDA`;
                      const titleText = `${item.display_name}: ${Math.round(item.baseline_rda_pct ?? 0)}% → ${Math.round(item.current_rda_pct ?? 0)}% of daily RDA`;
                      return (
                        <div key={item.nutrient} className="pt-vbar-col" title={titleText}>
                          <span className="pt-vbar-val">{topLabel}</span>
                          <div className="pt-vbar-track">
                            <div className="pt-vbar-fill" style={{ height: `${barPct}%` }} />
                          </div>
                          <span className="pt-vbar-label">{item.short_label || item.display_name}</span>
                        </div>
                      );
                    })}
                  </div>
                )}
                {hasAnyIntake && loggedDays < 3 && (
                  <div className="dash-sparse-hint">
                    Showing {loggedDays === 1 ? 'Day 1 baseline' : `${loggedDays} days`} — log at least{' '}
                    <strong>3 days of meals</strong> ({loggedDays}/3) for fuller baseline-to-current intake comparisons.
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
