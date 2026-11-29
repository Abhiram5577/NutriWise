import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { getPredictionDemo, getPredictionForMe } from '../api/prediction';
import { getMyRecommendations, getDemoRecommendations } from '../api/recommendations';
import { getHealthProfile } from '../api/healthProfile';
import { getFoodEntries, getFoodEntriesByDate } from '../api/foodDiary';
import { getSymptoms } from '../api/symptoms';
import { getLabResults } from '../api/labResults';
import RecommendationsSection from '../components/RecommendationsSection';
import './AiInsights.css';

const PRESET_SCENARIOS = {
  vegan_fatigue: {
    name: 'Vegan with Chronic Fatigue & Tingling',
    desc: 'Simulated plant-based diet with low iron/B12 intake and neurological/energy symptoms',
    payload: {
      health_profile: { age: 29, gender: 'female', height_cm: 165, weight_kg: 56, activity_level: 'light', dietary_preference: 'vegan' },
      food_diary_entries: [
        { food_name: 'Oatmeal & Almond Milk', calories: 320, protein_g: 8, iron_mg: 1.8, calcium_mg: 120, vitamin_c_mg: 2, fiber_g: 6 },
        { food_name: 'Green Salad & Avocado', calories: 280, protein_g: 5, iron_mg: 1.5, calcium_mg: 80, vitamin_c_mg: 25, fiber_g: 8 },
        { food_name: 'White Rice & Steamed Veggies', calories: 450, protein_g: 7, iron_mg: 1.2, calcium_mg: 40, vitamin_c_mg: 15, fiber_g: 4 },
      ],
      symptoms: [
        { symptom_name: 'fatigue', severity: 'severe' },
        { symptom_name: 'tingling', severity: 'moderate' },
        { symptom_name: 'cold intolerance', severity: 'mild' },
      ],
      requested_targets: ['iron', 'vitamin_b12', 'vitamin_d', 'calcium', 'folate']
    }
  },
  indoor_worker: {
    name: 'Office Professional (Low Sun Exposure)',
    desc: 'Simulated sedentary indoor lifestyle with joint pain, low mood, and fast-food dietary pattern',
    payload: {
      health_profile: { age: 42, gender: 'male', height_cm: 178, weight_kg: 84, activity_level: 'sedentary', dietary_preference: 'omnivore' },
      food_diary_entries: [
        { food_name: 'Coffee & Croissant', calories: 380, protein_g: 6, iron_mg: 1.0, calcium_mg: 50, vitamin_c_mg: 0, fiber_g: 1 },
        { food_name: 'Fast Food Chicken Sandwich', calories: 650, protein_g: 28, iron_mg: 2.5, calcium_mg: 90, vitamin_c_mg: 2, fiber_g: 2 },
        { food_name: 'Pasta Bolognese', calories: 720, protein_g: 26, iron_mg: 3.2, calcium_mg: 110, vitamin_c_mg: 8, fiber_g: 4 },
      ],
      symptoms: [
        { symptom_name: 'bone pain', severity: 'moderate' },
        { symptom_name: 'mood changes', severity: 'moderate' },
        { symptom_name: 'muscle weakness', severity: 'mild' },
      ],
      requested_targets: ['vitamin_d', 'calcium', 'iron', 'vitamin_b12', 'folate']
    }
  },
  balanced_athlete: {
    name: 'Active Mediterranean Athlete',
    desc: 'Simulated high nutrient density, whole foods, fortified dairy, and high physical vitality',
    payload: {
      health_profile: { age: 31, gender: 'male', height_cm: 182, weight_kg: 76, activity_level: 'very_active', dietary_preference: 'omnivore' },
      food_diary_entries: [
        { food_name: 'Greek Yogurt, Berries & Walnuts', calories: 420, protein_g: 24, iron_mg: 2.0, calcium_mg: 350, vitamin_c_mg: 45, fiber_g: 7 },
        { food_name: 'Grilled Salmon Bowl & Spinach', calories: 680, protein_g: 44, iron_mg: 5.5, calcium_mg: 220, vitamin_c_mg: 35, fiber_g: 9 },
        { food_name: 'Steak & Sweet Potato', calories: 750, protein_g: 48, iron_mg: 6.8, calcium_mg: 140, vitamin_c_mg: 28, fiber_g: 8 },
      ],
      symptoms: [],
      requested_targets: ['iron', 'vitamin_d', 'vitamin_b12', 'calcium', 'folate']
    }
  }
};

