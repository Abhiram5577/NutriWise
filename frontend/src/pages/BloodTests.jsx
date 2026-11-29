import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  getLabResults,
  batchCreateLabResults,
  parseLabReportPdf,
  updateLabResult,
  deleteLabResult,
} from '../api/labResults';
import { useAuth } from '../context/AuthContext';
import './BloodTests.css';

export const CLINICAL_BIOMARKERS = [
  { name: 'Hemoglobin', unit: 'g/dL', ref: '12.1 - 17.2', desc: 'Oxygen-carrying protein in red blood cells' },
  { name: 'Ferritin', unit: 'ng/mL', ref: '15 - 150', desc: 'Body iron stores & anemia indicator' },
  { name: 'Iron', unit: 'µg/dL', ref: '60 - 170', desc: 'Serum iron concentration' },
  { name: 'Vitamin B12', unit: 'pg/mL', ref: '200 - 900', desc: 'Nerve function & red blood cell formation' },
  { name: 'Vitamin D', unit: 'ng/mL', ref: '30 - 100', desc: 'Bone density & immune regulation' },
  { name: 'Calcium', unit: 'mg/dL', ref: '8.5 - 10.2', desc: 'Bone health & neuromuscular signaling' },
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
  if (value < low) return { label: 'Low', tone: 'low' };
  if (value > high) return { label: 'High', tone: 'high' };
  return { label: 'Normal', tone: 'normal' };
}

