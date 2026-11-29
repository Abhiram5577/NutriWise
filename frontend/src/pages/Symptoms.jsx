import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  getSymptoms,
  getSymptomTrends,
  createSymptom,
  batchSaveSymptoms,
  deleteSymptom,
} from '../api/symptoms';
import { useAuth } from '../context/AuthContext';
import './Symptoms.css';

const ACTIVE_SEVERITY_LEVELS = ['mild', 'moderate', 'severe'];

const SEVERITY_LABELS = {
  none: 'None',
  mild: 'Mild',
  moderate: 'Moderate',
  severe: 'Severe',
};

export const QUESTIONNAIRE_SYMPTOMS = [
  { name: 'Low Energy / Fatigue', shortLabel: 'Fatigue', desc: 'Feeling unusually tired, lethargic, or exhausted' },
  { name: 'Hair Loss', shortLabel: 'Hair Loss', desc: 'Excessive shedding, thinning, or brittle hair' },
  { name: 'Muscle Weakness', shortLabel: 'Muscle Weakness', desc: 'Reduced strength, cramps, or muscle aches' },
  { name: 'Pale Skin', shortLabel: 'Pale Skin', desc: 'Unusual paleness in face, palms, or inner eyelids' },
  { name: 'Brittle Nails', shortLabel: 'Brittle Nails', desc: 'Thin, peeling, or easily cracked fingernails' },
  { name: 'Frequent Infections', shortLabel: 'Frequent Infections', desc: 'Recurring colds, slow-healing wounds, or low immunity' },
  { name: 'Mouth Ulcers', shortLabel: 'Mouth Ulcers', desc: 'Canker sores, cracked lip corners, or sore tongue' },
  { name: 'Mood Changes', shortLabel: 'Mood Changes', desc: 'Brain fog, irritability, anxiety, or low mood' },
];