const DEFICIENCY_TITLES = {
  iron: { title: 'Iron Deficiency Risk', subtitle: 'Serum Ferritin & Hemoglobin Calibration', icon: '🩸' },
  vitamin_d: { title: 'Vitamin D3 Deficiency Risk', subtitle: 'Serum 25(OH)D Photobiological Index', icon: '☀️' },
  vitamin_b12: { title: 'Vitamin B12 Deficiency Risk', subtitle: 'Serum Cobalamin & Neurological Integrity', icon: '🧬' },
  calcium: { title: 'Calcium Deficiency Risk', subtitle: 'Total Serum Calcium & Skeletal Matrix', icon: '🦴' },
  folate: { title: 'Folate Deficiency Risk', subtitle: 'Serum Folate & One-Carbon Metabolism', icon: '🍃' },
};

/**
 * Normalizes contributors whether returned as:
 * 1. Flat top_contributors array [{ feature, display_name, impact_score, category, direction }]
 * 2. Categorized dictionary { dietary: [...], symptom: [...], demographic: [...] }
 * 3. Legacy array
 */
function extractContributors(result) {
  if (!result) return [];
  
  if (Array.isArray(result.top_contributors) && result.top_contributors.length > 0) {
    return result.top_contributors;
  }
  
  if (Array.isArray(result.contributors) && result.contributors.length > 0) {
    return result.contributors;
  }
  
  if (result.contributors && typeof result.contributors === 'object') {
    const list = [];
    ['dietary', 'symptom', 'demographic'].forEach((cat) => {
      if (Array.isArray(result.contributors[cat])) {
        result.contributors[cat].forEach((item) => {
          list.push({ ...item, category: item.category || cat });
        });
      }
    });
    return list.sort((a, b) => (b.impact_score ?? b.shap_value ?? 0) - (a.impact_score ?? a.shap_value ?? 0));
  }
  
  return [];
}

