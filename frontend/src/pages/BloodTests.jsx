import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  getLabResults,
  batchCreateLabResults,
  parseLabReportPdf,
  updateLabResult,
  deleteLabResult,
} from '../api/labResults';
import { useAuth } from '../context/AuthContext';
import InfoTooltip from '../components/InfoTooltip';
import './BloodTests.css';

export const CLINICAL_BIOMARKERS = [
  { name: 'Hemoglobin', displayLabel: 'Hemoglobin (Hb)', unit: 'g/dL', ref: '12.1 - 17.2', placeholder: '11.5' },
  { name: 'Vitamin B12', displayLabel: 'Vitamin B12', unit: 'pg/mL', ref: '200 - 900', placeholder: '210' },
  { name: 'Vitamin D', displayLabel: 'Vitamin D (25-OH)', unit: 'ng/mL', ref: '30 - 100', placeholder: '18' },
  { name: 'Ferritin', displayLabel: 'Serum Ferritin', unit: 'ng/mL', ref: '15 - 150', placeholder: '22' },
  { name: 'Iron', displayLabel: 'Serum Iron', unit: 'µg/dL', ref: '60 - 170', placeholder: '65' },
  { name: 'Calcium', displayLabel: 'Calcium', unit: 'mg/dL', ref: '8.5 - 10.2', placeholder: '9.1' },
];