export default function BloodTests() {
  const { user } = useAuth();
  const todayStr = useMemo(() => toLocalISODate(new Date()), []);
  const minDateStr = useMemo(() => {
    if (!user?.created_at) return todayStr;
    const parsed = new Date(user.created_at);
    if (Number.isNaN(parsed.getTime())) return todayStr;
    const createdStr = toLocalISODate(parsed);
    return createdStr > todayStr ? todayStr : createdStr;
  }, [user?.created_at, todayStr]);

  const fileInputRef = useRef(null);
  const dateInputRef = useRef(null);

  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState({ type: '', text: '' });

  // Input Card state
  const [activeTab, setActiveTab] = useState('manual'); // 'manual' | 'pdf'
  const [testDate, setTestDate] = useState(todayStr);

  // Manual Entry rows (values only; units are fixed clinical standards)
  const [manualValues, setManualValues] = useState(() =>
    CLINICAL_BIOMARKERS.reduce((acc, b) => {
      acc[b.name] = '';
      return acc;
    }, {})
  );
  const [customManualRows, setCustomManualRows] = useState([]);
  const [savingBatch, setSavingBatch] = useState(false);

  // PDF Upload + Verification state
  const [parsingPdf, setParsingPdf] = useState(false);
  const [pdfFilename, setPdfFilename] = useState('');
  const [extractedRows, setExtractedRows] = useState([]);
  const [dragActive, setDragActive] = useState(false);

  // Edit / Delete Modal state for Previous Records
  const [editEntry, setEditEntry] = useState(null);
  const [editForm, setEditForm] = useState({
    test_name: '',
    result_value: '',
    unit: '',
    reference_range: '',
    test_date: todayStr,
    notes: '',
  });
  const [updating, setUpdating] = useState(false);
  const [deleteId, setDeleteId] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadRecords = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getLabResults();
      setRecords(data);
    } catch {
      setMessage({ type: 'error', text: 'Failed to load blood test records.' });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRecords();
  }, [loadRecords]);

  // Auto-dismiss green success banners after 3.5 seconds
  useEffect(() => {
    if (message.type !== 'success' || !message.text) return undefined;
    const timer = setTimeout(() => {
      setMessage({ type: '', text: '' });
    }, 3500);
    return () => clearTimeout(timer);
  }, [message]);

  // Group records by test_date, newest first
  const groupedRecords = useMemo(() => {
    const groups = new Map();
    records.forEach((rec) => {
      if (!groups.has(rec.test_date)) {
        groups.set(rec.test_date, []);
      }
      groups.get(rec.test_date).push(rec);
    });
    return Array.from(groups.entries()).sort((a, b) => (a[0] < b[0] ? 1 : -1));
  }, [records]);

  function formatDisplayDate(dateStr) {
    if (!dateStr) return '';
    const [y, m, d] = dateStr.split('-').map(Number);
    const dt = new Date(y, m - 1, d);
    return dt.toLocaleDateString('en-GB', {
      weekday: 'short',
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  }

  function formatRecordDate(dateStr) {
    const [y, m, d] = dateStr.split('-').map(Number);
    const dt = new Date(y, m - 1, d);
    return dt.toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  }

  function clampDate(nextDate) {
    if (!nextDate) return todayStr;
    if (nextDate < minDateStr) return minDateStr;
    if (nextDate > todayStr) return todayStr;
    return nextDate;
  }

  function handleAddCustomManualRow() {
    setCustomManualRows((prev) => [
      ...prev,
      { id: `custom-${Date.now()}-${Math.random()}`, test_name: '', result_value: '', unit: '', reference_range: '' },
    ]);
  }

  function handleCustomManualChange(id, field, val) {
    setCustomManualRows((prev) =>
      prev.map((r) => (r.id === id ? { ...r, [field]: val } : r))
    );
  }

  function handleRemoveCustomManualRow(id) {
    setCustomManualRows((prev) => prev.filter((r) => r.id !== id));
  }

  async function handleSaveManual(e) {
    e.preventDefault();
    setMessage({ type: '', text: '' });

    if (!testDate || testDate < minDateStr || testDate > todayStr) {
      setMessage({ type: 'error', text: `Test date must be between ${minDateStr} and ${todayStr}.` });
      return;
    }

    const items = [];
    for (const bio of CLINICAL_BIOMARKERS) {
      const rawVal = (manualValues[bio.name] || '').toString().trim();
      if (!rawVal) continue;
      const numVal = parseFloat(rawVal);
      if (Number.isNaN(numVal) || numVal < 0) {
        setMessage({ type: 'error', text: `Please enter a valid positive number for ${bio.name}.` });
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

    for (const custom of customManualRows) {
      const cName = custom.test_name.trim();
      const cValRaw = custom.result_value.toString().trim();
      const cUnit = custom.unit.trim();
      if (!cName && !cValRaw && !cUnit) continue;
      if (!cName || !cValRaw || !cUnit) {
        setMessage({ type: 'error', text: 'Custom blood tests require test name, numeric value, and unit.' });
        return;
      }
      const cNum = parseFloat(cValRaw);
      if (Number.isNaN(cNum) || cNum < 0) {
        setMessage({ type: 'error', text: `Please enter a valid positive number for ${cName}.` });
        return;
      }
      items.push({
        test_name: cName,
        result_value: cNum,
        unit: cUnit,
        reference_range: custom.reference_range.trim() || null,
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
      setMessage({
        type: 'success',
        text: `Saved ${items.length} blood test result${items.length > 1 ? 's' : ''} for ${formatRecordDate(testDate)}.`,
      });
      setManualValues(
        CLINICAL_BIOMARKERS.reduce((acc, b) => {
          acc[b.name] = '';
          return acc;
        }, {})
      );
      setCustomManualRows([]);
      await loadRecords();
    } catch (err) {
      const detail = err.response?.data?.detail;
      setMessage({ type: 'error', text: typeof detail === 'string' ? detail : 'Failed to save blood test results.' });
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
        result_value: r.result_value !== undefined && r.result_value !== null ? String(r.result_value) : '',
        unit: r.unit || '',
        reference_range: r.reference_range || '',
        isCustom: false,
      }));
      setExtractedRows(rows);
      if (data.is_scanned && data.warning) {
        setMessage({ type: 'error', text: data.warning });
      } else if (rows.length === 0) {
        setMessage({
          type: 'error',
          text: 'No supported biomarkers were automatically detected in this PDF. You can add custom rows below or switch to Manual Entry.',
        });
      } else {
        setMessage({
          type: 'success',
          text: `Extracted ${rows.length} biomarker${rows.length > 1 ? 's' : ''} from ${file.name}. Verify values before saving.`,
        });
      }
    } catch (err) {
      const detail = err.response?.data?.detail;
      setMessage({ type: 'error', text: typeof detail === 'string' ? detail : 'Failed to parse PDF report.' });
    } finally {
      setParsingPdf(false);
    }
  }

  function handleRemovePdf() {
    setPdfFilename('');
    setExtractedRows([]);
    setMessage({ type: '', text: '' });
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  }

  function handleExtractedFieldChange(id, field, val) {
    setExtractedRows((prev) =>
      prev.map((row) => (row.id === id ? { ...row, [field]: val } : row))
    );
  }

  function handleAddCustomPdfRow() {
    setExtractedRows((prev) => [
      ...prev,
      {
        id: `ext-custom-${Date.now()}-${Math.random()}`,
        test_name: '',
        result_value: '',
        unit: '',
        reference_range: '',
        isCustom: true,
      },
    ]);
  }

  function handleRemoveExtractedRow(id) {
    setExtractedRows((prev) => prev.filter((row) => row.id !== id));
  }

  async function handleSavePdfResults(e) {
    e.preventDefault();
    setMessage({ type: '', text: '' });

    if (!testDate || testDate < minDateStr || testDate > todayStr) {
      setMessage({ type: 'error', text: `Test date must be between ${minDateStr} and ${todayStr}.` });
      return;
    }

    const validItems = [];
    for (const row of extractedRows) {
      if (!row.result_value.toString().trim()) continue;
      const numVal = parseFloat(row.result_value);
      if (Number.isNaN(numVal) || numVal < 0) {
        setMessage({ type: 'error', text: `Invalid numeric value for ${row.test_name}.` });
        return;
      }
      validItems.push({
        test_name: row.test_name,
        result_value: numVal,
        unit: row.unit,
        reference_range: row.reference_range || null,
        notes: null,
      });
    }

    if (validItems.length === 0) {
      setMessage({ type: 'error', text: 'Verify at least one valid biomarker row before saving.' });
      return;
    }

    setSavingBatch(true);
    try {
      await batchCreateLabResults({
        test_date: testDate,
        source: 'pdf',
        pdf_filename: pdfFilename || 'uploaded-report.pdf',
        items: validItems,
      });
      setMessage({
        type: 'success',
        text: `Saved ${validItems.length} verified PDF biomarker${validItems.length > 1 ? 's' : ''} for ${formatRecordDate(testDate)}.`,
      });
      handleRemovePdf();
      await loadRecords();
    } catch (err) {
      const detail = err.response?.data?.detail;
      setMessage({ type: 'error', text: typeof detail === 'string' ? detail : 'Failed to save PDF results.' });
    } finally {
      setSavingBatch(false);
    }
  }

  function openEditModal(entry) {
    setEditEntry(entry);
    setEditForm({
      test_name: entry.test_name,
      result_value: String(entry.result_value ?? ''),
      unit: entry.unit,
      reference_range: entry.reference_range || '',
      test_date: entry.test_date,
      notes: entry.notes || '',
    });
  }

  async function handleUpdateSubmit(e) {
    e.preventDefault();
    if (!editEntry) return;
    const numVal = parseFloat(editForm.result_value);
    if (Number.isNaN(numVal) || numVal < 0) {
      setMessage({ type: 'error', text: 'Please enter a valid positive number.' });
      return;
    }
    const clampedDate = clampDate(editForm.test_date);

    setUpdating(true);
    try {
      await updateLabResult(editEntry.id, {
        result_value: numVal,
        test_date: clampedDate,
        notes: editForm.notes.trim() || null,
      });
      setMessage({ type: 'success', text: `Updated ${editForm.test_name}.` });
      setEditEntry(null);
      await loadRecords();
    } catch (err) {
      const detail = err.response?.data?.detail;
      setMessage({ type: 'error', text: typeof detail === 'string' ? detail : 'Failed to update record.' });
    } finally {
      setUpdating(false);
    }
  }

  async function confirmDelete() {
    if (!deleteId) return;
    const targetId = deleteId;
    setDeleting(true);
    try {
      await deleteLabResult(targetId);
      setRecords((prev) => prev.filter((r) => r.id !== targetId));
      setMessage({ type: 'success', text: 'Blood test record deleted.' });
      setDeleteId(null);
      await loadRecords();
    } catch (err) {
      const detail = err.response?.data?.detail;
      setDeleteId(null);
      setMessage({ type: 'error', text: typeof detail === 'string' ? detail : 'Failed to delete record.' });
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="page-container bt-page">
      {/* Header */}
      <div className="page-header fade-in">
        <div className="eyebrow-label">Biomarkers &amp; Clinical Labs</div>
        <h1>Blood Tests</h1>
        <p className="bt-subtitle">
          Log lab biomarkers manually or upload a PDF lab report to verify and save your results.
        </p>
      </div>

      {message.text && (
        <div className={`bt-message bt-message--${message.type} fade-in`}>
          <span>{message.type === 'success' ? '✓' : '!'}</span>
          <span>{message.text}</span>
          <button type="button" className="bt-message-close" onClick={() => setMessage({ type: '', text: '' })}>✕</button>
        </div>
      )}

      {/* Two-Column Workspace */}
      <div className="bt-workspace">
        {/* Left Column: Input Card */}
        <section className="glass-card bt-card fade-in">
          <div className="bt-card-top">
            <div>
              <h2 className="bt-card-title">Log Blood Test Results</h2>
              <p className="bt-card-desc">Choose manual entry or upload a PDF report for automatic extraction.</p>
            </div>

            {/* Anchored Date Picker matching Food Diary & Symptoms */}
            <div className="bt-date-field">
              <span className="bt-date-label">Blood Test Date</span>
              <div className="bt-date-wrap">
                <button
                  type="button"
                  className="bt-date-pill"
                  onClick={() => {
                    if (dateInputRef.current?.showPicker) {
                      dateInputRef.current.showPicker();
                    } else {
                      dateInputRef.current?.click();
                    }
                  }}
                  aria-label="Select blood test date"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
                    <line x1="16" y1="2" x2="16" y2="6" />
                    <line x1="8" y1="2" x2="8" y2="6" />
                    <line x1="3" y1="10" x2="21" y2="10" />
                  </svg>
                  <span>{formatDisplayDate(testDate)}</span>
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <polyline points="6 9 12 15 18 9" />
                  </svg>
                </button>
                <input
                  ref={dateInputRef}
                  id="bt-test-date"
                  type="date"
                  className="bt-date-input-anchor"
                  value={testDate}
                  min={minDateStr}
                  max={todayStr}
                  onChange={(e) => setTestDate(clampDate(e.target.value))}
                  tabIndex={-1}
                  aria-hidden="true"
                />
              </div>
            </div>
          </div>

          {/* Mode Tabs */}
          <div className="bt-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'manual'}
              className={`bt-tab ${activeTab === 'manual' ? 'bt-tab--active' : ''}`}
              onClick={() => setActiveTab('manual')}
            >
              Manual Entry
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'pdf'}
              className={`bt-tab ${activeTab === 'pdf' ? 'bt-tab--active' : ''}`}
              onClick={() => setActiveTab('pdf')}
            >
              Upload Blood Test Report (PDF)
            </button>
          </div>

          {/* Tab 1: Manual Entry (Units strictly locked as read-only clinical pills) */}
          {activeTab === 'manual' && (
            <form onSubmit={handleSaveManual} className="bt-manual-form">
              <div className="bt-bio-list">
                {CLINICAL_BIOMARKERS.map((bio) => (
                  <div key={bio.name} className="bt-bio-row">
                    <div className="bt-bio-info">
                      <span className="bt-bio-name">{bio.name}</span>
                      <span className="bt-bio-ref">Ref: {bio.ref} {bio.unit}</span>
                    </div>
                    <div className="bt-bio-inputs">
                      <input
                        type="number"
                        step="any"
                        min="0"
                        placeholder="Value"
                        aria-label={`${bio.name} value`}
                        value={manualValues[bio.name] || ''}
                        onChange={(e) =>
                          setManualValues((prev) => ({ ...prev, [bio.name]: e.target.value }))
                        }
                      />
                      <span className="bt-unit-pill">{bio.unit}</span>
                    </div>
                  </div>
                ))}
              </div>

              {customManualRows.length > 0 && (
                <div className="bt-custom-rows">
                  {customManualRows.map((cRow) => (
                    <div key={cRow.id} className="bt-custom-row">
                      <input
                        type="text"
                        placeholder="Test name (e.g. Folate)"
                        value={cRow.test_name}
                        onChange={(e) => handleCustomManualChange(cRow.id, 'test_name', e.target.value)}
                      />
                      <input
                        type="number"
                        step="any"
                        min="0"
                        placeholder="Value"
                        value={cRow.result_value}
                        onChange={(e) => handleCustomManualChange(cRow.id, 'result_value', e.target.value)}
                      />
                      <input
                        type="text"
                        placeholder="Unit (e.g. ng/mL)"
                        value={cRow.unit}
                        onChange={(e) => handleCustomManualChange(cRow.id, 'unit', e.target.value)}
                      />
                      <input
                        type="text"
                        placeholder="Ref range (optional)"
                        value={cRow.reference_range}
                        onChange={(e) => handleCustomManualChange(cRow.id, 'reference_range', e.target.value)}
                      />
                      <button
                        type="button"
                        className="bt-remove-row-btn"
                        onClick={() => handleRemoveCustomManualRow(cRow.id)}
                        aria-label="Remove custom blood test"
                        title="Remove"
                      >
                        ✕
                      </button>
                    </div>
                  ))}
                </div>
              )}

              <div className="bt-form-footer">
                <button
                  type="button"
                  className="btn btn-secondary bt-add-custom-btn"
                  onClick={handleAddCustomManualRow}
                >
                  + Add Custom Blood Test
                </button>
                <button type="submit" className="btn btn-primary bt-save-btn" disabled={savingBatch}>
                  {savingBatch ? 'Saving…' : 'Save Blood Test Results'}
                </button>
              </div>
            </form>
          )}

          {/* Tab 2: Upload PDF */}
          {activeTab === 'pdf' && (
            <div className="bt-pdf-panel">
              {!pdfFilename ? (
                <div
                  className={`bt-dropzone ${dragActive ? 'bt-dropzone--active' : ''}`}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragActive(true);
                  }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragActive(false);
                    const droppedFile = e.dataTransfer.files?.[0];
                    processPdfFile(droppedFile);
                  }}
                  onClick={() => fileInputRef.current?.click()}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click();
                  }}
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".pdf,application/pdf"
                    style={{ display: 'none' }}
                    onChange={(e) => processPdfFile(e.target.files?.[0])}
                  />
                  <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                    <polyline points="14 2 14 8 20 8" />
                    <line x1="12" y1="18" x2="12" y2="12" />
                    <polyline points="9 15 12 12 15 15" />
                  </svg>
                  <div className="bt-dropzone-text">
                    {parsingPdf
                      ? 'Extracting biomarkers from PDF…'
                      : 'Click to upload or drag & drop a PDF lab report'}
                  </div>
                  <span className="bt-dropzone-sub">
                    Detects Hemoglobin, Ferritin, Iron, Vitamin B12, Vitamin D, and Calcium
                  </span>
                </div>
              ) : (
                <div className="bt-uploaded-bar">
                  <div className="bt-uploaded-file-info">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                      <polyline points="14 2 14 8 20 8" />
                    </svg>
                    <span className="bt-uploaded-filename">{pdfFilename}</span>
                  </div>
                  <button
                    type="button"
                    className="bt-remove-pdf-icon-btn"
                    onClick={handleRemovePdf}
                    id="bt-remove-pdf-btn"
                    aria-label="Remove uploaded PDF"
                    title="Remove PDF"
                  >
                    ✕
                  </button>
                </div>
              )}

              {pdfFilename && (
                <form onSubmit={handleSavePdfResults} className="bt-verify-section">
                  <div className="bt-verify-header">
                    <h3>Verify Extracted Values</h3>
                    <button type="button" className="btn btn-secondary bt-add-custom-btn" onClick={handleAddCustomPdfRow}>
                      + Add Custom Blood Test
                    </button>
                  </div>

                  {extractedRows.length > 0 && (
                    <div className="bt-verify-table-wrap">
                      <table className="bt-verify-table">
                        <thead>
                          <tr>
                            <th>Biomarker</th>
                            <th>Value</th>
                            <th>Unit</th>
                            <th>Ref Range</th>
                            <th aria-label="Remove" />
                          </tr>
                        </thead>
                        <tbody>
                          {extractedRows.map((row) => (
                            <tr key={row.id}>
                              <td className="bt-ro-cell">
                                {row.isCustom ? (
                                  <input
                                    type="text"
                                    placeholder="Test name"
                                    value={row.test_name}
                                    onChange={(e) => handleExtractedFieldChange(row.id, 'test_name', e.target.value)}
                                  />
                                ) : (
                                  row.test_name
                                )}
                              </td>
                              <td>
                                <input
                                  type="number"
                                  step="any"
                                  min="0"
                                  placeholder="Value"
                                  value={row.result_value}
                                  aria-label={`${row.test_name || 'Custom'} extracted value`}
                                  onChange={(e) => handleExtractedFieldChange(row.id, 'result_value', e.target.value)}
                                />
                              </td>
                              <td className="bt-ro-cell">
                                {row.isCustom ? (
                                  <input
                                    type="text"
                                    placeholder="Unit"
                                    value={row.unit}
                                    onChange={(e) => handleExtractedFieldChange(row.id, 'unit', e.target.value)}
                                  />
                                ) : (
                                  <span className="bt-unit-pill bt-unit-pill--sm">{row.unit}</span>
                                )}
                              </td>
                              <td className="bt-ro-cell bt-ro-ref">
                                {row.isCustom ? (
                                  <input
                                    type="text"
                                    placeholder="Optional"
                                    value={row.reference_range}
                                    onChange={(e) => handleExtractedFieldChange(row.id, 'reference_range', e.target.value)}
                                  />
                                ) : (
                                  row.reference_range || '—'
                                )}
                              </td>
                              <td>
                                <button
                                  type="button"
                                  className="bt-remove-row-btn"
                                  onClick={() => handleRemoveExtractedRow(row.id)}
                                  aria-label={`Remove ${row.test_name || 'row'}`}
                                >
                                  ×
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {extractedRows.length > 0 && (
                    <div className="bt-form-footer bt-form-footer--end">
                      <button type="submit" className="btn btn-primary bt-save-btn" disabled={savingBatch}>
                        {savingBatch ? 'Saving…' : 'Save Blood Test Results'}
                      </button>
                    </div>
                  )}
                </form>
              )}
            </div>
          )}
        </section>

        {/* Right Column: Previous Blood Test Records */}
        <section className="glass-card bt-card fade-in fade-in-delay-1">
          <div className="bt-records-header">
            <h2 className="bt-card-title" style={{ marginBottom: 0 }}>Previous Blood Test Records</h2>
            <span className="bt-count-badge">{records.length} logged</span>
          </div>

          {loading ? (
            <div style={{ textAlign: 'center', padding: 'var(--space-xl)' }}>
              <div className="bt-loading-spinner" />
            </div>
          ) : groupedRecords.length === 0 ? (
            <div className="bt-empty-records">
              <p>No blood test records saved yet.</p>
              <span>Use Manual Entry or Upload PDF on the left to log your lab results.</span>
            </div>
          ) : (
            <div className="bt-records-groups">
              {groupedRecords.map(([dateStr, items]) => {
                const isPdfGroup = items.some((i) => i.source === 'pdf');
                const pdfName = items.find((i) => i.pdf_filename)?.pdf_filename;
                return (
                  <div key={dateStr} className="bt-record-group">
                    <div className="bt-record-group-header">
                      <span className="bt-record-date">{formatRecordDate(dateStr)}</span>
                      <span className={`bt-source-badge ${isPdfGroup ? 'bt-source-badge--pdf' : ''}`} title={pdfName || ''}>
                        {isPdfGroup ? `PDF${pdfName ? ` · ${pdfName}` : ''}` : 'Manual'}
                      </span>
                    </div>

                    <div className="bt-record-items">
                      {items.map((item) => {
                        const status = getRangeStatus(item.result_value, item.reference_range);
                        return (
                          <div key={item.id} className="bt-record-row">
                            <div className="bt-record-main">
                              <span className="bt-record-name">{item.test_name}</span>
                              <span className="bt-record-val">
                                <strong>{item.result_value}</strong> {item.unit}
                              </span>
                              {item.reference_range && (
                                <span className="bt-record-ref">Ref: {item.reference_range}</span>
                              )}
                            </div>

                            <div className="bt-record-right">
                              {status && (
                                <span className={`bt-status-pill bt-status-pill--${status.tone}`}>
                                  {status.label}
                                </span>
                              )}
                              {item.test_date === todayStr && (
                                <>
                                  <button
                                    type="button"
                                    className="bt-icon-btn"
                                    onClick={() => openEditModal(item)}
                                    aria-label={`Edit ${item.test_name}`}
                                    title="Edit"
                                  >
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                      <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                                      <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
                                    </svg>
                                  </button>
                                  <button
                                    type="button"
                                    className="bt-icon-btn bt-icon-btn--danger"
                                    onClick={() => setDeleteId(item.id)}
                                    aria-label={`Delete ${item.test_name}`}
                                    title="Delete"
                                  >
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                      <polyline points="3 6 5 6 21 6" />
                                      <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                                    </svg>
                                  </button>
                                </>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>

      {/* Optional Submission / Disclaimer Note */}
      <div className="bt-optional-note fade-in">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="10" />
          <line x1="12" y1="16" x2="12" y2="12" />
          <line x1="12" y1="8" x2="12.01" y2="8" />
        </svg>
        <span>
          Blood test submission is optional. You can still receive deficiency risk assessments from your health profile,
          food diary, and symptoms. These assessments are not medical diagnoses.
        </span>
      </div>

      {/* Edit Modal (Biomarker, Unit & Ref Range locked as read-only) */}
      {editEntry && (
        <div className="bt-modal-overlay" onClick={() => setEditEntry(null)}>
          <div className="bt-modal glass-card fade-in" onClick={(e) => e.stopPropagation()}>
            <div className="bt-modal-header">
              <h2>Edit Lab Result</h2>
              <button type="button" className="bt-modal-close" onClick={() => setEditEntry(null)}>✕</button>
            </div>
            <form onSubmit={handleUpdateSubmit} className="bt-edit-form">
              <div className="bt-edit-readonly-box">
                <div className="bt-edit-ro-item">
                  <span className="bt-edit-ro-label">Biomarker</span>
                  <strong className="bt-edit-ro-val">{editForm.test_name}</strong>
                </div>
                <div className="bt-edit-ro-item">
                  <span className="bt-edit-ro-label">Unit</span>
                  <span className="bt-unit-pill bt-unit-pill--sm">{editForm.unit}</span>
                </div>
                <div className="bt-edit-ro-item">
                  <span className="bt-edit-ro-label">Ref Range</span>
                  <span className="bt-edit-ro-ref">{editForm.reference_range || '—'}</span>
                </div>
              </div>

              <div className="bt-edit-row">
                <div className="bt-edit-field">
                  <label htmlFor="bt-edit-val">Value ({editForm.unit}) *</label>
                  <input
                    id="bt-edit-val"
                    type="number"
                    step="any"
                    min="0"
                    value={editForm.result_value}
                    onChange={(e) => setEditForm((p) => ({ ...p, result_value: e.target.value }))}
                    required
                    autoFocus
                  />
                </div>
                <div className="bt-edit-field">
                  <label htmlFor="bt-edit-date">Test Date *</label>
                  <input
                    id="bt-edit-date"
                    type="date"
                    min={minDateStr}
                    max={todayStr}
                    value={editForm.test_date}
                    onChange={(e) => setEditForm((p) => ({ ...p, test_date: clampDate(e.target.value) }))}
                    required
                  />
                </div>
              </div>

              <div className="bt-edit-field">
                <label htmlFor="bt-edit-notes">Notes (Optional)</label>
                <input
                  id="bt-edit-notes"
                  type="text"
                  placeholder="Optional lab notes..."
                  value={editForm.notes}
                  onChange={(e) => setEditForm((p) => ({ ...p, notes: e.target.value }))}
                />
              </div>

              <div className="bt-modal-actions">
                <button type="button" className="btn btn-secondary" onClick={() => setEditEntry(null)}>Cancel</button>
                <button type="submit" className="btn btn-primary" disabled={updating}>
                  {updating ? 'Saving…' : 'Update Result'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Modal */}
      {deleteId && (
        <div className="bt-modal-overlay" onClick={() => setDeleteId(null)}>
          <div className="bt-modal glass-card fade-in" onClick={(e) => e.stopPropagation()} style={{ maxWidth: '400px' }}>
            <div className="bt-modal-header">
              <h2>Delete Lab Result</h2>
              <button type="button" className="bt-modal-close" onClick={() => setDeleteId(null)}>✕</button>
            </div>
            <p style={{ color: 'var(--text-secondary)', marginBottom: 'var(--space-lg)' }}>
              Are you sure you want to delete this blood test record?
            </p>
            <div className="bt-modal-actions">
              <button type="button" className="btn btn-secondary" onClick={() => setDeleteId(null)} disabled={deleting}>Cancel</button>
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