function toLocalISODate(dateObj) {
  const y = dateObj.getFullYear();
  const m = String(dateObj.getMonth() + 1).padStart(2, '0');
  const d = String(dateObj.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function SymptomIndicatorIcon({ name }) {
  switch (name) {
    case 'Low Energy / Fatigue':
      return (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#2D6A4F" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <rect x="2" y="7" width="18" height="10" rx="2" ry="2" />
          <line x1="22" y1="11" x2="22" y2="13" />
          <line x1="6" y1="11" x2="6" y2="13" />
        </svg>
      );
    case 'Hair Loss':
      return (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#4A5B51" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M12 2v10" />
          <path d="M5 17c2-2 4-3 7-3s5 1 7 3" />
          <path d="M8 21c1.5-1.5 2.5-2 4-2s2.5.5 4 2" />
        </svg>
      );
    case 'Muscle Weakness':
      return (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#1F2E26" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M6.5 6.5h11" />
          <path d="M4 10v4" />
          <path d="M20 10v4" />
          <path d="M7 8v8" />
          <path d="M17 8v8" />
          <path d="M2 12h2" />
          <path d="M20 12h2" />
        </svg>
      );
    case 'Pale Skin':
      return (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#B45309" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z" />
        </svg>
      );
    case 'Brittle Nails':
      return (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#9A3412" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M8 21V9a4 4 0 0 1 8 0v12" />
          <path d="M10 9a2 2 0 0 1 4 0v2h-4V9z" />
        </svg>
      );
    case 'Frequent Infections':
      return (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#1B4332" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
          <line x1="12" y1="8" x2="12" y2="14" />
          <line x1="9" y1="11" x2="15" y2="11" />
        </svg>
      );
    case 'Mouth Ulcers':
      return (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#9B3B48" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M4 12c2.5-3 5.5-4 8-4s5.5 1 8 4c-2.5 3-5.5 4-8 4s-5.5-1-8-4z" />
          <path d="M7 12h10" />
        </svg>
      );
    default:
      return (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#9B3B48" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="9" />
          <path d="M9 10h.01" />
          <path d="M15 10h.01" />
          <path d="M9.5 15a3.5 3.5 0 0 0 5 0" />
        </svg>
      );
  }
}

export default function Symptoms() {
  const { user } = useAuth();
  const dateInputRef = useRef(null);

  const todayStr = useMemo(() => toLocalISODate(new Date()), []);
  const minDateStr = useMemo(() => {
    if (!user?.created_at) return todayStr;
    const parsed = new Date(user.created_at);
    if (Number.isNaN(parsed.getTime())) return todayStr;
    const createdStr = toLocalISODate(parsed);
    return createdStr > todayStr ? todayStr : createdStr;
  }, [user?.created_at, todayStr]);

  const [selectedDate, setSelectedDate] = useState(todayStr);
  const [editingHistoryDate, setEditingHistoryDate] = useState(null);

  const isToday = selectedDate === todayStr;
  const canEditQuestionnaire = isToday || editingHistoryDate === selectedDate;

  const [symptoms, setSymptoms] = useState([]);
  const [trends, setTrends] = useState([]);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState({ type: '', text: '' });

  // Questionnaire severity state: keys are symptom shortLabel (or custom name), values are 'none'|'mild'|'moderate'|'severe'
  const [assessments, setAssessments] = useState(() =>
    QUESTIONNAIRE_SYMPTOMS.reduce((acc, q) => {
      acc[q.shortLabel] = 'none';
      return acc;
    }, {})
  );
  const [customActiveSymptoms, setCustomActiveSymptoms] = useState([]); // [{ name, severity }]
  const [batchSaving, setBatchSaving] = useState(false);

  // Custom Symptom Modal state
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({
    symptom_name: '',
    severity: 'mild',
    notes: '',
  });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');

  // Delete confirm
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadData = useCallback(async (targetDate = selectedDate) => {
    setLoading(true);
    try {
      const [allSymptoms, trendData] = await Promise.all([
        getSymptoms(),
        getSymptomTrends(30),
      ]);
      setSymptoms(allSymptoms);
      setTrends(trendData);

      const dateEntries = allSymptoms.filter((s) => s.symptom_date === targetDate);
      populateEditorFromEntries(dateEntries);
    } catch {
      setMessage({ type: 'error', text: 'Failed to load symptoms.' });
    } finally {
      setLoading(false);
    }
  }, [selectedDate]);

  useEffect(() => {
    loadData(selectedDate);
  }, [loadData, selectedDate]);

  const hasSavedEntriesForSelectedDate = useMemo(
    () => symptoms.some((s) => s.symptom_date === selectedDate),
    [symptoms, selectedDate]
  );

  // Group symptoms by date, newest first
  const groupedHistory = useMemo(() => {
    const groups = new Map();
    symptoms.forEach((s) => {
      if (!groups.has(s.symptom_date)) {
        groups.set(s.symptom_date, []);
      }
      groups.get(s.symptom_date).push(s);
    });
    return Array.from(groups.entries()).sort((a, b) => (a[0] < b[0] ? 1 : -1));
  }, [symptoms]);

  const maxTrendCount = useMemo(
    () => trends.reduce((max, t) => Math.max(max, t.count), 1),
    [trends]
  );

  const formattedSelectedDate = useMemo(() => {
    if (!selectedDate) return '';
    const [y, m, d] = selectedDate.split('-').map(Number);
    const dt = new Date(y, m - 1, d);
    return dt.toLocaleDateString('en-GB', {
      weekday: 'short',
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  }, [selectedDate]);

  function formatHistoryDate(dateStr) {
    const [y, m, d] = dateStr.split('-').map(Number);
    const dt = new Date(y, m - 1, d);
    return dt.toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  }

  function handleClear() {
    setAssessments(
      QUESTIONNAIRE_SYMPTOMS.reduce((acc, q) => {
        acc[q.shortLabel] = 'none';
        return acc;
      }, {})
    );
    setCustomActiveSymptoms([]);
    if (editingHistoryDate) {
      setEditingHistoryDate(null);
      setSelectedDate(todayStr);
    }
    setMessage({ type: '', text: '' });
  }

  function handleDateChange(e) {
    const nextDate = e.target.value;
    if (!nextDate) return;
    let clamped = nextDate;
    if (clamped < minDateStr) clamped = minDateStr;
    if (clamped > todayStr) clamped = todayStr;
    setSelectedDate(clamped);
    setEditingHistoryDate(null);
    const existingForDate = symptoms.filter((s) => s.symptom_date === clamped);
    populateEditorFromEntries(existingForDate);
  }

  function populateEditorFromEntries(entries) {
    const nextAssessments = QUESTIONNAIRE_SYMPTOMS.reduce((acc, q) => {
      acc[q.shortLabel] = 'none';
      return acc;
    }, {});
    const extras = [];

    entries.forEach((entry) => {
      const matched = QUESTIONNAIRE_SYMPTOMS.find(
        (q) =>
          q.shortLabel.toLowerCase() === entry.symptom_name.toLowerCase() ||
          q.name.toLowerCase() === entry.symptom_name.toLowerCase()
      );
      if (matched) {
        nextAssessments[matched.shortLabel] = entry.severity;
      } else {
        extras.push({ name: entry.symptom_name, severity: entry.severity, notes: entry.notes || '' });
      }
    });

    setAssessments(nextAssessments);
    setCustomActiveSymptoms(extras);
  }

  // Click Edit pencil on a history row -> load ALL symptoms logged on that date into the editor
  function handleEditDateRow(dateStr, entries) {
    setSelectedDate(dateStr);
    setEditingHistoryDate(dateStr);
    populateEditorFromEntries(entries);
    setMessage({ type: '', text: '' });
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function toggleSymptomChip(shortLabel) {
    if (!canEditQuestionnaire) return;
    setAssessments((prev) => ({
      ...prev,
      [shortLabel]: prev[shortLabel] === 'none' ? 'mild' : 'none',
    }));
  }

  function setSymptomSeverity(shortLabel, level) {
    if (!canEditQuestionnaire) return;
    setAssessments((prev) => ({
      ...prev,
      [shortLabel]: level,
    }));
  }

  function toggleCustomChip(name) {
    if (!canEditQuestionnaire) return;
    setCustomActiveSymptoms((prev) =>
      prev.map((c) =>
        c.name === name ? { ...c, severity: c.severity === 'none' ? 'mild' : 'none' } : c
      )
    );
  }

  function setCustomSeverity(name, level) {
    if (!canEditQuestionnaire) return;
    setCustomActiveSymptoms((prev) =>
      prev.map((c) => (c.name === name ? { ...c, severity: level } : c))
    );
  }

  async function handleBatchSave() {
    if (!canEditQuestionnaire) return;

    const standardItems = QUESTIONNAIRE_SYMPTOMS.map((q) => ({
      symptom_name: q.shortLabel,
      severity: assessments[q.shortLabel] || 'none',
      notes: q.desc,
    }));

    const customItems = customActiveSymptoms.map((c) => ({
      symptom_name: c.name,
      severity: c.severity || 'none',
      notes: c.notes || null,
    }));

    const allItems = [...standardItems, ...customItems];
    const activeCount = allItems.filter((i) => i.severity !== 'none').length;

    // Allow saving all 'none' when updating an existing date check-in (to clear/remove them), otherwise require >= 1
    if (activeCount === 0 && !editingHistoryDate && !hasSavedEntriesForSelectedDate) {
      setMessage({ type: 'error', text: 'Select at least one symptom and its severity before saving.' });
      return;
    }

    setBatchSaving(true);
    setMessage({ type: '', text: '' });
    try {
      await batchSaveSymptoms({
        symptom_date: selectedDate || todayStr,
        items: allItems,
      });
      const wasUpdating = Boolean(editingHistoryDate || hasSavedEntriesForSelectedDate);
      setMessage({
        type: 'success',
        text: wasUpdating
          ? `Updated symptoms for ${formattedSelectedDate}.`
          : `Saved ${activeCount} symptom${activeCount > 1 ? 's' : ''} for ${formattedSelectedDate}.`,
      });
      setEditingHistoryDate(null);
      setSelectedDate(todayStr);
      await loadData(todayStr);
    } catch (err) {
      const detail = err.response?.data?.detail;
      setMessage({ type: 'error', text: typeof detail === 'string' ? detail : 'Failed to save symptoms.' });
    } finally {
      setBatchSaving(false);
    }
  }

  function openAddModal() {
    if (!canEditQuestionnaire) return;
    setForm({
      symptom_name: '',
      severity: 'mild',
      notes: '',
    });
    setFormError('');
    setShowModal(true);
  }

  function closeModal() {
    setShowModal(false);
    setFormError('');
  }

  async function handleCustomSubmit(e) {
    e.preventDefault();
    setFormError('');
    const cleanName = form.symptom_name.trim();
    if (!cleanName) {
      setFormError('Symptom name is required.');
      return;
    }

    const lowerKey = cleanName.toLowerCase();

    // Case-insensitive match against existing presets (e.g. "mood changes" == "Mood Changes")
    const stdMatch = QUESTIONNAIRE_SYMPTOMS.find(
      (q) => q.shortLabel.toLowerCase() === lowerKey || q.name.toLowerCase() === lowerKey
    );

    const targetName = stdMatch ? stdMatch.shortLabel : cleanName;
    const targetNotes = form.notes.trim() || (stdMatch ? stdMatch.desc : null);

    if (stdMatch) {
      setAssessments((prev) => ({ ...prev, [stdMatch.shortLabel]: form.severity }));
    } else {
      setCustomActiveSymptoms((prev) => {
        const exists = prev.some((c) => c.name.trim().toLowerCase() === lowerKey);
        if (exists) {
          return prev.map((c) =>
            c.name.trim().toLowerCase() === lowerKey
              ? { ...c, severity: form.severity, notes: targetNotes || '' }
              : c
          );
        }
        return [...prev, { name: cleanName, severity: form.severity, notes: targetNotes || '' }];
      });
    }

    setSaving(true);
    try {
      await createSymptom({
        symptom_name: targetName,
        severity: form.severity,
        symptom_date: selectedDate || todayStr,
        notes: targetNotes,
      });
      setMessage({ type: 'success', text: `Saved "${targetName}" (${SEVERITY_LABELS[form.severity]}) for ${formattedSelectedDate}.` });
      closeModal();
      await loadData(selectedDate || todayStr);
    } catch (err) {
      const detail = err.response?.data?.detail;
      setFormError(typeof detail === 'string' ? detail : 'Failed to save custom symptom.');
    } finally {
      setSaving(false);
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await Promise.all(deleteTarget.ids.map((id) => deleteSymptom(id)));
      setMessage({ type: 'success', text: `Deleted ${deleteTarget.label}.` });
      setDeleteTarget(null);
      await loadData();
    } catch (err) {
      const detail = err.response?.data?.detail;
      setMessage({ type: 'error', text: typeof detail === 'string' ? detail : 'Failed to delete entry.' });
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="page-container symp-page">
      {message.text && (
        <div className={`symp-message symp-message--${message.type} fade-in`}>
          <span>{message.type === 'success' ? '✓' : '!'}</span>
          <span>{message.text}</span>
          <button type="button" className="symp-message-close" onClick={() => setMessage({ type: '', text: '' })}>✕</button>
        </div>
      )}

      <div className="symp-workspace">
        {/* Left Column: Symptoms Questionnaire */}
        <section className="glass-card symp-card-panel symp-questionnaire-panel fade-in">
          <div className="symp-q-top">
            <div className="symp-q-title-wrap">
              <div className="symp-bell-icon" aria-hidden="true">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
                  <path d="M13.73 21a2 2 0 0 1-3.46 0" />
                </svg>
              </div>
              <div>
                <h1 className="symp-q-heading">
                  {editingHistoryDate ? `Edit Symptoms (${formattedSelectedDate})` : 'Symptoms Questionnaire'}
                </h1>
                <p className="symp-q-sub">
                  Record the symptoms you are experiencing. This helps in assessing possible nutritional deficiencies.
                </p>
              </div>
            </div>

            {canEditQuestionnaire && (
              <button type="button" className="btn btn-secondary symp-custom-btn" onClick={openAddModal}>
                + Add Custom Symptom
              </button>
            )}
          </div>

          {/* Date Selector Row (matches Food Diary calendar pill & bounds) */}
          <div className="symp-date-row">
            <span className="symp-date-label">Date</span>
            <div className="symp-date-wrap">
              <button
                type="button"
                className="symp-date-pill"
                onClick={() => {
                  if (dateInputRef.current?.showPicker) {
                    dateInputRef.current.showPicker();
                  } else {
                    dateInputRef.current?.click();
                  }
                }}
                aria-label="Select date for symptom entry"
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
                  <line x1="16" y1="2" x2="16" y2="6" />
                  <line x1="8" y1="2" x2="8" y2="6" />
                  <line x1="3" y1="10" x2="21" y2="10" />
                </svg>
                <span>{formattedSelectedDate}</span>
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="6 9 12 15 18 9" />
                </svg>
              </button>
              <input
                ref={dateInputRef}
                type="date"
                className="symp-date-input-anchor"
                value={selectedDate}
                min={minDateStr}
                max={todayStr}
                onChange={handleDateChange}
                tabIndex={-1}
                aria-hidden="true"
              />
            </div>

            {!canEditQuestionnaire && (
              <span className="symp-readonly-badge">Past date (Read-only)</span>
            )}
          </div>

          <h2 className="symp-list-heading">Select Symptoms and Severity</h2>

          {/* Compact 2-Column Chip + Segmented Severity Grid */}
          <div className="symp-chip-grid">
            {QUESTIONNAIRE_SYMPTOMS.map((q) => {
              const severity = assessments[q.shortLabel] || 'none';
              const active = severity !== 'none';
              return (
                <div
                  key={q.name}
                  className={`symp-chip-card ${active ? 'symp-chip-card--active' : ''} ${
                    !canEditQuestionnaire ? 'symp-chip-card--disabled' : ''
                  }`}
                >
                  <button
                    type="button"
                    className="symp-chip-toggle"
                    disabled={!canEditQuestionnaire}
                    onClick={() => toggleSymptomChip(q.shortLabel)}
                    aria-pressed={active}
                  >
                    <span className="symp-q-row-icon">
                      <SymptomIndicatorIcon name={q.name} />
                    </span>
                    <span className="symp-chip-name">{q.name}</span>
                    <span className="symp-chip-state">{active ? '✓' : '+'}</span>
                  </button>

                  {active && (
                    <div className="symp-seg-bar" role="group" aria-label={`${q.name} severity`}>
                      {ACTIVE_SEVERITY_LEVELS.map((level) => (
                        <button
                          key={level}
                          type="button"
                          disabled={!canEditQuestionnaire}
                          className={`symp-seg-btn symp-seg-btn--${level} ${
                            severity === level ? 'symp-seg-btn--active' : ''
                          }`}
                          onClick={() => setSymptomSeverity(q.shortLabel, level)}
                        >
                          {SEVERITY_LABELS[level]}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}

            {customActiveSymptoms.map((c) => {
              const active = c.severity !== 'none';
              return (
                <div
                  key={c.name}
                  className={`symp-chip-card ${active ? 'symp-chip-card--active' : ''} ${
                    !canEditQuestionnaire ? 'symp-chip-card--disabled' : ''
                  }`}
                >
                  <button
                    type="button"
                    className="symp-chip-toggle"
                    disabled={!canEditQuestionnaire}
                    onClick={() => toggleCustomChip(c.name)}
                    aria-pressed={active}
                  >
                    <span className="symp-q-row-icon">
                      <SymptomIndicatorIcon name={c.name} />
                    </span>
                    <span className="symp-chip-name">{c.name}</span>
                    <span className="symp-chip-state">{active ? '✓' : '+'}</span>
                  </button>

                  {active && (
                    <div className="symp-seg-bar" role="group" aria-label={`${c.name} severity`}>
                      {ACTIVE_SEVERITY_LEVELS.map((level) => (
                        <button
                          key={level}
                          type="button"
                          disabled={!canEditQuestionnaire}
                          className={`symp-seg-btn symp-seg-btn--${level} ${
                            c.severity === level ? 'symp-seg-btn--active' : ''
                          }`}
                          onClick={() => setCustomSeverity(c.name, level)}
                        >
                          {SEVERITY_LABELS[level]}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Questionnaire Footer */}
          <div className="symp-q-footer-bar">
            <div className="symp-disclaimer">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="12" r="10" />
                <line x1="12" y1="16" x2="12" y2="12" />
                <line x1="12" y1="8" x2="12.01" y2="8" />
              </svg>
              <span>This is not a diagnosis. It helps the system to analyze your nutritional health better.</span>
            </div>

            {canEditQuestionnaire && (
              <div className="symp-q-actions">
                <button type="button" className="btn btn-secondary symp-clear-btn" onClick={handleClear} disabled={batchSaving}>
                  {editingHistoryDate ? 'Cancel' : 'Clear'}
                </button>
                <button
                  type="button"
                  className="btn btn-primary symp-save-btn"
                  onClick={handleBatchSave}
                  disabled={batchSaving}
                  id="symp-batch-save-btn"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <polyline points="20 6 9 17 4 12" />
                  </svg>
                  <span>
                    {batchSaving
                      ? 'Saving…'
                      : editingHistoryDate || hasSavedEntriesForSelectedDate
                        ? 'Update Symptoms'
                        : 'Save Symptoms'}
                  </span>
                </button>
              </div>
            )}
          </div>
        </section>

        {/* Right Column: History & Trends */}
        <div className="symp-right-col fade-in fade-in-delay-1">
          {/* Top: Your Symptom History */}
          <section className="glass-card symp-card-panel">
            <div className="symp-panel-header">
              <div className="symp-panel-title-row">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <circle cx="12" cy="12" r="10" />
                  <polyline points="12 6 12 12 16 14" />
                </svg>
                <h2 className="symp-panel-title">Your Symptom History</h2>
              </div>
              <span className="symp-history-count">{symptoms.length} logged</span>
            </div>

            {loading ? (
              <div style={{ textAlign: 'center', padding: 'var(--space-lg)' }}>
                <div className="symp-loading-spinner" />
              </div>
            ) : groupedHistory.length === 0 ? (
              <p className="symp-empty-text">
                No symptoms recorded yet. Use the questionnaire on the left to log your first check-in.
              </p>
            ) : (
              <div className="symp-history-table-wrap">
                <table className="symp-history-table">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Reported Symptoms</th>
                      <th aria-label="Actions" />
                    </tr>
                  </thead>
                  <tbody>
                    {groupedHistory.map(([dateStr, items]) => (
                      <tr key={dateStr} className={editingHistoryDate === dateStr ? 'symp-history-row--editing' : ''}>
                        <td className="symp-history-date">{formatHistoryDate(dateStr)}</td>
                        <td>
                          <div className="symp-history-pills">
                            {items.map((item) => (
                              <span
                                key={item.id}
                                className={`symp-history-pill symp-history-pill--${item.severity}`}
                              >
                                {item.symptom_name} ({SEVERITY_LABELS[item.severity] || item.severity})
                              </span>
                            ))}
                          </div>
                        </td>
                        <td className="symp-history-actions">
                          <button
                            type="button"
                            className="symp-icon-btn"
                            onClick={() => handleEditDateRow(dateStr, items)}
                            aria-label={`Edit symptoms for ${formatHistoryDate(dateStr)}`}
                            title="Edit check-in"
                          >
                            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                              <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
                            </svg>
                          </button>
                          <button
                            type="button"
                            className="symp-icon-btn symp-icon-btn--danger"
                            onClick={() =>
                              setDeleteTarget({
                                ids: items.map((i) => i.id),
                                label: `${items.length} entr${items.length > 1 ? 'ies' : 'y'} on ${formatHistoryDate(dateStr)}`,
                              })
                            }
                            aria-label={`Delete symptoms for ${formatHistoryDate(dateStr)}`}
                            title="Delete check-in"
                          >
                            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <polyline points="3 6 5 6 21 6" />
                              <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                            </svg>
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Bottom: Symptom Trends (Last 30 Days) */}
          <section className="glass-card symp-card-panel">
            <div className="symp-panel-header">
              <div className="symp-panel-title-row">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <line x1="18" y1="20" x2="18" y2="10" />
                  <line x1="12" y1="20" x2="12" y2="4" />
                  <line x1="6" y1="20" x2="6" y2="14" />
                </svg>
                <h2 className="symp-panel-title">Symptom Trends (Last 30 Days)</h2>
              </div>
            </div>

            {loading ? (
              <div style={{ textAlign: 'center', padding: 'var(--space-md)' }}>
                <div className="symp-loading-spinner" />
              </div>
            ) : trends.length === 0 ? (
              <p className="symp-empty-text">No symptom trends recorded in the last 30 days.</p>
            ) : (
              <div className="symp-trends-list">
                {trends.map((t) => {
                  const pct = Math.round((t.count / maxTrendCount) * 100);
                  return (
                    <div key={t.symptom_name} className="symp-trend-row">
                      <span className="symp-trend-name">{t.symptom_name}</span>
                      <div className="symp-trend-track">
                        <div className="symp-trend-fill" style={{ width: `${pct}%` }} />
                      </div>
                      <span className="symp-trend-count">
                        {t.count} {t.count === 1 ? 'time' : 'times'}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </div>
      </div>

      {/* Add Custom Symptom Modal */}
      {showModal && (
        <div className="symp-modal-overlay" onClick={closeModal}>
          <div className="symp-modal glass-card fade-in" onClick={(e) => e.stopPropagation()}>
            <div className="symp-modal-header">
              <h2>Add Custom Symptom</h2>
              <button type="button" className="symp-modal-close" onClick={closeModal}>✕</button>
            </div>

            {formError && (
              <div className="symp-form-error">
                <span>!</span> {formError}
              </div>
            )}

            <form onSubmit={handleCustomSubmit} className="symp-form">
              <div className="symp-form-field">
                <label htmlFor="symp-name">Symptom Name *</label>
                <input
                  type="text"
                  id="symp-name"
                  name="symptom_name"
                  placeholder="e.g. Joint stiffness, Dizziness"
                  value={form.symptom_name}
                  onChange={(e) => {
                    setForm((prev) => ({ ...prev, symptom_name: e.target.value }));
                    setFormError('');
                  }}
                  autoFocus
                />
              </div>

              <div className="symp-form-field">
                <label htmlFor="symp-severity">Severity *</label>
                <select
                  id="symp-severity"
                  name="severity"
                  value={form.severity}
                  onChange={(e) => setForm((prev) => ({ ...prev, severity: e.target.value }))}
                >
                  {ACTIVE_SEVERITY_LEVELS.map((s) => (
                    <option key={s} value={s}>
                      {SEVERITY_LABELS[s]}
                    </option>
                  ))}
                </select>
              </div>

              <div className="symp-form-field">
                <label htmlFor="symp-notes">Notes (Optional)</label>
                <textarea
                  id="symp-notes"
                  name="notes"
                  rows="3"
                  placeholder="Additional context or triggers..."
                  value={form.notes}
                  onChange={(e) => setForm((prev) => ({ ...prev, notes: e.target.value }))}
                />
              </div>

              <div className="symp-form-actions">
                <button type="button" className="btn btn-secondary" onClick={closeModal}>Cancel</button>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? 'Adding…' : 'Add Symptom'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div className="symp-modal-overlay" onClick={() => setDeleteTarget(null)}>
          <div className="symp-modal glass-card fade-in" onClick={(e) => e.stopPropagation()} style={{ maxWidth: '400px' }}>
            <div className="symp-modal-header">
              <h2>Delete Symptom</h2>
              <button type="button" className="symp-modal-close" onClick={() => setDeleteTarget(null)}>✕</button>
            </div>
            <p style={{ color: 'var(--text-secondary)', marginBottom: 'var(--space-lg)' }}>
              Are you sure you want to delete <strong>{deleteTarget.label}</strong>?
            </p>
            <div className="symp-form-actions">
              <button type="button" className="btn btn-secondary" onClick={() => setDeleteTarget(null)} disabled={deleting}>Cancel</button>
              <button type="button" className="btn btn-primary" onClick={confirmDelete} disabled={deleting} style={{ background: 'var(--accent-berry)' }}>
                {deleting ? 'Deleting…' : 'Delete'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
