import { useState, useEffect, useCallback, useMemo } from 'react';
import {
  getSymptoms,
  batchSaveSymptoms,
  deleteSymptom,
} from '../api/symptoms';
import { useAuth } from '../context/AuthContext';
import './Symptoms.css';

const SEVERITY_OPTIONS = [
  { value: 'mild', label: 'Mild' },
  { value: 'moderate', label: 'Moderate' },
  { value: 'severe', label: 'Severe' },
];

export const SYMPTOM_CARDS = [
  { key: 'Fatigue', label: 'Fatigue / low energy', icon: '⚡' },
  { key: 'Hair Loss', label: 'Hair fall', icon: '🌿' },
  { key: 'Pale Skin', label: 'Pale skin', icon: '💧' },
  { key: 'Frequent Infections', label: 'Frequent infections', icon: '🛡️' },
  { key: 'Muscle Weakness', label: 'Muscle weakness', icon: '💪' },
  { key: 'Brittle Nails', label: 'Brittle nails', icon: '✋' },
  { key: 'Concentration Trouble', label: 'Poor concentration', icon: '🧠' },
  { key: 'Sleep Trouble', label: 'Sleep issues / insomnia', icon: '🌙' },
  { key: 'Mood Changes', label: 'Low mood / irritability', icon: '💭' },
  { key: 'Appetite Changes', label: 'Appetite changes', icon: '🍽️' },
];