export default function AiInsights() {
  const [loading, setLoading] = useState(false);
  const [predictionData, setPredictionData] = useState(null);
  const [dataGaps, setDataGaps] = useState([]);
  const [activeScenario, setActiveScenario] = useState('vegan_fatigue');
  const [mode, setMode] = useState('preset'); // 'preset' | 'my_data'
  const [error, setError] = useState(null);
  const [forceEvaluateZero, setForceEvaluateZero] = useState(false);
  const [selectedDate, setSelectedDate] = useState(() => new Date().toLocaleDateString('en-CA'));
  const [myStats, setMyStats] = useState({ profile: null, entries: 0, symptoms: 0, labs: 0, checked: false });
  const [dateMealsCount, setDateMealsCount] = useState(0);
  const [dateMealsLoading, setDateMealsLoading] = useState(false);

  // Phase 02 Recommendations State
  const [recommendationsData, setRecommendationsData] = useState(null);
  const [recLoading, setRecLoading] = useState(false);
  const [recError, setRecError] = useState(null);

  // Sync entries for currently selected evaluation date
  useEffect(() => {
    async function loadDateMeals() {
      setDateMealsLoading(true);
      try {
        const entries = await getFoodEntriesByDate(selectedDate);
        setDateMealsCount(Array.isArray(entries) ? entries.length : 0);
      } catch {
        setDateMealsCount(0);
      } finally {
        setDateMealsLoading(false);
      }
    }
    loadDateMeals();
  }, [selectedDate]);

  // On mount, check what user data is available in database
  useEffect(() => {
    async function checkUserData() {
      try {
        const [profRes, diaryRes, sympRes, labsRes] = await Promise.allSettled([
          getHealthProfile(),
          getFoodEntries(),
          getSymptoms(),
          getLabResults(),
        ]);

        setMyStats({
          profile: profRes.status === 'fulfilled' ? profRes.value : null,
          entries: diaryRes.status === 'fulfilled' && Array.isArray(diaryRes.value) ? diaryRes.value.length : 0,
          symptoms: sympRes.status === 'fulfilled' && Array.isArray(sympRes.value) ? sympRes.value.length : 0,
          labs: labsRes.status === 'fulfilled' && Array.isArray(labsRes.value) ? labsRes.value.length : 0,
          checked: true,
        });
      } catch (err) {
        console.warn('Could not inspect logged user data:', err);
        setMyStats((s) => ({ ...s, checked: true }));
      }
    }
    checkUserData();
  }, []);

  // Run assessment with preset scenario (Isolated Demo Mode)
  const handleRunPreset = async (scenarioKey) => {
    setLoading(true);
    setRecLoading(true);
    setError(null);
    setRecError(null);
    setActiveScenario(scenarioKey);
    setMode('preset');
    try {
      const scenario = PRESET_SCENARIOS[scenarioKey];
      const res = await getPredictionDemo(scenario.payload);
      setPredictionData(res.data);
      setDataGaps(res.data_gaps || []);

      // Phase 02: Fetch matching demo recommendations
      try {
        const recs = await getDemoRecommendations({
          dietary_preference: scenario.payload.health_profile.dietary_preference,
          risk_results: res.data,
          max_results: 8,
        });
        setRecommendationsData(recs);
      } catch (rErr) {
        setRecError(rErr?.response?.data?.detail || rErr.message || 'Failed to compute recommendations');
      }
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to fetch predictions');
    } finally {
      setLoading(false);
      setRecLoading(false);
    }
  };

  // Run assessment with logged in user data (Derived from authenticated session & single-day isolation)
  const handleRunMyData = async (allowZero = false) => {
    if (myStats.entries === 0 && myStats.symptoms === 0 && !allowZero) {
      setMode('my_data');
      setPredictionData(null);
      // Fetch baseline recommendations with fallback
      setRecLoading(true);
      try {
        const recs = await getMyRecommendations({ target_date: selectedDate });
        setRecommendationsData(recs);
      } catch (rErr) {
        setRecommendationsData(null);
      } finally {
        setRecLoading(false);
      }
      return;
    }

    setLoading(true);
    setRecLoading(true);
    setError(null);
    setRecError(null);
    setMode('my_data');
    try {
      const res = await getPredictionForMe({
        target_date: selectedDate,
        allow_zero_baseline: allowZero,
      });
      setPredictionData(res.data);
      setDataGaps(res.data_gaps || []);

      // Phase 02: Fetch user personalized recommendations
      try {
        const recs = await getMyRecommendations({ target_date: selectedDate });
        setRecommendationsData(recs);
      } catch (rErr) {
        setRecError(rErr?.response?.data?.detail || rErr.message || 'Failed to evaluate recommendations');
      }
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to evaluate user data');
      // If ML is offline, still try recommendations with fallback
      try {
        const recs = await getMyRecommendations({ target_date: selectedDate });
        setRecommendationsData(recs);
      } catch (rErr) {
        // ignore
      }
    } finally {
      setLoading(false);
      setRecLoading(false);
    }
  };

  const handleRefreshRecommendations = () => {
    if (mode === 'preset') {
      handleRunPreset(activeScenario);
    } else {
      handleRunMyData(forceEvaluateZero);
    }
  };

  // Load initial demo scenario explicitly labelled
  useEffect(() => {
    handleRunPreset('vegan_fatigue');
  }, []);

  const hasInsufficientData = myStats.checked && myStats.entries === 0 && myStats.symptoms === 0;

  return (
    <div className="page-container ai-insights-page" id="ai-insights-container">
      {/* ── Header ── */}
      <header className="insights-header">
        <div className="eyebrow-label">Evidence-Based Nutritional Intelligence Engine</div>
        <h1 className="insights-title">
          Diagnostic <em>Deficiency Risk Architecture</em>
        </h1>
        <p className="insights-subtitle">
          Calibrated against NHANES epidemiological cohorts using Gradient Boosted Decision Trees (XGBoost)
          and TreeSHAP feature attribution. Connects dietary intake, biometrics, and physical symptoms.
        </p>

        {/* ── Telemetry Strip (Grounded in Verified Model Benchmarks) ── */}
        <div className="telemetry-bar">
          <div className="telemetry-pill">
            <span className="dot active"></span>
            <strong>Engine:</strong> XGBoost &amp; TreeSHAP Attribution
          </div>
          <div className="telemetry-pill">
            <strong>Training Grounding:</strong> 4,983 NHANES Cohort Records
          </div>
          <div className="telemetry-pill">
            <strong>Non-Lab Benchmark:</strong> ROC-AUC: Iron 0.73 · B12 0.68 · D3 0.65
          </div>
          <div className="telemetry-pill">
            <strong>Execution:</strong> Deterministic Local Pipeline (Zero External Data Leakage)
          </div>
        </div>
      </header>

      {/* ── Control Console ── */}
      <div className="insights-console-card">
        <div className="console-tabs">
          <button
            className={`console-tab ${mode === 'preset' ? 'active' : ''}`}
            onClick={() => {
              setMode('preset');
              handleRunPreset(activeScenario);
            }}
          >
            Clinical Scenarios &amp; Demonstration
          </button>
          <button
            className={`console-tab ${mode === 'my_data' ? 'active' : ''}`}
            onClick={() => {
              setMode('my_data');
              if (!hasInsufficientData || forceEvaluateZero) {
                handleRunMyData(forceEvaluateZero);
              } else {
                setPredictionData(null);
              }
            }}
          >
            My Personal Health Data ({myStats.entries} total meals, {myStats.symptoms} symptoms)
          </button>
        </div>

        {mode === 'preset' ? (
          <div className="scenarios-grid">
            {Object.entries(PRESET_SCENARIOS).map(([key, item]) => (
              <button
                key={key}
                className={`scenario-btn ${activeScenario === key ? 'selected' : ''}`}
                onClick={() => handleRunPreset(key)}
                disabled={loading}
              >
                <div className="scenario-btn-header">
                  <span className="scenario-title">{item.name}</span>
                  {activeScenario === key && <span className="scenario-tag">Active Demo</span>}
                </div>
                <p className="scenario-desc">{item.desc}</p>
              </button>
            ))}
          </div>
        ) : (
          <div className="my-data-console">
            <div className="my-data-stats">
              <div className="stat-box">
                <span className="stat-label">Health Profile</span>
                <span className="stat-val">{myStats.profile ? 'Personalized' : 'Default / Inferred'}</span>
              </div>
              <div className="stat-box">
                <span className="stat-label">Food Diary Meals</span>
                <span className="stat-val">{myStats.entries} total entries</span>
              </div>
              <div className="stat-box">
                <span className="stat-label">Recorded Symptoms</span>
                <span className="stat-val">{myStats.symptoms} active</span>
              </div>
              <div className="stat-box">
                <span className="stat-label">Laboratory Panels</span>
                <span className="stat-val">{myStats.labs} recorded</span>
              </div>
            </div>
            <div className="eval-date-row" style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginTop: '1.25rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
              <label htmlFor="eval-date-input" style={{ fontWeight: 600, fontSize: '0.88rem', color: 'var(--text-secondary)' }}>Evaluation Date:</label>
              <input
                type="date"
                id="eval-date-input"
                value={selectedDate}
                onChange={(e) => setSelectedDate(e.target.value)}
                style={{ padding: '0.4rem 0.8rem', borderRadius: '6px', border: '1px solid var(--border-subtle)', background: 'var(--surface-input)', color: 'var(--text-primary)' }}
              />
              <span className={`badge ${dateMealsCount > 0 ? 'badge-success' : 'badge-warning'}`} style={{ fontSize: '0.78rem' }}>
                {dateMealsLoading ? 'Checking diary...' : `${dateMealsCount} meals on this date`}
              </span>
              <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Evaluates single-day intake (no multi-day combining)</span>
            </div>

            {dateMealsCount === 0 && !dateMealsLoading && (
              <div style={{ fontSize: '0.82rem', color: 'var(--accent-terracotta)', background: 'var(--accent-terracotta-subtle)', padding: '0.45rem 0.75rem', borderRadius: '6px', marginBottom: '1rem' }}>
                ℹ️ <strong>Advisory:</strong> No food diary entries logged for <strong>{selectedDate}</strong>. Risk evaluation will reflect zero-intake for this date.
              </div>
            )}

            {!hasInsufficientData && (
              <button
                className="btn-primary-botanical"
                onClick={() => handleRunMyData(false)}
                disabled={loading}
              >
                {loading ? 'Evaluating Model...' : 'Re-Run Live Risk Inference'}
              </button>
            )}
          </div>
        )}
      </div>

      {/* ── Mode Banners (Explicit separation between Demo vs Live) ── */}
      {mode === 'preset' && (
        <div className="mode-banner demo">
          <div className="mode-pill demo">DEMONSTRATION MODE</div>
          <div className="mode-banner-text">
            <strong>Viewing Clinical Demonstration Scenario:</strong> {PRESET_SCENARIOS[activeScenario]?.name}.
            <span> These results are model projections generated from a simulated archetype and are <strong>NOT</strong> based on your account.</span>
          </div>
        </div>
      )}

      {mode === 'my_data' && predictionData && (
        <div className="mode-banner live">
          <div className="mode-pill live">LIVE ACCOUNT MODE</div>
          <div className="mode-banner-text">
            <strong>Personalized Evaluation:</strong> Generated from your actual logged records for {selectedDate}
            <span> ({myStats.entries} meals, {myStats.symptoms} symptoms, {myStats.profile ? 'biometric profile' : 'default biometrics'}).</span>
          </div>
        </div>
      )}

      {/* ── Data Insufficiency Notice (Shown in Live Mode with 0 data) ── */}
      {mode === 'my_data' && hasInsufficientData && !predictionData && (
        <div className="insufficient-data-card">
          <div className="notice-icon">📋</div>
          <h3 className="notice-title">Insufficient Logged Data for Assessment</h3>
          <p className="notice-description">
            You currently have <strong>0 logged meals</strong> in your Food Diary and <strong>0 recorded symptoms</strong>.
            The ML model evaluates nutritional deficiency risks primarily through daily micronutrient intake totals and symptom patterns.
            Running the model without your data would produce uncalibrated estimates based solely on zero-intake assumptions.
          </p>
          <div className="guidance-steps">
            <Link to="/food-diary" className="btn-guidance">1. Log Meals in Food Diary</Link>
            <Link to="/symptoms" className="btn-guidance">2. Record Current Symptoms</Link>
            <Link to="/health-profile" className="btn-guidance">3. Review Health Profile</Link>
          </div>
          <div className="fallback-action">
            <span>Want to test the model baseline anyway? </span>
            <button
              className="btn-link-action"
              onClick={() => {
                setForceEvaluateZero(true);
                handleRunMyData(true);
              }}
              disabled={loading}
            >
              Evaluate with 0-intake baseline assumptions →
            </button>
          </div>
        </div>
      )}

      {/* ── Status / Error ── */}
      {error && (
        <div className="alert-banner error">
          <span className="alert-icon">⚠️</span>
          <div>
            <strong>Prediction Engine Alert:</strong> {error}
          </div>
        </div>
      )}

      {/* ── Data Gaps & Clinical Disclaimer ── */}
      {predictionData && dataGaps.length > 0 && (
        <div className="alert-banner warning">
          <span className="alert-icon">ℹ️</span>
          <div>
            <strong>Data Integration Notes &amp; Micronutrient Coverage:</strong>
            <ul className="gap-list">
              {dataGaps.map((gap, i) => (
                <li key={i}>{gap}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* ── Prediction Cards ── */}
      {loading && !predictionData && (
        <div className="loading-state">
          <div className="spinner"></div>
          <p>Computing TreeSHAP Shapley attributions &amp; risk posteriors...</p>
        </div>
      )}

      {predictionData && (
        <div className="deficiency-results-grid">
          {Object.entries(predictionData).map(([defKey, result]) => {
            const meta = DEFICIENCY_TITLES[defKey] || { title: defKey, subtitle: '', icon: '🔬' };
            const isInsufficient = result.status === 'insufficient_data';
            const probPercent = Math.round((result.risk_probability || 0) * 100);
            const levelClass = isInsufficient ? 'insufficient' : (result.risk_level || 'Low').toLowerCase();
            const contributors = extractContributors(result);

            return (
              <div className={`deficiency-card ${levelClass}`} key={defKey} id={`card-${defKey}`}>
                <div className="card-top">
                  <div className="card-title-group">
                    <span className="card-icon">{meta.icon}</span>
                    <div>
                      <h3 className="card-title">{meta.title}</h3>
                      <div className="card-subtitle">{meta.subtitle}</div>
                    </div>
                  </div>
                  <div className="badge-group">
                    <span className={`risk-badge badge-${levelClass}`}>
                      {isInsufficient ? 'Insufficient Data' : `${result.risk_level} Risk`}
                    </span>
                    <span className={`card-mode-pill ${mode === 'preset' ? 'demo' : 'live'}`}>
                      {mode === 'preset' ? 'Demo Projection' : 'Personalized'}
                    </span>
                  </div>
                </div>

                {isInsufficient ? (
                  <div style={{ padding: '0.85rem', background: 'rgba(0,0,0,0.03)', borderRadius: '8px', border: '1px solid var(--border-subtle)', marginTop: '0.5rem' }}>
                    <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                      ℹ️ {result.message}
                    </p>
                    <div style={{ marginTop: '0.6rem' }}>
                      <Link to="/food-diary" style={{ fontSize: '0.82rem', color: 'var(--accent-botanical)', textDecoration: 'underline', fontWeight: 600 }}>
                        Log meals in Food Diary for {selectedDate} →
                      </Link>
                    </div>
                  </div>
                ) : (
                  <>
                    {/* Meter Bar */}
                    <div className="meter-container">
                      <div className="meter-header">
                        <span className="meter-label">Model Probability</span>
                        <span className="meter-val">{probPercent}%</span>
                      </div>
                      <div className="meter-track">
                        <div
                          className={`meter-fill fill-${levelClass}`}
                          style={{ width: `${Math.max(5, probPercent)}%` }}
                        ></div>
                      </div>
                      <div className="meter-scale">
                        <span>0% (Optimal)</span>
                        <span>30% Threshold</span>
                        <span>60% Alert</span>
                        <span>100%</span>
                      </div>
                    </div>

                {/* Contributing Factors (SHAP Explanations) */}
                <div className="contributors-section">
                  <div className="contributors-title">Attribution &amp; Contributing Factors:</div>
                  {contributors.length > 0 ? (
                    <div className="contributors-list">
                      {contributors.map((c, idx) => {
                        const score = c.impact_score ?? c.shap_value ?? 0;
                        const label = c.display_name || c.description || c.feature;
                        const cat = c.category || 'factor';
                        return (
                          <div className="contributor-item" key={idx}>
                            <div className="contrib-left">
                              <span className={`contrib-cat-pill cat-${cat}`}>
                                {cat}
                              </span>
                              <span className="contrib-desc">{label}</span>
                            </div>
                            <span className={`contrib-impact impact-${c.direction || 'increases_risk'}`}>
                              +{Math.abs(score).toFixed(2)} SHAP
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="no-contributors">
                      No reliable explanation available (no risk-increasing factors above threshold detected for this profile).
                    </div>
                  )}
                </div>
              </>
            )}

                {/* Disclaimer */}
                <div className="card-disclaimer">
                  {result.disclaimer}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* ── Phase 02 Recommendation Engine ── */}
      <RecommendationsSection
        data={recommendationsData}
        loading={recLoading}
        error={recError}
        onRefresh={handleRefreshRecommendations}
      />

      {/* ── Clinical Notice Footer ── */}
      <footer className="clinical-notice-card">
        <h4>Medical &amp; Algorithmic Disclaimer</h4>
        <p>
          NutriWise deficiency risk estimates are derived from synthetic epidemiological models trained on NHANES-calibrated distributions.
          These probabilistic outputs are intended strictly for educational, informational, and dietary reflection purposes.
          They do NOT constitute medical diagnoses, clinical determinations, or individualized treatment protocols.
          Always confirm biomarker status through accredited clinical laboratory assays and consult a licensed physician or registered dietitian.
        </p>
      </footer>
    </div>
  );
}