function toLocalISODate(dateObj) {
  const y = dateObj.getFullYear();
  const m = String(dateObj.getMonth() + 1).padStart(2, '0');
  const d = String(dateObj.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function getRangeStatus(value, refRange) {
  if (value === null || value === undefined || !refRange) return null;
  const m = refRange.match(/([0-9]+(?:\.[0-9]+)?)\s*[-–]\s*([0-9]+(?:\.[0-9]+)?)/);
  if (!m) return null;
  const low = parseFloat(m[1]);
  const high = parseFloat(m[2]);
  if (value < low) return { label: 'Low', tone: 'high' };
  if (value > high) return { label: 'High', tone: 'moderate' };
  return { label: 'Normal', tone: 'low' };
}

export default function BloodTests() {
  const { user } = useAuth();
  const fileInputRef = useRef(null);

  const todayStr = useMemo(() => toLocalISODate(new Date()), []);
  const minDateStr = useMemo(() => {
    if (!user?.created_at) return todayStr;
    const parsed = new Date(user.created_at);
    if (Number.isNaN(parsed.getTime())) return todayStr;
    const createdStr = toLocalISODate(parsed);
    return createdStr > todayStr ? todayStr : createdStr;
  }, [user?.created_at, todayStr]);

  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState({ type: '', text: '' });
  const [testDate, setTestDate] = useState(todayStr);

  const [manualValues, setManualValues] = useState(() =>
    CLINICAL_BIOMARKERS.reduce((acc, b) => ({ ...acc, [b.name]: '' }), {})
  );
  const [savingBatch, setSavingBatch] = useState(false);

  const [parsingPdf, setParsingPdf] = useState(false);
  const [pdfFilename, setPdfFilename] = useState('');
  const [extractedRows, setExtractedRows] = useState([]);
  const [dragActive, setDragActive] = useState(false);
  const [editingRecord, setEditingRecord] = useState(null);
  const [editError, setEditError] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);

  const loadRecords = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getLabResults();
      setRecords(Array.isArray(data) ? data : []);
    } catch {
      setMessage({ type: 'error', text: 'Failed to load blood test records.' });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRecords();
  }, [loadRecords]);

  async function handleSaveManual(e) {
    e.preventDefault();
    setMessage({ type: '', text: '' });

    const items = [];
    for (const bio of CLINICAL_BIOMARKERS) {
      const raw = (manualValues[bio.name] || '').toString().trim();
      if (!raw) continue;
      const numVal = parseFloat(raw);
      if (Number.isNaN(numVal) || numVal < 0) {
        setMessage({ type: 'error', text: `Please enter a valid number for ${bio.displayLabel}.` });
        return;
      }
      items.push({
        test_name: bio.name,
        result_value: numVal,
        unit: bio.unit,
        reference_range: bio.ref,
        notes: null,
      });
    }

    if (items.length === 0) {
      setMessage({ type: 'error', text: 'Enter at least one biomarker value before saving.' });
      return;
    }

    setSavingBatch(true);
    try {
      await batchCreateLabResults({
        test_date: testDate,
        source: 'manual',
        pdf_filename: null,
        items,
      });
      setMessage({ type: 'success', text: `Saved ${items.length} blood test result${items.length > 1 ? 's' : ''}.` });
      setManualValues(CLINICAL_BIOMARKERS.reduce((acc, b) => ({ ...acc, [b.name]: '' }), {}));
      await loadRecords();
    } catch (err) {
      setMessage({ type: 'error', text: err.response?.data?.detail || 'Failed to save blood test results.' });
    } finally {
      setSavingBatch(false);
    }
  }

  async function processPdfFile(file) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setMessage({ type: 'error', text: 'Please upload a valid .pdf lab report.' });
      return;
    }
    setParsingPdf(true);
    setMessage({ type: '', text: '' });
    try {
      const data = await parseLabReportPdf(file);
      setPdfFilename(data.pdf_filename || file.name);
      const rows = (data.extracted_results || []).map((r, idx) => ({
        id: `ext-${idx}-${Date.now()}`,
        test_name: r.test_name || '',
        result_value: r.result_value != null ? String(r.result_value) : '',
        unit: r.unit || '',
        reference_range: r.reference_range || '',
      }));
      setExtractedRows(rows);
      if (rows.length === 0) {
        setMessage({ type: 'error', text: 'No biomarkers automatically detected in this PDF. Please enter values manually on the right.' });
      } else {
        setMessage({ type: 'success', text: `Extracted ${rows.length} biomarkers from ${file.name}. Review and save below.` });
      }
    } catch (err) {
      setMessage({ type: 'error', text: err.response?.data?.detail || 'Failed to parse PDF report.' });
    } finally {
      setParsingPdf(false);
    }
  }

  async function handleSaveExtracted() {
    const items = extractedRows
      .filter((r) => r.test_name && r.result_value !== '')
      .map((r) => ({
        test_name: r.test_name,
        result_value: parseFloat(r.result_value),
        unit: r.unit || 'unit',
        reference_range: r.reference_range || null,
        notes: null,
      }));
    if (items.length === 0) return;

    setSavingBatch(true);
    try {
      await batchCreateLabResults({
        test_date: testDate,
        source: 'pdf',
        pdf_filename: pdfFilename || null,
        items,
      });
      setPdfFilename('');
      setExtractedRows([]);
      setMessage({ type: 'success', text: `Saved ${items.length} extracted blood test results.` });
      await loadRecords();
    } catch (err) {
      setMessage({ type: 'error', text: err.response?.data?.detail || 'Failed to save extracted results.' });
    } finally {
      setSavingBatch(false);
    }
  }

  function openEditModal(rec) {
    setEditError('');
    setEditingRecord({
      id: rec.id,
      test_name: rec.test_name,
      result_value: String(rec.result_value ?? ''),
      unit: rec.unit || '',
      test_date: rec.test_date || todayStr,
      reference_range: rec.reference_range || '',
      notes: rec.notes || '',
    });
  }

  async function handleSaveEdit(e) {
    e.preventDefault();
    if (!editingRecord) return;
    setEditError('');

    const numVal = parseFloat(editingRecord.result_value);
    if (Number.isNaN(numVal) || numVal < 0) {
      setEditError('Please enter a valid non-negative numeric value.');
      return;
    }
    if (!editingRecord.unit.trim()) {
      setEditError('Unit is required.');
      return;
    }
    if (!editingRecord.test_date || editingRecord.test_date > todayStr) {
      setEditError('Please select a valid test date (not in the future).');
      return;
    }

    setSavingEdit(true);
    try {
      await updateLabResult(editingRecord.id, {
        result_value: numVal,
        unit: editingRecord.unit.trim(),
        test_date: editingRecord.test_date,
        reference_range: editingRecord.reference_range.trim() || null,
        notes: editingRecord.notes.trim() || null,
      });
      const updatedName = editingRecord.test_name;
      setEditingRecord(null);
      setMessage({ type: 'success', text: `Updated ${updatedName} record.` });
      await loadRecords();
    } catch (err) {
      setEditError(err.response?.data?.detail || 'Failed to update blood test record.');
    } finally {
      setSavingEdit(false);
    }
  }

  async function handleDelete(id) {
    try {
      await deleteLabResult(id);
      setMessage({ type: 'success', text: 'Blood test record deleted.' });
      await loadRecords();
    } catch (err) {
      setMessage({ type: 'error', text: err.response?.data?.detail || 'Failed to delete blood test record.' });
    }
  }

  return (
    <div className="page-container fade-in">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Blood Tests</h1>
          <p className="page-subtitle">
            Add your lab results to improve the accuracy of deficiency assessment.
          </p>
        </div>

        <div className="fd-date-wrap">
          <span className="fd-date-tag">Test Date</span>
          <input
            type="date"
            value={testDate}
            max={todayStr}
            onChange={(e) => setTestDate(e.target.value)}
            className="fd-date-input"
            aria-label="Blood test date"
          />
        </div>
      </div>

      {message.text && (
        <div className={`hp-alert hp-alert--${message.type}`}>{message.text}</div>
      )}

      {/* ── 2-Column Showcase Layout ── */}
      <div className="bt-grid">
        {/* Left: Upload Test Report Dropzone */}
        <div className="nw-card bt-card">
          <div
            className={`bt-dropzone ${dragActive ? 'bt-dropzone--active' : ''}`}
            onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              const f = e.dataTransfer.files?.[0];
              if (f) processPdfFile(f);
            }}
            onClick={() => fileInputRef.current?.click()}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf"
              hidden
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) processPdfFile(f);
              }}
            />
            <div className="bt-upload-icon">
              <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                <polyline points="17 8 12 3 7 8" />
                <line x1="12" y1="3" x2="12" y2="15" />
              </svg>
            </div>
            <h3>Upload Test Report</h3>
            <p className="bt-drop-sub">(PDF lab report)</p>
            <p className="bt-drop-hint">Drag &amp; drop or click to browse (Max 10 MB)</p>
            <button
              type="button"
              className="btn btn-primary"
              disabled={parsingPdf}
              onClick={(e) => {
                e.stopPropagation();
                fileInputRef.current?.click();
              }}
            >
              {parsingPdf ? 'Parsing PDF…' : 'Upload File'}
            </button>
          </div>

          {extractedRows.length > 0 && (
            <div className="bt-extracted-box fade-in">
              <div className="bt-extracted-head">
                <strong>Extracted from {pdfFilename}</strong>
                <button type="button" className="btn btn-primary" style={{ padding: '0.38rem 0.9rem', fontSize: '0.82rem' }} onClick={handleSaveExtracted} disabled={savingBatch}>
                  {savingBatch ? 'Saving…' : 'Save Extracted'}
                </button>
              </div>
              {extractedRows.map((row) => (
                <div key={row.id} className="bt-extracted-row">
                  <span>{row.test_name}</span>
                  <strong>{row.result_value} {row.unit}</strong>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right: Or Enter Test Values */}
        <form className="nw-card bt-card" onSubmit={handleSaveManual}>
          <h2 className="bt-manual-title">
            Or Enter Test Values
            <InfoTooltip
              title="Clinical reference ranges"
              text="Enter lab values from your blood report. Typical reference ranges are shown next to each biomarker and used to flag Low/Normal/High status and sharpen AI confidence."
            />
          </h2>

          <div className="bt-inputs-list">
            {CLINICAL_BIOMARKERS.map((bio) => (
              <div key={bio.name} className="bt-input-row">
                <label htmlFor={`bt-${bio.name}`}>
                  {bio.displayLabel}
                  <InfoTooltip
                    title={`${bio.displayLabel} reference range`}
                    text={`Standard adult reference range: ${bio.ref} ${bio.unit}. Ranges may vary slightly by lab and biological sex.`}
                  />
                </label>
                <div className="bt-val-wrap">
                  <input
                    id={`bt-${bio.name}`}
                    type="number"
                    step="any"
                    min="0"
                    placeholder={bio.placeholder}
                    value={manualValues[bio.name]}
                    onChange={(e) =>
                      setManualValues((prev) => ({ ...prev, [bio.name]: e.target.value }))
                    }
                    className="hp-input"
                  />
                  <span className="bt-unit-badge">{bio.unit}</span>
                </div>
              </div>
            ))}
          </div>

          <div className="bt-manual-footer">
            <button type="submit" className="btn btn-primary bt-save-btn" disabled={savingBatch} id="save-blood-tests-btn">
              {savingBatch ? 'Saving…' : 'Save Results'}
            </button>
          </div>
        </form>
      </div>

      {/* Saved Lab Records */}
      <div className="nw-card bt-history-card">
        <h3 style={{ marginBottom: '0.9rem' }}>Saved Lab Records</h3>
        {loading ? (
          <div className="widget-loading-inner"><div className="widget-spinner" /><span>Loading lab records…</span></div>
        ) : records.length === 0 ? (
          <p className="widget-empty-text">No blood test results recorded yet.</p>
        ) : (
          <div className="bt-records-table-wrap">
            <table className="bt-records-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Biomarker</th>
                  <th>Value</th>
                  <th>Reference</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {records.map((rec) => {
                  const status = getRangeStatus(rec.result_value, rec.reference_range);
                  return (
                    <tr key={rec.id}>
                      <td>{rec.test_date}</td>
                      <td><strong>{rec.test_name}</strong></td>
                      <td>{rec.result_value} {rec.unit}</td>
                      <td style={{ color: 'var(--text-muted)' }}>{rec.reference_range || '—'}</td>
                      <td>
                        {status ? (
                          <span className={`status-pill pill-${status.tone}`}>{status.label}</span>
                        ) : '—'}
                      </td>
                      <td style={{ textAlign: 'right' }}>
                        <div className="bt-row-actions">
                          <button
                            type="button"
                            className="btn btn-ghost bt-action-btn"
                            onClick={() => openEditModal(rec)}
                            aria-label={`Edit ${rec.test_name}`}
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            className="btn btn-ghost bt-action-btn bt-action-btn--delete"
                            onClick={() => handleDelete(rec.id)}
                            aria-label={`Delete ${rec.test_name}`}
                          >
                            Delete
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Edit Lab Record Modal */}
      {editingRecord && (
        <div
          className="bt-modal-overlay"
          role="dialog"
          aria-modal="true"
          aria-labelledby="bt-edit-modal-title"
          onClick={() => !savingEdit && setEditingRecord(null)}
        >
          <form
            className="bt-modal-card fade-in"
            onClick={(e) => e.stopPropagation()}
            onSubmit={handleSaveEdit}
          >
            <div className="bt-modal-header">
              <h3 id="bt-edit-modal-title">Edit {editingRecord.test_name}</h3>
              <button
                type="button"
                className="bt-modal-close"
                onClick={() => setEditingRecord(null)}
                disabled={savingEdit}
                aria-label="Close edit modal"
              >
                ×
              </button>
            </div>

            {editError && <div className="hp-alert hp-alert--error">{editError}</div>}

            <div className="bt-modal-grid">
              <div className="bt-modal-field">
                <label htmlFor="bt-edit-value">Result Value</label>
                <input
                  id="bt-edit-value"
                  type="number"
                  step="any"
                  min="0"
                  required
                  className="hp-input"
                  value={editingRecord.result_value}
                  onChange={(e) =>
                    setEditingRecord((prev) => ({ ...prev, result_value: e.target.value }))
                  }
                />
              </div>

              <div className="bt-modal-field">
                <label htmlFor="bt-edit-unit">Unit</label>
                <input
                  id="bt-edit-unit"
                  type="text"
                  required
                  className="hp-input"
                  value={editingRecord.unit}
                  onChange={(e) =>
                    setEditingRecord((prev) => ({ ...prev, unit: e.target.value }))
                  }
                />
              </div>
            </div>

            <div className="bt-modal-grid">
              <div className="bt-modal-field">
                <label htmlFor="bt-edit-date">Test Date</label>
                <input
                  id="bt-edit-date"
                  type="date"
                  max={todayStr}
                  required
                  className="hp-input"
                  value={editingRecord.test_date}
                  onChange={(e) =>
                    setEditingRecord((prev) => ({ ...prev, test_date: e.target.value }))
                  }
                />
              </div>

              <div className="bt-modal-field">
                <label htmlFor="bt-edit-ref">Reference Range</label>
                <input
                  id="bt-edit-ref"
                  type="text"
                  placeholder="e.g. 30 - 100"
                  className="hp-input"
                  value={editingRecord.reference_range}
                  onChange={(e) =>
                    setEditingRecord((prev) => ({ ...prev, reference_range: e.target.value }))
                  }
                />
              </div>
            </div>

            <div className="bt-modal-field">
              <label htmlFor="bt-edit-notes">Notes (Optional)</label>
              <input
                id="bt-edit-notes"
                type="text"
                placeholder="Lab or fasting notes"
                className="hp-input"
                value={editingRecord.notes}
                onChange={(e) =>
                  setEditingRecord((prev) => ({ ...prev, notes: e.target.value }))
                }
              />
            </div>

            <div className="bt-modal-footer">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setEditingRecord(null)}
                disabled={savingEdit}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={savingEdit}
                id="bt-save-edit-btn"
              >
                {savingEdit ? 'Saving…' : 'Save Changes'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
