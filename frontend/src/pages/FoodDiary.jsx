import { useState, useMemo, useRef, useEffect, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';
import {
  getFoodEntriesByDate,
  getDailyNutritionSummary,
  createFoodEntry,
  updateFoodEntry,
  deleteFoodEntry,
} from '../api/foodDiary';
import { searchNutrition } from '../api/nutrition';
import './FoodDiary.css';

const MEAL_TYPES = [
  { id: 'breakfast', label: 'Breakfast', emoji: '🥣' },
  { id: 'lunch', label: 'Lunch', emoji: '🥗' },
  { id: 'snack', label: 'Snack', emoji: '🍎' },
  { id: 'dinner', label: 'Dinner', emoji: '🍲' },
];

const UNIT_OPTIONS = ['g', 'serving'];

const DEFAULT_SUMMARY = {
  consumed: {
    calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0, fiber_g: 0,
    iron_mg: 0, calcium_mg: 0, vitamin_c_mg: 0, vitamin_d_mcg: 0, vitamin_b12_mcg: 0,
    folate_mcg: 0, magnesium_mg: 0, zinc_mg: 0, vitamin_a_mcg: 0, vitamin_b6_mg: 0,
  },
  targets: {
    calories: 2000, protein_g: 75, carbs_g: 240, fat_g: 60, fiber_g: 25,
    iron_mg: 18, calcium_mg: 1000, vitamin_c_mg: 75, vitamin_d_mcg: 15, vitamin_b12_mcg: 2.4,
    folate_mcg: 400, magnesium_mg: 320, zinc_mg: 8, vitamin_a_mcg: 700, vitamin_b6_mg: 1.3,
  },
  progress_pct: {
    calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0, fiber_g: 0,
    iron_mg: 0, calcium_mg: 0, vitamin_c_mg: 0, vitamin_d_mcg: 0, vitamin_b12_mcg: 0,
    folate_mcg: 0, magnesium_mg: 0, zinc_mg: 0, vitamin_a_mcg: 0, vitamin_b6_mg: 0,
  },
  active_health_goal: 'General Wellness',
};

const DETAILED_ROWS = [
  { key: 'fiber_g', label: 'Fiber', unit: 'g' },
  { key: 'iron_mg', label: 'Iron', unit: 'mg' },
  { key: 'calcium_mg', label: 'Calcium', unit: 'mg' },
  { key: 'vitamin_d_mcg', label: 'Vitamin D', unit: 'mcg' },
  { key: 'vitamin_b12_mcg', label: 'Vitamin B12', unit: 'mcg' },
  { key: 'folate_mcg', label: 'Folate', unit: 'mcg' },
  { key: 'magnesium_mg', label: 'Magnesium', unit: 'mg' },
  { key: 'zinc_mg', label: 'Zinc', unit: 'mg' },
  { key: 'vitamin_a_mcg', label: 'Vitamin A', unit: 'mcg' },
  { key: 'vitamin_c_mg', label: 'Vitamin C', unit: 'mg' },
  { key: 'vitamin_b6_mg', label: 'Vitamin B6', unit: 'mg' },
];

function toLocalISODate(dateObj) {
  const y = dateObj.getFullYear();
  const m = String(dateObj.getMonth() + 1).padStart(2, '0');
  const d = String(dateObj.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function convertToGrams(qty, unit, servingSizeG = 100) {
  if (unit === 'serving') return +(qty * (servingSizeG || 100)).toFixed(2);
  return +qty.toFixed(2);
}

function formatLoggedTime(isoStr) {
  if (!isoStr) return '';
  const dt = new Date(isoStr);
  if (Number.isNaN(dt.getTime())) return '';
  return dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

export default function FoodDiary() {
  const { user } = useAuth();
  const searchContainerRef = useRef(null);

  const todayStr = useMemo(() => toLocalISODate(new Date()), []);
  const minDateStr = useMemo(() => {
    if (!user?.created_at) return todayStr;
    const parsed = new Date(user.created_at);
    if (Number.isNaN(parsed.getTime())) return todayStr;
    const createdStr = toLocalISODate(parsed);
    return createdStr > todayStr ? todayStr : createdStr;
  }, [user?.created_at, todayStr]);

  const [selectedDate, setSelectedDate] = useState(todayStr);
  const [dayEntries, setDayEntries] = useState([]);
  const [summaryData, setSummaryData] = useState(DEFAULT_SUMMARY);
  const [loadingDay, setLoadingDay] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [showDetailed, setShowDetailed] = useState(false);
  const [openMenuId, setOpenMenuId] = useState(null);

  // Add/Edit Meal Modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [activeMeal, setActiveMeal] = useState('breakfast');
  const [manualMode, setManualMode] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [selectedFood, setSelectedFood] = useState(null);
  const [quantity, setQuantity] = useState(100);
  const [unit, setUnit] = useState('g');
  const [manualNutrients, setManualNutrients] = useState({
    calories: '',
    protein_g: '',
    carbs_g: '',
    fat_g: '',
  });
  const [editingId, setEditingId] = useState(null);

  const isToday = selectedDate === todayStr;

  const fetchDayData = useCallback(async (targetDate) => {
    setLoadingDay(true);
    setErrorMsg('');
    try {
      const [entriesRes, summaryRes] = await Promise.all([
        getFoodEntriesByDate(targetDate),
        getDailyNutritionSummary(targetDate),
      ]);
      setDayEntries(Array.isArray(entriesRes) ? entriesRes : []);
      setSummaryData(summaryRes || DEFAULT_SUMMARY);
    } catch (err) {
      setDayEntries([]);
      setSummaryData(DEFAULT_SUMMARY);
      const detail = err?.response?.data?.detail;
      if (detail) setErrorMsg(detail);
    } finally {
      setLoadingDay(false);
    }
  }, []);

  useEffect(() => {
    fetchDayData(selectedDate);
  }, [selectedDate, fetchDayData]);

  useEffect(() => {
    const trimmed = searchQuery.trim();
    if (manualMode || !dropdownOpen || !trimmed) {
      setSearchResults([]);
      setSearching(false);
      return;
    }
    let cancelled = false;
    setSearching(true);
    const timer = setTimeout(async () => {
      try {
        const res = await searchNutrition(trimmed, 10);
        if (!cancelled) setSearchResults(Array.isArray(res) ? res : []);
      } catch {
        if (!cancelled) setSearchResults([]);
      } finally {
        if (!cancelled) setSearching(false);
      }
    }, 300);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [searchQuery, dropdownOpen, manualMode]);

  function resetForm() {
    setEditingId(null);
    setSelectedFood(null);
    setManualMode(false);
    setSearchQuery('');
    setSearchResults([]);
    setQuantity(100);
    setUnit('g');
    setManualNutrients({ calories: '', protein_g: '', carbs_g: '', fat_g: '' });
    setDropdownOpen(false);
  }

  function openAddModal(mealId = 'breakfast') {
    resetForm();
    setActiveMeal(mealId);
    setModalOpen(true);
  }

  function handleDateChange(e) {
    const nextDate = e.target.value;
    if (!nextDate) return;
    if (nextDate < minDateStr) setSelectedDate(minDateStr);
    else if (nextDate > todayStr) setSelectedDate(todayStr);
    else setSelectedDate(nextDate);
    resetForm();
    setOpenMenuId(null);
  }

  function handleSelectFood(food) {
    setSelectedFood(food);
    setSearchQuery(food.food_name);
    setQuantity(food.default_serving_g || 100);
    setUnit('g');
    setDropdownOpen(false);
  }

  async function handleAddOrUpdateFood(e) {
    e.preventDefault();
    if (!isToday || submitting) return;
    const qtyNum = parseFloat(quantity);
    if (Number.isNaN(qtyNum) || qtyNum <= 0) return;

    let payload;
    if (manualMode) {
      const cleanName = searchQuery.trim();
      if (!cleanName) return;
      payload = {
        food_item_id: null,
        food_name: cleanName,
        food_source: 'manual',
        food_source_id: null,
        meal_type: activeMeal,
        quantity_g: qtyNum,
        serving_unit: unit,
        entry_date: selectedDate,
        calories: parseFloat(manualNutrients.calories || '0') || 0,
        protein_g: parseFloat(manualNutrients.protein_g || '0') || 0,
        carbs_g: parseFloat(manualNutrients.carbs_g || '0') || 0,
        fat_g: parseFloat(manualNutrients.fat_g || '0') || 0,
      };
    } else {
      if (!selectedFood) return;
      const servingG = selectedFood.serving_size_g ?? selectedFood.default_serving_g ?? 100;
      const quantityGrams = convertToGrams(qtyNum, unit, servingG);
      payload = {
        food_item_id: selectedFood.food_item_id || null,
        food_name: selectedFood.food_name,
        food_source: selectedFood.source || 'USDA',
        food_source_id: selectedFood.source_id || null,
        meal_type: activeMeal,
        quantity_g: quantityGrams,
        serving_unit: unit,
        entry_date: selectedDate,
      };
    }

    setSubmitting(true);
    setErrorMsg('');
    try {
      if (editingId) {
        await updateFoodEntry(editingId, payload);
      } else {
        await createFoodEntry(payload);
      }
      resetForm();
      setModalOpen(false);
      await fetchDayData(selectedDate);
    } catch (err) {
      setErrorMsg(err?.response?.data?.detail || 'Failed to save food entry.');
    } finally {
      setSubmitting(false);
    }
  }

  function handleEditEntry(entry) {
    if (!isToday) return;
    setOpenMenuId(null);
    setActiveMeal(entry.meal_type || 'breakfast');
    const isManual = entry.food_source === 'manual';
    setManualMode(isManual);
    if (isManual) {
      setSelectedFood(null);
      setManualNutrients({
        calories: entry.calories != null ? String(entry.calories) : '',
        protein_g: entry.protein_g != null ? String(entry.protein_g) : '',
        carbs_g: entry.carbs_g != null ? String(entry.carbs_g) : '',
        fat_g: entry.fat_g != null ? String(entry.fat_g) : '',
      });
    } else {
      setSelectedFood({
        food_item_id: null,
        food_name: entry.food_name,
        source: entry.food_source || 'USDA',
        source_id: entry.food_source_id || null,
        calories_100g: entry.quantity_g ? Math.round(((entry.calories || 0) * 100) / entry.quantity_g) : 0,
        default_serving_g: 100,
      });
    }
    setSearchQuery(entry.food_name);
    setQuantity(entry.quantity_g);
    setUnit('g');
    setEditingId(entry.id);
    setDropdownOpen(false);
    setModalOpen(true);
  }

  async function handleDeleteEntry(id) {
    if (!isToday || submitting) return;
    setOpenMenuId(null);
    setSubmitting(true);
    setErrorMsg('');
    try {
      await deleteFoodEntry(id);
      await fetchDayData(selectedDate);
    } catch (err) {
      setErrorMsg(err?.response?.data?.detail || 'Failed to delete food entry.');
    } finally {
      setSubmitting(false);
    }
  }

  const consumed = summaryData?.consumed || DEFAULT_SUMMARY.consumed;
  const targets = summaryData?.targets || DEFAULT_SUMMARY.targets;
  const progressPct = summaryData?.progress_pct || DEFAULT_SUMMARY.progress_pct;

  const calorieRingPct = Math.min(Math.round(progressPct.calories || 0), 100);
  const ringRadius = 56;
  const ringCirc = 2 * Math.PI * ringRadius;
  const ringOffset = ringCirc - (calorieRingPct / 100) * ringCirc;

  const canSubmit = manualMode ? Boolean(searchQuery.trim()) : Boolean(selectedFood);

  return (
    <div className="page-container fade-in">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Food Diary</h1>
          <p className="page-subtitle">Log your daily meals and track your nutrient intake.</p>
        </div>

        <div className="fd-header-actions">
          <div className="fd-date-wrap">
            <span className="fd-date-tag">{isToday ? 'Today' : 'History'}</span>
            <input
              type="date"
              value={selectedDate}
              min={minDateStr}
              max={todayStr}
              onChange={handleDateChange}
              className="fd-date-input"
              aria-label="Select diary date"
            />
          </div>
          {isToday && (
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => openAddModal('breakfast')}
              id="fd-open-add-meal-btn"
            >
              + Add Meal
            </button>
          )}
        </div>
      </div>

      {errorMsg && <div className="hp-alert hp-alert--error">{errorMsg}</div>}
      {!isToday && (
        <div className="fd-readonly-banner">
          Viewing past date ({selectedDate}). Past entries are read-only — switch to Today to log or edit meals.
        </div>
      )}

      <div className="fd-main-grid">
        <div className="fd-meals-col">
          {loadingDay ? (
            <div className="nw-card widget-loading">
              <div className="widget-loading-inner">
                <div className="widget-spinner" />
                <span>Loading meals…</span>
              </div>
            </div>
          ) : (
            MEAL_TYPES.map((slot) => {
              const items = dayEntries.filter((e) => e.meal_type === slot.id);
              const slotCals = Math.round(items.reduce((s, it) => s + (it.calories || 0), 0));
              return (
                <div key={slot.id} className="nw-card fd-meal-card">
                  <div className="fd-meal-card-head">
                    <div className="fd-meal-title-group">
                      <span className="fd-meal-emoji" aria-hidden="true">{slot.emoji}</span>
                      <div>
                        <div className="fd-meal-slot-row">
                          <strong>{slot.label}</strong>
                          <span className="fd-meal-time">{items.length} {items.length === 1 ? 'item' : 'items'}</span>
                        </div>
                        {items.length === 0 && (
                          <span className="fd-meal-empty">No foods logged yet</span>
                        )}
                      </div>
                    </div>
                    <div className="fd-meal-head-right">
                      <span className="fd-meal-kcal">{slotCals} kcal</span>
                      {isToday && (
                        <button
                          type="button"
                          className="fd-slot-add-btn"
                          onClick={() => openAddModal(slot.id)}
                          title={`Add to ${slot.label}`}
                        >
                          +
                        </button>
                      )}
                    </div>
                  </div>

                  {items.length > 0 && (
                    <div className="fd-meal-items">
                      {items.map((entry) => {
                        const loggedTime = formatLoggedTime(entry.logged_at);
                        return (
                          <div key={entry.id} className="fd-entry-row">
                            <div className="fd-entry-info">
                              <span className="fd-entry-name">{entry.food_name}</span>
                              <span className="fd-entry-qty">
                                {Math.round(entry.quantity_g)}g{loggedTime ? ` · ${loggedTime}` : ''}
                              </span>
                            </div>
                            <div className="fd-entry-right">
                              <span className="fd-entry-kcal">{Math.round(entry.calories || 0)} kcal</span>
                              {isToday && (
                                <div className="fd-entry-menu-wrap">
                                  <button
                                    type="button"
                                    className="fd-dots-btn"
                                    onClick={() => setOpenMenuId(openMenuId === entry.id ? null : entry.id)}
                                    aria-label="Entry options"
                                  >
                                    •••
                                  </button>
                                  {openMenuId === entry.id && (
                                    <div className="fd-entry-dropdown fade-in">
                                      <button type="button" onClick={() => handleEditEntry(entry)}>Edit</button>
                                      <button type="button" className="danger" onClick={() => handleDeleteEntry(entry.id)}>Delete</button>
                                    </div>
                                  )}
                                </div>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        <div className="nw-card fd-intake-card">
          <h3 className="fd-intake-title">Today's Nutrition Intake</h3>

          <div className="fd-ring-wrap">
            <svg width="144" height="144" viewBox="0 0 144 144" aria-label="Calorie progress ring">
              <circle cx="72" cy="72" r={ringRadius} fill="none" stroke="#EDF2EF" strokeWidth="11" />
              <circle
                cx="72"
                cy="72"
                r={ringRadius}
                fill="none"
                stroke="#167A45"
                strokeWidth="11"
                strokeLinecap="round"
                strokeDasharray={ringCirc}
                strokeDashoffset={ringOffset}
                transform="rotate(-90 72 72)"
              />
              <text x="72" y="68" textAnchor="middle" fontSize="22" fontWeight="800" fill="#14221B">
                {Math.round(consumed.calories).toLocaleString()}
              </text>
              <text x="72" y="88" textAnchor="middle" fontSize="11.5" fontWeight="600" fill="#82938A">
                / {Math.round(targets.calories).toLocaleString()} kcal
              </text>
            </svg>
          </div>

          <div className="fd-macro-rows">
            <div className="fd-macro-row">
              <span className="fd-macro-label"><span className="fd-dot fd-dot--green" /> Protein</span>
              <strong>{Math.round(consumed.protein_g)} / {Math.round(targets.protein_g)} g</strong>
            </div>
            <div className="fd-macro-row">
              <span className="fd-macro-label"><span className="fd-dot fd-dot--amber" /> Carbs</span>
              <strong>{Math.round(consumed.carbs_g)} / {Math.round(targets.carbs_g)} g</strong>
            </div>
            <div className="fd-macro-row">
              <span className="fd-macro-label"><span className="fd-dot fd-dot--blue" /> Fats</span>
              <strong>{Math.round(consumed.fat_g)} / {Math.round(targets.fat_g)} g</strong>
            </div>
          </div>

          <button
            type="button"
            className="fd-detailed-toggle"
            onClick={() => setShowDetailed((s) => !s)}
          >
            {showDetailed ? 'Hide Detailed Nutrition ⌄' : 'View Detailed Nutrition ›'}
          </button>

          {showDetailed && (
            <div className="fd-detailed-list fade-in">
              {DETAILED_ROWS.map((row) => (
                <div key={row.key} className="fd-detailed-row">
                  <span>{row.label}</span>
                  <span>
                    <strong>{(consumed[row.key] || 0).toFixed(1)}</strong> / {targets[row.key]} {row.unit}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {modalOpen && (
        <div
          className="recipe-modal-overlay"
          onClick={(e) => { if (e.target === e.currentTarget) setModalOpen(false); }}
          role="dialog"
          aria-modal="true"
          aria-label={editingId ? 'Edit Meal Entry' : 'Add Meal Entry'}
        >
          <form className="recipe-modal-box fd-modal-box" onSubmit={handleAddOrUpdateFood}>
            <button type="button" className="recipe-modal-close" onClick={() => setModalOpen(false)}>✕</button>
            <h2 style={{ marginBottom: '1rem' }}>{editingId ? 'Edit Food Entry' : 'Add Meal'}</h2>

            <div className="fd-modal-fields">
              <div className="fd-modal-field">
                <label>Meal Slot</label>
                <div className="fd-slot-pills">
                  {MEAL_TYPES.map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      className={`trend-pill ${activeMeal === m.id ? 'trend-pill--active' : ''}`}
                      onClick={() => setActiveMeal(m.id)}
                    >
                      {m.emoji} {m.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="fd-modal-field" ref={searchContainerRef}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <label htmlFor="fd-food-search">
                    {manualMode ? 'Custom Food Name' : 'Search Food (USDA / OpenFoodFacts)'}
                  </label>
                  <button
                    type="button"
                    className="btn btn-ghost"
                    style={{ padding: '0.15rem 0.5rem', fontSize: '0.76rem' }}
                    onClick={() => {
                      setManualMode((m) => !m);
                      setDropdownOpen(false);
                    }}
                  >
                    {manualMode ? '← Search database' : 'Enter manually'}
                  </button>
                </div>

                <input
                  id="fd-food-search"
                  type="text"
                  className="hp-input"
                  placeholder={manualMode ? 'e.g., Homemade Dal Tadka' : 'Type food name (e.g., Spinach, Oats)…'}
                  value={searchQuery}
                  onChange={(e) => {
                    setSearchQuery(e.target.value);
                    if (!manualMode) {
                      setSelectedFood(null);
                      setDropdownOpen(true);
                    }
                  }}
                  onFocus={() => { if (!manualMode && searchQuery.trim()) setDropdownOpen(true); }}
                  autoComplete="off"
                />

                {!manualMode && dropdownOpen && searchQuery.trim() && (
                  <div className="fd-search-dropdown">
                    {searching && <div className="fd-search-status">Searching USDA &amp; OpenFoodFacts…</div>}
                    {!searching && searchResults.length === 0 && (
                      <div className="fd-search-status">
                        No matches found. Click <strong>Enter manually</strong> above to log custom nutrition.
                      </div>
                    )}
                    {!searching && searchResults.map((food, idx) => (
                      <button
                        key={`${food.source_id || food.food_name}-${idx}`}
                        type="button"
                        className="fd-search-item"
                        onClick={() => handleSelectFood(food)}
                      >
                        <div>
                          <strong>{food.food_name}</strong>
                          <span style={{ marginLeft: '0.4rem', fontSize: '0.72rem' }}>({food.source})</span>
                        </div>
                        <span>{Math.round(food.calories_100g || 0)} kcal / 100g</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <div className="fd-modal-qty-row">
                <div className="fd-modal-field">
                  <label htmlFor="fd-qty">Quantity</label>
                  <input
                    id="fd-qty"
                    type="number"
                    min="1"
                    step="any"
                    className="hp-input"
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                  />
                </div>
                <div className="fd-modal-field">
                  <label htmlFor="fd-unit">Unit</label>
                  <select
                    id="fd-unit"
                    className="hp-input"
                    value={unit}
                    onChange={(e) => setUnit(e.target.value)}
                  >
                    {UNIT_OPTIONS.map((u) => (
                      <option key={u} value={u}>{u}</option>
                    ))}
                  </select>
                </div>
              </div>

              {manualMode && (
                <div className="fd-modal-qty-row">
                  <div className="fd-modal-field">
                    <label htmlFor="fd-man-cal">Calories (kcal)</label>
                    <input
                      id="fd-man-cal"
                      type="number"
                      min="0"
                      step="any"
                      className="hp-input"
                      placeholder="250"
                      value={manualNutrients.calories}
                      onChange={(e) => setManualNutrients((m) => ({ ...m, calories: e.target.value }))}
                    />
                  </div>
                  <div className="fd-modal-field">
                    <label htmlFor="fd-man-pro">Protein (g)</label>
                    <input
                      id="fd-man-pro"
                      type="number"
                      min="0"
                      step="any"
                      className="hp-input"
                      placeholder="12"
                      value={manualNutrients.protein_g}
                      onChange={(e) => setManualNutrients((m) => ({ ...m, protein_g: e.target.value }))}
                    />
                  </div>
                  <div className="fd-modal-field">
                    <label htmlFor="fd-man-carb">Carbs (g)</label>
                    <input
                      id="fd-man-carb"
                      type="number"
                      min="0"
                      step="any"
                      className="hp-input"
                      placeholder="35"
                      value={manualNutrients.carbs_g}
                      onChange={(e) => setManualNutrients((m) => ({ ...m, carbs_g: e.target.value }))}
                    />
                  </div>
                  <div className="fd-modal-field">
                    <label htmlFor="fd-man-fat">Fat (g)</label>
                    <input
                      id="fd-man-fat"
                      type="number"
                      min="0"
                      step="any"
                      className="hp-input"
                      placeholder="6"
                      value={manualNutrients.fat_g}
                      onChange={(e) => setManualNutrients((m) => ({ ...m, fat_g: e.target.value }))}
                    />
                  </div>
                </div>
              )}
            </div>

            <div className="fd-modal-actions">
              <button type="button" className="btn btn-secondary" onClick={() => setModalOpen(false)}>
                Cancel
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={submitting || !canSubmit}
              >
                {submitting ? 'Saving…' : editingId ? 'Update Entry' : 'Add to Diary'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
