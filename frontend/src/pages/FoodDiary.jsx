/**
 * FoodDiary — editorial food diary workspace.
 * Wired to live USDA + PostgreSQL food search, food diary CRUD, and daily nutrition summary APIs.
 * Supports date boundaries (signup date to today), read-only past dates, and server-side nutrient scaling.
 */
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
  { id: 'breakfast', label: 'Breakfast' },
  { id: 'lunch', label: 'Lunch' },
  { id: 'dinner', label: 'Dinner' },
  { id: 'snack', label: 'Snacks' },
];

const UNIT_OPTIONS = ['g', 'serving'];

const DEFAULT_SUMMARY = {
  consumed: {
    calories: 0,
    protein_g: 0,
    carbs_g: 0,
    fat_g: 0,
    fiber_g: 0,
    iron_mg: 0,
    calcium_mg: 0,
    vitamin_c_mg: 0,
    vitamin_d_mcg: 0,
    vitamin_b12_mcg: 0,
    folate_mcg: 0,
  },
  targets: {
    calories: 1800,
    protein_g: 75,
    carbs_g: 240,
    fat_g: 60,
    fiber_g: 25,
    iron_mg: 18,
    calcium_mg: 1000,
    vitamin_c_mg: 75,
    vitamin_d_mcg: 15,
    vitamin_b12_mcg: 2.4,
    folate_mcg: 400,
  },
  progress_pct: {
    calories: 0,
    protein_g: 0,
    carbs_g: 0,
    fat_g: 0,
    fiber_g: 0,
    iron_mg: 0,
    calcium_mg: 0,
    vitamin_c_mg: 0,
    vitamin_d_mcg: 0,
    vitamin_b12_mcg: 0,
    folate_mcg: 0,
  },
  active_health_goal: 'General Wellness',
};

const INTAKE_ROWS = [
  { key: 'calories', label: 'Calories', unit: 'kcal', roundInt: true },
  { key: 'protein_g', label: 'Protein', unit: 'g' },
  { key: 'carbs_g', label: 'Carbohydrates', unit: 'g' },
  { key: 'fat_g', label: 'Fat', unit: 'g' },
  { key: 'fiber_g', label: 'Fiber', unit: 'g' },
  { key: 'iron_mg', label: 'Iron', unit: 'mg' },
  { key: 'calcium_mg', label: 'Calcium', unit: 'mg' },
  { key: 'vitamin_c_mg', label: 'Vitamin C', unit: 'mg' },
  { key: 'vitamin_d_mcg', label: 'Vitamin D', unit: 'mcg' },
  { key: 'vitamin_b12_mcg', label: 'Vitamin B12', unit: 'mcg' },
  { key: 'folate_mcg', label: 'Folate', unit: 'mcg' },
];

function toLocalISODate(dateObj) {
  const y = dateObj.getFullYear();
  const m = String(dateObj.getMonth() + 1).padStart(2, '0');
  const d = String(dateObj.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function convertToGrams(qty, unit, servingSizeG = 100) {
  if (unit === 'serving') {
    return +(qty * (servingSizeG || 100)).toFixed(2);
  }
  return +qty.toFixed(2);
}

function MealIcon({ id }) {
  if (id === 'breakfast') {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M17 8h1a4 4 0 1 1 0 8h-1" />
        <path d="M3 8h14v9a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4Z" />
        <line x1="6" y1="2" x2="6" y2="4" />
        <line x1="10" y1="2" x2="10" y2="4" />
        <line x1="14" y1="2" x2="14" y2="4" />
      </svg>
    );
  }
  if (id === 'lunch') {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M2 12h20" />
        <path d="M20 12v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8" />
        <path d="M12 4a8 8 0 0 0-8 8h16a8 8 0 0 0-8-8Z" />
      </svg>
    );
  }
  if (id === 'dinner') {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2" />
        <path d="M7 2v20" />
        <path d="M21 15V2v0a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7" />
      </svg>
    );
  }
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 20.94c1.5 0 2.75 1.06 4 1.06 3 0 6-8 6-12.22A4.91 4.91 0 0 0 17 5c-2.22 0-4 1.44-5 2-1-.56-2.78-2-5-2a4.9 4.9 0 0 0-5 4.78C2 14 5 22 8 22c1.25 0 2.5-1.06 4-1.06Z" />
      <path d="M10 2c1 .5 2 2 2 5" />
    </svg>
  );
}