function toLocalISODate(dateObj) {
  const y = dateObj.getFullYear();
  const m = String(dateObj.getMonth() + 1).padStart(2, '0');
  const d = String(dateObj.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export default function Symptoms() {
  const { user } = useAuth();
  const todayStr = useMemo(() => toLocalISODate(new Date()), []);
  const minDateStr = useMemo(() => {
    if (!user?.created_at) return todayStr;
    const parsed = new Date(user.created_at);
    if (Number.isNaN(parsed.getTime())) return todayStr;
    const createdStr = toLocalISODate(parsed);
    return createdStr > todayStr ? todayStr : createdStr;
  }, [user?.created_at, todayStr]);

  const [selectedDate, setSelectedDate] = useState(todayStr);
  const [symptoms, setSymptoms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState({ type: '', text: '' });
  const [additionalNotes, setAdditionalNotes] = useState('');

  // { [key]: 'none' | 'mild' | 'moderate' | 'severe' }
  const [assessments, setAssessments] = useState(() =>
    SYMPTOM_CARDS.reduce((acc, c) => ({ ...acc, [c.key]: 'none' }), {})
  );

  const populateFromEntries = useCallback((entries) => {
    const next = SYMPTOM_CARDS.reduce((acc, c) => ({ ...acc, [c.key]: 'none' }), {});
    let foundNote = '';
    entries.forEach((entry) => {
      const matched = SYMPTOM_CARDS.find(
        (c) =>
          c.key.toLowerCase() === entry.symptom_name?.toLowerCase() ||
          c.label.toLowerCase() === entry.symptom_name?.toLowerCase()
      );
      if (matched) {
        next[matched.key] = entry.severity || 'mild';
        if (entry.notes && !foundNote) foundNote = entry.notes;
      }
    });
    setAssessments(next);
    setAdditionalNotes(foundNote);
  }, []);

  const loadData = useCallback(async (targetDate = selectedDate) => {
    setLoading(true);
    try {
      const all = await getSymptoms();
      const list = Array.isArray(all) ? all : [];
      setSymptoms(list);
      populateFromEntries(list.filter((s) => s.symptom_date === targetDate));
    } catch {
      setMessage({ type: 'error', text: 'Failed to load symptoms.' });
    } finally {
      setLoading(false);
    }
  }, [selectedDate, populateFromEntries]);

  useEffect(() => {
    loadData(selectedDate);
  }, [loadData, selectedDate]);

  function toggleCard(key) {
    setMessage({ type: '', text: '' });
    setAssessments((prev) => ({
      ...prev,
      [key]: prev[key] === 'none' ? 'mild' : 'none',
    }));
  }

  function setCardSeverity(e, key, sev) {
    e.stopPropagation();
    setAssessments((prev) => ({ ...prev, [key]: sev }));
  }

  async function handleSave() {
    const items = SYMPTOM_CARDS.map((c) => ({
      symptom_name: c.key,
      severity: assessments[c.key] || 'none',
      notes: additionalNotes.trim() || null,
    }));

    const activeCount = items.filter((i) => i.severity !== 'none').length;
    const hasExisting = symptoms.some((s) => s.symptom_date === selectedDate);
    if (activeCount === 0 && !hasExisting) {
      setMessage({ type: 'error', text: 'Select at least one symptom before saving.' });
      return;
    }

    setSaving(true);
    setMessage({ type: '', text: '' });
    try {
      await batchSaveSymptoms({
        symptom_date: selectedDate,
        items,
      });
      setMessage({ type: 'success', text: `Saved ${activeCount} symptom${activeCount === 1 ? '' : 's'} for ${selectedDate}.` });
      await loadData(selectedDate);
    } catch (err) {
      setMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to save symptoms.',
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(id) {
    try {
      await deleteSymptom(id);
      await loadData(selectedDate);
    } catch {
      setMessage({ type: 'error', text: 'Failed to delete symptom.' });
    }
  }

  const selectedCount = Object.values(assessments).filter((v) => v !== 'none').length;

  return (
    <div className="page-container fade-in">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Symptoms</h1>
          <p className="page-subtitle">Select the symptoms you are experiencing (last 2–4 weeks).</p>
        </div>

        <div className="fd-date-wrap">
          <span className="fd-date-tag">Date</span>
          <input
            type="date"
            value={selectedDate}
            min={minDateStr}
            max={todayStr}
            onChange={(e) => setSelectedDate(e.target.value)}
            className="fd-date-input"
            aria-label="Symptom check-in date"
          />
        </div>
      </div>

      {message.text && (
        <div className={`hp-alert hp-alert--${message.type}`}>{message.text}</div>
      )}

      <div className="nw-card sym-main-card">
        {loading ? (
          <div className="widget-loading-inner">
            <div className="widget-spinner" />
            <span>Loading symptoms…</span>
          </div>
        ) : (
          <>
            {/* 4x2 Symptom Card Grid */}
            <div className="sym-cards-grid">
              {SYMPTOM_CARDS.map((card) => {
                const sev = assessments[card.key];
                const active = sev && sev !== 'none';
                return (
                  <div
                    key={card.key}
                    role="button"
                    tabIndex={0}
                    className={`sym-card ${active ? 'sym-card--selected' : ''}`}
                    onClick={() => toggleCard(card.key)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        toggleCard(card.key);
                      }
                    }}
                  >
                    {active && <span className="sym-check-badge" aria-hidden="true">✓</span>}
                    <div className="sym-card-top">
                      <span className="sym-card-icon" aria-hidden="true">{card.icon}</span>
                      <span className="sym-card-label">{card.label}</span>
                    </div>

                    {active && (
                      <div className="sym-sev-row" onClick={(e) => e.stopPropagation()}>
                        {SEVERITY_OPTIONS.map((opt) => (
                          <button
                            key={opt.value}
                            type="button"
                            className={`sym-sev-pill ${sev === opt.value ? 'active' : ''}`}
                            onClick={(e) => setCardSeverity(e, card.key, opt.value)}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {/* Additional Notes + Save */}
            <div className="sym-notes-section">
              <label htmlFor="sym-notes-input" className="sym-notes-label">
                Additional Notes <span className="sym-notes-opt">(optional)</span>
              </label>
              <div className="sym-notes-row">
                <input
                  id="sym-notes-input"
                  type="text"
                  className="hp-input"
                  placeholder="e.g., When did these symptoms start?"
                  value={additionalNotes}
                  onChange={(e) => setAdditionalNotes(e.target.value)}
                />
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={handleSave}
                  disabled={saving}
                  id="save-symptoms-btn"
                >
                  {saving ? 'Saving…' : `Save Symptoms${selectedCount > 0 ? ` (${selectedCount})` : ''}`}
                </button>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Recent Saved Check-ins */}
      {symptoms.length > 0 && (
        <div className="nw-card sym-history-card">
          <h3 style={{ marginBottom: '0.85rem' }}>Recent Symptom Logs</h3>
          <div className="sym-history-list">
            {symptoms.slice(0, 8).map((item) => (
              <div key={item.id} className="sym-history-row">
                <div>
                  <strong>{item.symptom_name}</strong>
                  <span className="sym-history-date"> · {item.symptom_date}</span>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                  <span className={`status-pill ${item.severity === 'severe' ? 'pill-high' : item.severity === 'moderate' ? 'pill-moderate' : 'pill-low'}`}>
                    {item.severity}
                  </span>
                  <button
                    type="button"
                    className="btn btn-ghost"
                    style={{ padding: '0.2rem 0.5rem', fontSize: '0.8rem' }}
                    onClick={() => handleDelete(item.id)}
                  >
                    Remove
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
