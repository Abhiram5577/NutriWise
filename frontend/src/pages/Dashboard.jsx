import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { getDailyNutritionSummary, getFoodDiarySummary } from '../api/foodDiary';
import { getLongitudinalProgress } from '../api/progress';
import FoodDiaryCalendar from '../components/dashboard/FoodDiaryCalendar';
import DeficiencyRiskCards from '../components/dashboard/DeficiencyRiskCards';
import './Dashboard.css';

function todayStr() {
  return new Date().toLocaleDateString('en-CA');
}

function getBarColor(pct) {
  if (pct >= 75) return '#167A45';
  if (pct >= 45) return '#D97706';
  return '#DC2626';
}

export default function Dashboard() {
  const [timeframeDays, setTimeframeDays] = useState(7);
  const [dailySummary, setDailySummary] = useState(null);
  const [rangeSummary, setRangeSummary] = useState(null);
  const [progressData, setProgressData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.allSettled([
      getDailyNutritionSummary(todayStr()),
      getFoodDiarySummary(timeframeDays),
      getLongitudinalProgress(12),
    ]).then(([dailyRes, rangeRes, progRes]) => {
      if (!active) return;
      if (dailyRes.status === 'fulfilled') setDailySummary(dailyRes.value);
      if (rangeRes.status === 'fulfilled') setRangeSummary(rangeRes.value);
      if (progRes.status === 'fulfilled') setProgressData(progRes.value);
      setLoading(false);
    });
    return () => { active = false; };
  }, [timeframeDays]);

  const targets = dailySummary?.targets || {
    iron_mg: 18,
    vitamin_b12_mcg: 2.4,
    calcium_mg: 1000,
    vitamin_d_mcg: 15,
  };
  const rangeRows = Array.isArray(rangeSummary?.rows) ? rangeSummary.rows : [];
  const loggedDaysCount = rangeRows.length;

  const avgFor = (field) => {
    if (loggedDaysCount === 0) return 0;
    const total = rangeRows.reduce((sum, r) => sum + (Number(r[field]) || 0), 0);
    return total / loggedDaysCount;
  };

  const nutrientBars = [
    { key: 'iron_mg', label: 'Iron', pct: Math.min(100, Math.round((avgFor('iron_mg') / (targets.iron_mg || 18)) * 100)) },
    { key: 'vitamin_b12_mcg', label: 'Vitamin B12', pct: Math.min(100, Math.round((avgFor('vitamin_b12_mcg') / (targets.vitamin_b12_mcg || 2.4)) * 100)) },
    { key: 'calcium_mg', label: 'Calcium', pct: Math.min(100, Math.round((avgFor('calcium_mg') / (targets.calcium_mg || 1000)) * 100)) },
    { key: 'vitamin_d_mcg', label: 'Vitamin D', pct: Math.min(100, Math.round((avgFor('vitamin_d_mcg') / (targets.vitamin_d_mcg || 15)) * 100)) },
  ];

  const avgIntake = Math.round(
    nutrientBars.reduce((sum, n) => sum + n.pct, 0) / nutrientBars.length
  );

  const summary = progressData?.summary || {};
  const hasAssessments = Boolean(progressData?.has_assessments);
  const hasMealPlan = (summary.total_meals ?? 0) > 0;
  const hasFoodLogs = loggedDaysCount > 0;
  const isColdStart = !loading && (!hasAssessments || !hasFoodLogs || !hasMealPlan);
  const completedChecklistSteps =
    1 + (hasFoodLogs ? 1 : 0) + (hasAssessments ? 1 : 0) + (hasMealPlan ? 1 : 0);

  const currentRisk = hasAssessments && summary.current_risk_pct != null ? `${Math.round(summary.current_risk_pct)}%` : '—';
  const riskDelta = hasAssessments ? summary.risk_reduction_delta : null;
  const adherencePct = hasMealPlan && summary.plan_adherence_pct != null ? `${Math.round(summary.plan_adherence_pct)}%` : '—';

  const checkpoints = hasAssessments ? (progressData?.checkpoints || []) : [];
  const recordedCheckpoints = checkpoints.filter((c) => c.data_type !== 'projected').length;
  const isSparseTrend = hasAssessments && (recordedCheckpoints < 2 || loggedDaysCount < 3);

  const chartW = 460;
  const chartH = 170;
  const padX = 36;
  const padY = 24;
  const plotW = chartW - padX * 2;
  const plotH = chartH - padY * 2;
  const pts = checkpoints.map((cp, i) => {
    const val = cp.overall_risk_pct ?? 0;
    const x = checkpoints.length <= 1 ? padX + plotW / 2 : padX + (i / (checkpoints.length - 1)) * plotW;
    const y = chartH - padY - (Math.min(100, Math.max(0, val)) / 100) * plotH;
    return {
      x,
      y,
      val,
      isProjected: cp.data_type === 'projected',
      label: cp.label === 'Baseline' ? 'Start' : cp.label,
    };
  });

  const linePath = pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
  const areaPath = pts.length > 0
    ? `${linePath} L${pts[pts.length - 1].x.toFixed(1)},${chartH - padY} L${pts[0].x.toFixed(1)},${chartH - padY} Z`
    : '';

  return (
    <div className="page-container fade-in">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Dashboard</h1>
          <p className="page-subtitle">Overview of your nutritional health and progress.</p>
        </div>
        <select
          className="dash-timeframe-select"
          value={timeframeDays}
          onChange={(e) => setTimeframeDays(Number(e.target.value))}
          aria-label="Dashboard timeframe"
        >
          <option value={7}>Last 7 Days</option>
          <option value={14}>Last 14 Days</option>
          <option value={30}>Last 30 Days</option>
        </select>
      </div>

      {/* ── Cold-Start Actionable Checklist ── */}
      {isColdStart && (
        <section className="nw-card dash-onboarding-card" aria-label="Getting started checklist">
          <div className="dash-onboarding-head">
            <div>
              <div className="dash-onboarding-eyebrow">Quick Start Checklist</div>
              <h2 className="dash-onboarding-title">Complete your baseline to unlock full insights</h2>
              <p className="dash-onboarding-sub">
                Your health profile is ready. Log a meal and run your baseline AI assessment to personalize recommendations and progress charts.
              </p>
            </div>
            <span className="status-pill pill-low">
              {completedChecklistSteps} of 4 complete
            </span>
          </div>

          <div className="dash-onboarding-steps">
            <div className="dash-onboarding-step dash-onboarding-step--done">
              <div className="dash-onboarding-step-top">
                <span className="dash-onboarding-badge">✓</span>
                <div>
                  <div className="dash-onboarding-step-title">Health Profile</div>
                  <div className="dash-onboarding-step-desc">Biometrics, diet &amp; RDAs calibrated.</div>
                </div>
              </div>
              <Link to="/health-profile" className="dash-card-link">Review Profile →</Link>
            </div>

            <div className={`dash-onboarding-step ${hasFoodLogs ? 'dash-onboarding-step--done' : ''}`}>
              <div className="dash-onboarding-step-top">
                <span className="dash-onboarding-badge">{hasFoodLogs ? '✓' : '2'}</span>
                <div>
                  <div className="dash-onboarding-step-title">Log First Meal</div>
                  <div className="dash-onboarding-step-desc">Track macros &amp; 10 key micronutrients.</div>
                </div>
              </div>
              <Link
                to="/food-diary"
                className={hasFoodLogs ? 'dash-card-link' : 'btn btn-primary'}
                style={hasFoodLogs ? undefined : { fontSize: '0.8rem', padding: '0.42rem 0.75rem', alignSelf: 'flex-start' }}
              >
                {hasFoodLogs ? 'Add More Meals →' : 'Log First Meal →'}
              </Link>
            </div>

            <div className={`dash-onboarding-step ${hasAssessments ? 'dash-onboarding-step--done' : ''}`}>
              <div className="dash-onboarding-step-top">
                <span className="dash-onboarding-badge">{hasAssessments ? '✓' : '3'}</span>
                <div>
                  <div className="dash-onboarding-step-title">Baseline AI Assessment</div>
                  <div className="dash-onboarding-step-desc">Detect micronutrient deficiency risks.</div>
                </div>
              </div>
              <Link
                to="/ai-insights"
                className={hasAssessments ? 'dash-card-link' : 'btn btn-primary'}
                style={hasAssessments ? undefined : { fontSize: '0.8rem', padding: '0.42rem 0.75rem', alignSelf: 'flex-start' }}
              >
                {hasAssessments ? 'View Assessment →' : 'Run Baseline AI Assessment →'}
              </Link>
            </div>

            <div className={`dash-onboarding-step ${hasMealPlan ? 'dash-onboarding-step--done' : ''}`}>
              <div className="dash-onboarding-step-top">
                <span className="dash-onboarding-badge">{hasMealPlan ? '✓' : '4'}</span>
                <div>
                  <div className="dash-onboarding-step-title">7-Day Meal Plan</div>
                  <div className="dash-onboarding-step-desc">Restriction-safe meals for your goals.</div>
                </div>
              </div>
              <Link to="/meal-planner" className="dash-card-link">
                {hasMealPlan ? 'Open Meal Plan →' : 'Generate Meal Plan →'}
              </Link>
            </div>
          </div>
        </section>
      )}

      {/* ── Top 3 KPI Cards ── */}
      <div className="dash-kpi-grid">
        <div className="nw-card dash-kpi-card">
          <div className="dash-kpi-icon dash-kpi-icon--green">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
            </svg>
          </div>
          <div className="dash-kpi-body">
            <span className="dash-kpi-label">Deficiency Risk</span>
            <div className="dash-kpi-value-row">
              <strong className="dash-kpi-value">{loading ? '…' : currentRisk}</strong>
              {!loading && riskDelta != null && (
                <span className={`status-pill ${riskDelta <= 0 ? 'pill-low' : 'pill-high'}`}>
                  {riskDelta <= 0 ? `↓ ${Math.abs(riskDelta)}%` : `↑ ${riskDelta}%`}
                </span>
              )}
              {!loading && !hasAssessments && (
                <Link to="/ai-insights" className="dash-kpi-cta">
                  Run Assessment →
                </Link>
              )}
            </div>
          </div>
        </div>

        <div className="nw-card dash-kpi-card">
          <div className="dash-kpi-icon dash-kpi-icon--blue">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="10" />
              <polyline points="12 6 12 12 16 14" />
            </svg>
          </div>
          <div className="dash-kpi-body">
            <span className="dash-kpi-label">Plan Adherence</span>
            <div className="dash-kpi-value-row">
              <strong className="dash-kpi-value">{loading ? '…' : adherencePct}</strong>
              {!loading && hasMealPlan ? (
                <span className="status-pill pill-low">
                  {summary.completed_meals ?? 0}/{summary.total_meals ?? 0} meals
                </span>
              ) : !loading ? (
                <Link to="/meal-planner" className="dash-kpi-cta">
                  Create Plan →
                </Link>
              ) : null}
            </div>
            {!loading && hasMealPlan && (
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                {summary.completed_meals ?? 0} of {summary.total_meals ?? 0} meals completed
              </span>
            )}
          </div>
        </div>

        <div className="nw-card dash-kpi-card">
          <div className="dash-kpi-icon dash-kpi-icon--amber">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 8h1a4 4 0 0 1 0 8h-1" />
              <path d="M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V8z" />
            </svg>
          </div>
          <div className="dash-kpi-body">
            <span className="dash-kpi-label">Avg. Nutrient Intake ({timeframeDays}d)</span>
            <div className="dash-kpi-value-row">
              <strong className="dash-kpi-value">{loading ? '…' : hasFoodLogs ? `${avgIntake}%` : '—'}</strong>
              {!loading && hasFoodLogs ? (
                <span className="status-pill pill-low">{loggedDaysCount}d logged</span>
              ) : !loading ? (
                <Link to="/food-diary" className="dash-kpi-cta">
                  Log First Meal →
                </Link>
              ) : null}
            </div>
          </div>
        </div>
      </div>

      {/* ── Middle 2-Column Analytics Grid ── */}
      <div className="dash-analytics-grid">
        <div className="nw-card">
          <div className="dash-card-header">
            <h3>Nutrient Summary <span className="dash-card-muted">({timeframeDays}d avg vs. Goal)</span></h3>
            <Link to="/food-diary" className="dash-card-link">Log Meal →</Link>
          </div>

          {!loading && !hasFoodLogs ? (
            <div className="widget-empty" style={{ minHeight: 165 }}>
              <p className="widget-empty-text">
                Log your first meal to measure daily Iron, Vitamin B12, Calcium, and Vitamin D intake against your personal goals.
              </p>
              <Link to="/food-diary" className="btn btn-primary" style={{ marginTop: '0.75rem', fontSize: '0.84rem' }}>
                Log First Meal →
              </Link>
            </div>
          ) : (
            <div className="dash-nutrient-bars">
              {nutrientBars.map((n) => (
                <div key={n.key} className="dash-nutrient-row">
                  <span className="dash-nutrient-name">{n.label}</span>
                  <div className="dash-nutrient-track">
                    <div
                      className="dash-nutrient-fill"
                      style={{
                        width: `${n.pct}%`,
                        backgroundColor: getBarColor(n.pct),
                      }}
                    />
                  </div>
                  <span className="dash-nutrient-pct">{n.pct}%</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="nw-card">
          <div className="dash-card-header">
            <h3>Weekly Progress</h3>
            <Link to="/progress-tracking" className="dash-card-link">Full Trajectory →</Link>
          </div>

          {!hasAssessments ? (
            <div className="widget-empty" style={{ minHeight: 165 }}>
              <p className="widget-empty-text">
                Run your baseline AI assessment to plot your deficiency risk trend over time.
              </p>
              <Link to="/ai-insights" className="btn btn-primary" style={{ marginTop: '0.75rem', fontSize: '0.84rem' }}>
                Run Baseline AI Assessment →
              </Link>
            </div>
          ) : (
            <div className="dash-area-chart">
              <svg viewBox={`0 0 ${chartW} ${chartH}`} width="100%" height="170" aria-label="Weekly progress chart">
                <defs>
                  <linearGradient id="nwAreaGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#167A45" stopOpacity="0.22" />
                    <stop offset="100%" stopColor="#167A45" stopOpacity="0.01" />
                  </linearGradient>
                </defs>

                {[25, 50, 75].map((tick) => {
                  const y = chartH - padY - (tick / 100) * plotH;
                  return (
                    <line key={tick} x1={padX} y1={y} x2={chartW - padX} y2={y} stroke="#ECF2EE" strokeWidth="1" />
                  );
                })}

                {areaPath && <path d={areaPath} fill="url(#nwAreaGrad)" />}
                {linePath && <path d={linePath} fill="none" stroke="#167A45" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />}

                {pts.map((p) => (
                  <g key={p.label}>
                    <circle
                      cx={p.x}
                      cy={p.y}
                      r="4.5"
                      fill={p.isProjected ? '#FFFFFF' : '#167A45'}
                      stroke="#167A45"
                      strokeWidth="2"
                    />
                    <text x={p.x} y={p.y - 10} textAnchor="middle" fontSize="11" fontWeight="700" fill="#14221B">
                      {Math.round(p.val)}%
                    </text>
                    <text x={p.x} y={chartH - 4} textAnchor="middle" fontSize="11" fontWeight="600" fill="#52635A">
                      {p.label}
                    </text>
                  </g>
                ))}
              </svg>
              {isSparseTrend && (
                <div className="dash-sparse-hint">
                  Log at least <strong>3 days of meals</strong> ({loggedDaysCount}/3) and{' '}
                  <strong>2 AI assessments</strong> ({recordedCheckpoints}/2) to see full recorded trend curves.
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* ── Bottom Quick Overview: Risk Cards + Food Diary Calendar ── */}
      <div className="dash-bottom-grid">
        <DeficiencyRiskCards />
        <FoodDiaryCalendar />
      </div>
    </div>
  );
}