export default function FoodDiary() {
  const { user, profileData } = useAuth();
  const dateInputRef = useRef(null);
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
  const [activeMeal, setActiveMeal] = useState('breakfast');
  const [dayEntries, setDayEntries] = useState([]);
  const [summaryData, setSummaryData] = useState(DEFAULT_SUMMARY);
  const [loadingDay, setLoadingDay] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  // Search & Add Food form state — starts empty with no default selection
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [selectedFood, setSelectedFood] = useState(null);
  const [quantity, setQuantity] = useState(100);
  const [unit, setUnit] = useState('g');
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

  // Debounced live USDA + PostgreSQL search
  useEffect(() => {
    const trimmed = searchQuery.trim();
    if (!dropdownOpen || !trimmed) {
      setSearchResults([]);
      setSearching(false);
      return;
    }

    let cancelled = false;
    setSearching(true);
    const timer = setTimeout(async () => {
      try {
        const res = await searchNutrition(trimmed, 10);
        if (!cancelled) {
          setSearchResults(Array.isArray(res) ? res : []);
        }
      } catch {
        if (!cancelled) setSearchResults([]);
      } finally {
        if (!cancelled) setSearching(false);
      }
    }, 300);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [searchQuery, dropdownOpen]);

  // Close search dropdown on outside click or Escape key
  useEffect(() => {
    if (!dropdownOpen) return;
    function handleMouseDown(e) {
      if (searchContainerRef.current && !searchContainerRef.current.contains(e.target)) {
        setDropdownOpen(false);
      }
    }
    function handleKeyDown(e) {
      if (e.key === 'Escape') {
        setDropdownOpen(false);
      }
    }
    document.addEventListener('mousedown', handleMouseDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleMouseDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [dropdownOpen]);

  const currentMealEntries = useMemo(
    () => dayEntries.filter((entry) => entry.meal_type === activeMeal),
    [dayEntries, activeMeal]
  );

  const mealTotalCalories = useMemo(
    () => Math.round(currentMealEntries.reduce((sum, item) => sum + (item.calories || 0), 0)),
    [currentMealEntries]
  );

  const consumed = summaryData?.consumed || DEFAULT_SUMMARY.consumed;
  const targets = summaryData?.targets || DEFAULT_SUMMARY.targets;
  const progressPct = summaryData?.progress_pct || DEFAULT_SUMMARY.progress_pct;

  const calorieRingPct = Math.min(Math.round(progressPct.calories || 0), 100);
  const proteinBarPct = Math.min(Math.round(progressPct.protein_g || 0), 100);
  const carbsBarPct = Math.min(Math.round(progressPct.carbs_g || 0), 100);
  const fatBarPct = Math.min(Math.round(progressPct.fat_g || 0), 100);

  // SVG Ring math
  const ringRadius = 54;
  const ringCircumference = 2 * Math.PI * ringRadius;
  const ringOffset = ringCircumference - (calorieRingPct / 100) * ringCircumference;

  function resetForm() {
    setEditingId(null);
    setSelectedFood(null);
    setSearchQuery('');
    setSearchResults([]);
    setQuantity(100);
    setUnit('g');
    setDropdownOpen(false);
  }

  function handleDateChange(e) {
    const nextDate = e.target.value;
    if (!nextDate) return;
    if (nextDate < minDateStr) {
      setSelectedDate(minDateStr);
    } else if (nextDate > todayStr) {
      setSelectedDate(todayStr);
    } else {
      setSelectedDate(nextDate);
    }
    resetForm();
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
    if (!selectedFood || Number.isNaN(qtyNum) || qtyNum <= 0) return;

    const servingG = selectedFood.serving_size_g ?? selectedFood.default_serving_g ?? 100;
    const quantityGrams = convertToGrams(qtyNum, unit, servingG);
    const payload = {
      food_item_id: selectedFood.food_item_id || null,
      food_name: selectedFood.food_name,
      food_source: 'USDA',
      food_source_id: selectedFood.source_id || null,
      meal_type: activeMeal,
      quantity_g: quantityGrams,
      serving_unit: unit,
      entry_date: selectedDate,
    };

    setSubmitting(true);
    setErrorMsg('');
    try {
      if (editingId) {
        await updateFoodEntry(editingId, payload);
      } else {
        await createFoodEntry(payload);
      }
      resetForm();
      await fetchDayData(selectedDate);
    } catch (err) {
      setErrorMsg(err?.response?.data?.detail || 'Failed to save food entry.');
    } finally {
      setSubmitting(false);
    }
  }

  function handleEditEntry(entry) {
    if (!isToday) return;
    setSelectedFood({
      food_item_id: null,
      food_name: entry.food_name,
      source: entry.food_source || 'USDA',
      source_id: entry.food_source_id || null,
      calories_100g: entry.quantity_g ? Math.round(((entry.calories || 0) * 100) / entry.quantity_g) : 0,
      default_serving_g: 100,
    });
    setSearchQuery(entry.food_name);
    setQuantity(entry.quantity_g);
    setUnit('g');
    setEditingId(entry.id);
    setDropdownOpen(false);
  }

  async function handleDeleteEntry(id) {
    if (!isToday || submitting) return;
    setSubmitting(true);
    setErrorMsg('');
    try {
      await deleteFoodEntry(id);
      if (editingId === id) {
        resetForm();
      }
      await fetchDayData(selectedDate);
    } catch (err) {
      setErrorMsg(err?.response?.data?.detail || 'Failed to delete food entry.');
    } finally {
      setSubmitting(false);
    }
  }

  const activeMealLabel = MEAL_TYPES.find((m) => m.id === activeMeal)?.label || 'Meal';
  const healthGoalText = summaryData?.active_health_goal || profileData?.health_goals || 'General Wellness';
  const qtyNum = parseFloat(quantity);
  const canSubmit = isToday && !submitting && !!selectedFood && !Number.isNaN(qtyNum) && qtyNum > 0;
  const previewGrams = selectedFood && !Number.isNaN(qtyNum) && qtyNum > 0
    ? convertToGrams(qtyNum, unit, selectedFood.serving_size_g ?? selectedFood.default_serving_g ?? 100)
    : 0;
  const previewCalories = selectedFood && previewGrams > 0
    ? Math.round(((selectedFood.calories_100g || 0) * previewGrams) / 100)
    : 0;

  const formattedDate = useMemo(() => {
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

  return (
    <div className="page-container fd-page">
      {/* Page Header */}
      <div className="fd-header fade-in">
        <div className="fd-header-left">
          <div className="fd-title-icon" aria-hidden="true">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2" />
              <path d="M7 2v20" />
              <path d="M21 15V2v0a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7" />
            </svg>
          </div>
          <div>
            <h1 className="fd-title">Food Diary</h1>
            <p className="fd-subtitle">Add your meals, track nutrients, and monitor your daily intake.</p>
          </div>
        </div>

        <div className="fd-date-wrap">
          <button
            type="button"
            className="fd-date-pill"
            onClick={() => {
              if (dateInputRef.current?.showPicker) {
                dateInputRef.current.showPicker();
              } else {
                dateInputRef.current?.click();
              }
            }}
            aria-label="Select diary date"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
              <line x1="16" y1="2" x2="16" y2="6" />
              <line x1="8" y1="2" x2="8" y2="6" />
              <line x1="3" y1="10" x2="21" y2="10" />
            </svg>
            <span className="fd-date-display">{formattedDate}</span>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <polyline points="6 9 12 15 18 9" />
            </svg>
          </button>
          <input
            ref={dateInputRef}
            id="fd-date-picker"
            type="date"
            className="fd-date-input-sr"
            value={selectedDate}
            min={minDateStr}
            max={todayStr}
            onChange={handleDateChange}
            tabIndex={-1}
            aria-hidden="true"
          />
        </div>
      </div>

      {errorMsg && (
        <div className="glass-card fd-card" style={{ marginBottom: '1rem', color: 'var(--error, #b91c1c)' }}>
          {errorMsg}
        </div>
      )}

      {/* Two-Column Main Workspace */}
      <div className="fd-workspace">
        {/* Left Column */}
        <div className="fd-left-col fade-in fade-in-delay-1">
          {/* Meal Type Selector Tabs */}
          <div className="fd-meal-tabs" role="tablist" aria-label="Meal types">
            {MEAL_TYPES.map((meal) => (
              <button
                key={meal.id}
                type="button"
                role="tab"
                aria-selected={activeMeal === meal.id}
                className={`fd-meal-tab ${activeMeal === meal.id ? 'fd-meal-tab--active' : ''}`}
                onClick={() => {
                  setActiveMeal(meal.id);
                  setEditingId(null);
                }}
              >
                <MealIcon id={meal.id} />
                <span>{meal.label}</span>
              </button>
            ))}
          </div>

          {/* Add Food Item Card (Only editable on today's date) */}
          {isToday ? (
            <form className="glass-card fd-card fd-add-card" onSubmit={handleAddOrUpdateFood}>
              <h2 className="fd-card-heading">
                {editingId ? 'Edit Food Item' : 'Add Food Item'}
              </h2>

              <div className="fd-add-grid">
                {/* Search + Live Dropdown */}
                <div className="fd-search-col" ref={searchContainerRef}>
                  <div className="fd-search-box">
                    <svg className="fd-search-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <circle cx="11" cy="11" r="8" />
                      <line x1="21" y1="21" x2="16.65" y2="16.65" />
                    </svg>
                    <input
                      type="text"
                      className="fd-search-input"
                      placeholder="Search USDA foods (e.g., apple, rice, salmon...)"
                      value={searchQuery}
                      onFocus={() => setDropdownOpen(true)}
                      onChange={(e) => {
                        const val = e.target.value;
                        setSearchQuery(val);
                        if (selectedFood && val !== selectedFood.food_name) {
                          setSelectedFood(null);
                        }
                        setDropdownOpen(true);
                      }}
                      aria-label="Search food"
                    />
                    {searchQuery && (
                      <button
                        type="button"
                        className="fd-search-clear"
                        onClick={() => {
                          setSearchQuery('');
                          setSelectedFood(null);
                          setSearchResults([]);
                          setDropdownOpen(true);
                        }}
                        aria-label="Clear search"
                      >
                        ×
                      </button>
                    )}
                  </div>

                  {dropdownOpen && (
                    <div className="fd-dropdown" role="listbox">
                      {!searchQuery.trim() ? (
                        <div className="fd-dropdown-empty">Type a food name to search USDA database…</div>
                      ) : searching ? (
                        <div className="fd-dropdown-empty">Searching USDA foods…</div>
                      ) : searchResults.length > 0 ? (
                        searchResults.map((food, idx) => (
                          <button
                            key={`${food.source_id || food.food_name}-${idx}`}
                            type="button"
                            className={`fd-dropdown-item ${selectedFood?.source_id === food.source_id && selectedFood?.food_name === food.food_name ? 'fd-dropdown-item--selected' : ''}`}
                            onClick={() => handleSelectFood(food)}
                          >
                            <div className="fd-dropdown-left">
                              <span className="fd-food-name">{food.food_name}</span>
                              <span className="fd-source-badge">{food.source || 'USDA'}</span>
                            </div>
                            <div className="fd-dropdown-right">
                              <span className="fd-food-kcal">{Math.round(food.calories_100g || 0)} kcal</span>
                              <span className="fd-food-serving">(per 100 g)</span>
                            </div>
                          </button>
                        ))
                      ) : (
                        <div className="fd-dropdown-empty">No matching USDA foods found.</div>
                      )}
                    </div>
                  )}
                </div>

                {/* Quantity + Unit + Add Button */}
                <div className="fd-qty-col">
                  <label className="fd-qty-label" htmlFor="fd-qty-input">Quantity</label>
                  <div className="fd-qty-row">
                    <input
                      id="fd-qty-input"
                      type="number"
                      min="1"
                      step="any"
                      className="fd-qty-input"
                      value={quantity}
                      onChange={(e) => setQuantity(e.target.value)}
                    />
                    <select
                      className="fd-unit-select"
                      value={unit}
                      onChange={(e) => {
                        const nextUnit = e.target.value;
                        setUnit(nextUnit);
                        setQuantity(nextUnit === 'serving' ? 1 : 100);
                      }}
                      aria-label="Unit"
                    >
                      {UNIT_OPTIONS.map((u) => (
                        <option key={u} value={u}>{u}</option>
                      ))}
                    </select>
                    <button
                      type="submit"
                      className="btn btn-primary fd-add-btn"
                      disabled={!canSubmit}
                    >
                      {submitting ? 'Saving…' : editingId ? 'Save Changes' : '+ Add Food'}
                    </button>
                  </div>
                  {selectedFood && previewGrams > 0 && (
                    <div
                      className="fd-qty-preview"
                      style={{
                        marginTop: '0.45rem',
                        fontSize: '0.82rem',
                        color: 'var(--text-secondary, #5a665a)',
                        fontWeight: 500,
                      }}
                    >
                      = {previewGrams} g &bull; {previewCalories} kcal
                    </div>
                  )}
                </div>
              </div>
            </form>
          ) : (
            <div className="glass-card fd-card fd-readonly-banner">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
                <path d="M7 11V7a5 5 0 0 1 10 0v4" />
              </svg>
              <span>Viewing past food log for <strong>{formattedDate}</strong> (read-only). Switch to today&apos;s date to log or edit meals.</span>
            </div>
          )}

          {/* Entries Card */}
          <div className="glass-card fd-card fd-entries-card">
            <div className="fd-card-title-row">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
                <line x1="16" y1="2" x2="16" y2="6" />
                <line x1="8" y1="2" x2="8" y2="6" />
                <line x1="3" y1="10" x2="21" y2="10" />
              </svg>
              <h2 className="fd-card-heading" style={{ marginBottom: 0 }}>
                {isToday ? `Today's Entries (${activeMealLabel})` : `Entries — ${formattedDate} (${activeMealLabel})`}
              </h2>
            </div>

            {loadingDay ? (
              <p className="fd-empty-state">Loading entries…</p>
            ) : currentMealEntries.length > 0 ? (
              <div className="fd-table-wrap">
                <table className="fd-table">
                  <thead>
                    <tr>
                      <th>Food Item</th>
                      <th>Quantity</th>
                      <th>Calories</th>
                      {isToday && <th className="fd-th-actions">Actions</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {currentMealEntries.map((entry) => (
                      <tr key={entry.id}>
                        <td className="fd-td-name">{entry.food_name}</td>
                        <td>{entry.quantity_g} g</td>
                        <td>{Math.round(entry.calories || 0)} kcal</td>
                        {isToday && (
                          <td className="fd-td-actions">
                            <button
                              type="button"
                              className="fd-icon-btn"
                              onClick={() => handleEditEntry(entry)}
                              aria-label={`Edit ${entry.food_name}`}
                            >
                              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                                <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
                              </svg>
                            </button>
                            <button
                              type="button"
                              className="fd-icon-btn fd-icon-btn--danger"
                              onClick={() => handleDeleteEntry(entry.id)}
                              aria-label={`Delete ${entry.food_name}`}
                            >
                              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                <polyline points="3 6 5 6 21 6" />
                                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                              </svg>
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>

                <div className="fd-meal-total">
                  <span>Total ({activeMealLabel}):</span>
                  <strong>{mealTotalCalories} kcal</strong>
                </div>
              </div>
            ) : (
              <p className="fd-empty-state">No entries logged for {activeMealLabel.toLowerCase()} yet.</p>
            )}
          </div>
        </div>

        {/* Right Column */}
        <div className="fd-right-col fade-in fade-in-delay-2">
          {/* Daily Nutrition Progress Card */}
          <div className="glass-card fd-card">
            <div className="fd-card-title-row">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
                <line x1="16" y1="2" x2="16" y2="6" />
                <line x1="8" y1="2" x2="8" y2="6" />
                <line x1="3" y1="10" x2="21" y2="10" />
              </svg>
              <h2 className="fd-card-heading" style={{ marginBottom: 0 }}>Daily Nutrition Progress</h2>
            </div>

            <div className="fd-progress-body">
              <div className="fd-ring-wrap">
                <svg className="fd-ring-svg" width="132" height="132" viewBox="0 0 132 132">
                  <circle
                    className="fd-ring-bg"
                    cx="66"
                    cy="66"
                    r={ringRadius}
                    strokeWidth="10"
                    fill="none"
                  />
                  <circle
                    className="fd-ring-fill"
                    cx="66"
                    cy="66"
                    r={ringRadius}
                    strokeWidth="10"
                    fill="none"
                    strokeDasharray={ringCircumference}
                    strokeDashoffset={ringOffset}
                    strokeLinecap="round"
                  />
                </svg>
                <div className="fd-ring-center">
                  <div className="fd-ring-kcal">{Math.round(consumed.calories || 0).toLocaleString()} kcal</div>
                  <div className="fd-ring-target">of {Math.round(targets.calories || 0).toLocaleString()} kcal</div>
                  <div className="fd-ring-pct">({Math.round(progressPct.calories || 0)}%)</div>
                </div>
              </div>

              <div className="fd-macro-bars">
                <div className="fd-macro-item">
                  <div className="fd-macro-header">
                    <span>Protein</span>
                    <span><strong>{consumed.protein_g || 0} g</strong> / {targets.protein_g || 0} g</span>
                  </div>
                  <div className="fd-macro-track">
                    <div className="fd-macro-fill fd-macro-fill--protein" style={{ width: `${proteinBarPct}%` }} />
                  </div>
                </div>

                <div className="fd-macro-item">
                  <div className="fd-macro-header">
                    <span>Carbs</span>
                    <span><strong>{consumed.carbs_g || 0} g</strong> / {targets.carbs_g || 0} g</span>
                  </div>
                  <div className="fd-macro-track">
                    <div className="fd-macro-fill fd-macro-fill--carbs" style={{ width: `${carbsBarPct}%` }} />
                  </div>
                </div>

                <div className="fd-macro-item">
                  <div className="fd-macro-header">
                    <span>Fat</span>
                    <span><strong>{consumed.fat_g || 0} g</strong> / {targets.fat_g || 0} g</span>
                  </div>
                  <div className="fd-macro-track">
                    <div className="fd-macro-fill fd-macro-fill--fat" style={{ width: `${fatBarPct}%` }} />
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Daily Nutrient Intake */}
          <div className="glass-card fd-card">
            <div className="fd-card-title-row">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
                <line x1="16" y1="2" x2="16" y2="6" />
                <line x1="8" y1="2" x2="8" y2="6" />
                <line x1="3" y1="10" x2="21" y2="10" />
              </svg>
              <h2 className="fd-card-heading" style={{ marginBottom: 0 }}>
                {isToday ? 'Daily Nutrient Intake (Today)' : `Daily Nutrient Intake (${formattedDate})`}
              </h2>
            </div>

            <div className="fd-table-wrap">
              <table className="fd-table fd-intake-table">
                <thead>
                  <tr>
                    <th>Nutrient</th>
                    <th>Intake</th>
                    <th>Daily Goal</th>
                    <th>Progress</th>
                  </tr>
                </thead>
                <tbody>
                  {INTAKE_ROWS.map((row) => {
                    const intakeVal = consumed[row.key] || 0;
                    const goalVal = targets[row.key] || 0;
                    const pctVal = Math.round(progressPct[row.key] || 0);
                    return (
                      <tr key={row.key}>
                        <td className="fd-td-name">{row.label}</td>
                        <td>{row.roundInt ? Math.round(intakeVal).toLocaleString() : intakeVal} {row.unit}</td>
                        <td>{row.roundInt ? Math.round(goalVal).toLocaleString() : goalVal} {row.unit}</td>
                        <td><span className="fd-pct-badge">{pctVal}%</span></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Your Health Goal Callout */}
          <div className="glass-card fd-goal-callout">
            <div className="fd-goal-icon" aria-hidden="true">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="12" cy="12" r="10" />
                <circle cx="12" cy="12" r="6" />
                <circle cx="12" cy="12" r="2" />
              </svg>
            </div>
            <div>
              <div className="fd-goal-title">Your Health Goal</div>
              <div className="fd-goal-text">{healthGoalText}</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
