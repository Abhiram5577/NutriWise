import { useState, useEffect } from 'react';
import { progressApi } from '../api/progress';
import './LongitudinalTracker.css';

export default function LongitudinalTracker() {
  const [progressData, setProgressData] = useState(null);
  const [selectedWindow, setSelectedWindow] = useState(4);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function fetchProgress() {
      try {
        setLoading(true);
        const data = await progressApi.getMe();
        setProgressData(data);
      } catch (err) {
        console.error('Failed to load progress tracking', err);
      } finally {
        setLoading(false);
      }
    }
    fetchProgress();
  }, []);

  if (loading) {
    return (
      <div className="longitudinal-tracker-card loading">
        <span>⏳ Calculating longitudinal recovery projection…</span>
      </div>
    );
  }

  const milestones = progressData?.milestones || [];
  const activeMilestone = milestones.find((m) => m.weeks === selectedWindow) || milestones[0];

  return (
    <div className="longitudinal-tracker-card">
      <div className="tracker-header">
        <div>
          <span className="eyebrow-label">Clinical Adherence &amp; Trajectory</span>
          <h3 className="tracker-title">Longitudinal Deficiency Progress Tracker</h3>
          <p className="tracker-subtitle">
            Monitors risk score changes and nutritional adherence over 4, 8, and 12-week intervention windows.
          </p>
        </div>
        <div className="window-toggle-group">
          {[4, 8, 12].map((w) => (
            <button
              key={w}
              className={`window-btn ${selectedWindow === w ? 'active' : ''}`}
              onClick={() => setSelectedWindow(w)}
            >
              {w} Weeks
            </button>
          ))}
        </div>
      </div>

      {activeMilestone && (
        <div className="milestone-details-grid">
          {/* Adherence Rate */}
          <div className="milestone-stat-box">
            <span className="stat-label">Adherence Rate</span>
            <div className="stat-value-group">
              <span className="stat-number">{activeMilestone.adherence_rate_pct}%</span>
              <span className="stat-badge">{activeMilestone.status === 'on_track' ? '✅ On Track' : '⚠️ Need Logs'}</span>
            </div>
            <div className="adherence-progress-bar">
              <div
                className="adherence-fill"
                style={{ width: `${Math.min(100, activeMilestone.adherence_rate_pct)}%` }}
              ></div>
            </div>
            <span className="stat-footer-text">
              {activeMilestone.logged_days} of {activeMilestone.total_days} days logged
            </span>
          </div>

          {/* Modeled Deficiency Risk Score */}
          <div className="milestone-stat-box">
            <span className="stat-label">Adherence-Based Estimate</span>
            <div className="stat-value-group">
              <span className="stat-number">{activeMilestone.projected_deficiency_risk_index}/100</span>
              <span className="stat-delta">
                ↓ {(65.0 - activeMilestone.projected_deficiency_risk_index).toFixed(1)} pts
              </span>
            </div>
            <p className="stat-footer-text">
              Illustrative index calculated from logged-day adherence; it is not a clinical risk prediction.
            </p>
          </div>

          {/* Average Nutrient Intake */}
          <div className="milestone-stat-box">
            <span className="stat-label">Window Daily Averages</span>
            <div className="nutrient-mini-list">
              <div className="nutrient-mini-row">
                <span>Calories:</span>
                <strong>{activeMilestone.average_daily_calories} kcal</strong>
              </div>
              <div className="nutrient-mini-row">
                <span>Dietary Iron:</span>
                <strong>{activeMilestone.average_daily_iron_mg} mg</strong>
              </div>
              <div className="nutrient-mini-row">
                <span>Dietary Calcium:</span>
                <strong>{activeMilestone.average_daily_calcium_mg} mg</strong>
              </div>
            </div>
          </div>
        </div>
      )}

      {progressData?.summary?.recommendation && (
        <div className="tracker-clinical-summary">
          💡 <strong>Clinical Adherence Note:</strong> {progressData.summary.recommendation}
        </div>
      )}
    </div>
  );
}

