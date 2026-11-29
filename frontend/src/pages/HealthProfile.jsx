/**
 * HealthProfile — interactive form for viewing and editing the user's health profile.
 * Loads existing data on mount, supports create and update via the API.
 */
import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getHealthProfile, createHealthProfile, updateHealthProfile } from '../api/healthProfile';
import { useAuth } from '../context/AuthContext';
import './HealthProfile.css';

const ACTIVITY_LEVELS = [
  { value: 'sedentary', label: 'Sedentary', desc: 'Little or no exercise' },
  { value: 'light', label: 'Light', desc: '1-3 days/week' },
  { value: 'moderate', label: 'Moderate', desc: '3-5 days/week' },
  { value: 'active', label: 'Active', desc: '6-7 days/week' },
  { value: 'very_active', label: 'Very Active', desc: 'Intense daily exercise' },
];

const DIETARY_PREFERENCES = [
  'omnivore', 'vegetarian', 'vegan', 'pescatarian',
  'keto', 'paleo', 'gluten_free', 'dairy_free', 'other',
];

const GENDERS = [
  { value: 'male', label: 'Male' },
  { value: 'female', label: 'Female' },
  { value: 'other', label: 'Other' },
  { value: 'prefer_not_to_say', label: 'Prefer not to say' },
];

const HEALTH_GOALS_OPTIONS = [
  'Weight Gain',
  'Weight Loss',
  'Muscle Building',
  'Maintaining Weight',
];

const COMMON_ALLERGIES = [
  'Peanuts',
  'Tree Nuts',
  'Dairy / Lactose',
  'Eggs',
  'Wheat / Gluten',
  'Soy',
  'Shellfish',
  'Fish',
  'Sesame',
];

const CUISINE_OPTIONS = [
  'Any / Diverse',
  'Indian',
  'Mediterranean',
  'Asian',
  'Mexican',
  'Italian',
  'Middle Eastern',
  'American',
];

const SMOKING_OPTIONS = [
  { value: 'non_smoker', label: 'Non-Smoker' },
  { value: 'former_smoker', label: 'Former Smoker' },
  { value: 'occasional', label: 'Occasional Smoker' },
  { value: 'regular', label: 'Regular Smoker' },
];

const PREGNANCY_OPTIONS = [
  { value: 'not_pregnant', label: 'Not Pregnant' },
  { value: 'pregnant_first_trimester', label: 'Pregnant (1st Trimester)' },
  { value: 'pregnant_second_trimester', label: 'Pregnant (2nd Trimester)' },
  { value: 'pregnant_third_trimester', label: 'Pregnant (3rd Trimester)' },
  { value: 'postpartum_lactating', label: 'Postpartum / Breastfeeding' },
];

const INITIAL_FORM = {
  age: '',
  gender: '',
  height_cm: '',
  weight_kg: '',
  activity_level: '',
  dietary_preference: '',
  allergies: '',
  medical_conditions: '',
  health_goals: '',
  cuisine_preference: '',
  smoking_status: '',
  pregnancy_status: '',
};

export default function HealthProfile() {
  const navigate = useNavigate();
  const { setProfileState } = useAuth();
  const [form, setForm] = useState(INITIAL_FORM);
  const [selectedGoal, setSelectedGoal] = useState('');
  const [goalCustomNote, setGoalCustomNote] = useState('');
  const [selectedAllergies, setSelectedAllergies] = useState([]);
  const [customAllergyInput, setCustomAllergyInput] = useState('');

  const [profileExists, setProfileExists] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState({ type: '', text: '' });

  useEffect(() => {
    loadProfile();
  }, []);

  // Parse health goals from saved string
  function parseHealthGoals(rawStr) {
    if (!rawStr) {
      setSelectedGoal('');
      setGoalCustomNote('');
      return;
    }
    const parts = rawStr.split(';').map((s) => s.trim()).filter(Boolean);
    const main = parts[0] || '';
    const note = parts.slice(1).join('; ');
    if (HEALTH_GOALS_OPTIONS.includes(main)) {
      setSelectedGoal(main);
      setGoalCustomNote(note);
    } else {
      // Check if any recognized goal is a substring
      const matched = HEALTH_GOALS_OPTIONS.find((g) => main.toLowerCase().includes(g.toLowerCase()));
      if (matched) {
        setSelectedGoal(matched);
        setGoalCustomNote(rawStr.replace(matched, '').replace(/^[;, -]+/, '').trim());
      } else {
        setSelectedGoal('');
        setGoalCustomNote(rawStr);
      }
    }
  }

  // Parse allergies from saved string
  function parseAllergies(rawStr) {
    if (!rawStr) {
      setSelectedAllergies([]);
      return;
    }
    const items = rawStr
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    setSelectedAllergies(items);
  }

  async function loadProfile() {
    setLoading(true);
    try {
      const data = await getHealthProfile();
      setForm({
        age: data.age ?? '',
        gender: data.gender ?? '',
        height_cm: data.height_cm ?? '',
        weight_kg: data.weight_kg ?? '',
        activity_level: data.activity_level ?? '',
        dietary_preference: data.dietary_preference ?? '',
        allergies: data.allergies ?? '',
        medical_conditions: data.medical_conditions ?? '',
        health_goals: data.health_goals ?? '',
        cuisine_preference: data.cuisine_preference ?? '',
        smoking_status: data.smoking_status ?? '',
        pregnancy_status: data.pregnancy_status ?? '',
      });
      parseHealthGoals(data.health_goals);
      parseAllergies(data.allergies);
      setProfileExists(true);
    } catch (err) {
      if (err.response?.status === 404) {
        setProfileExists(false);
      } else {
        setMessage({ type: 'error', text: 'Failed to load health profile.' });
      }
    } finally {
      setLoading(false);
    }
  }

  function handleChange(e) {
    const { name, value } = e.target;
    setForm((prev) => {
      const updated = { ...prev, [name]: value };
      if (name === 'gender' && value !== 'female') {
        updated.pregnancy_status = '';
      }
      return updated;
    });
    setMessage({ type: '', text: '' });
  }

  // Toggle structured allergy item
  function toggleAllergy(allergy) {
    setMessage({ type: '', text: '' });
    setSelectedAllergies((prev) => {
      const next = prev.includes(allergy)
        ? prev.filter((a) => a !== allergy)
        : [...prev, allergy];
      setForm((f) => ({ ...f, allergies: next.join(', ') }));
      return next;
    });
  }

  // Add custom allergy tag
  function handleAddCustomAllergy(e) {
    if (e.key && e.key !== 'Enter') return;
    if (e.preventDefault) e.preventDefault();
    const clean = customAllergyInput.trim();
    if (!clean) return;
    if (!selectedAllergies.includes(clean)) {
      const next = [...selectedAllergies, clean];
      setSelectedAllergies(next);
      setForm((f) => ({ ...f, allergies: next.join(', ') }));
    }
    setCustomAllergyInput('');
  }

  // Remove custom allergy
  function removeAllergy(allergy) {
    setSelectedAllergies((prev) => {
      const next = prev.filter((a) => a !== allergy);
      setForm((f) => ({ ...f, allergies: next.join(', ') }));
      return next;
    });
  }

  // Handle goal changes
  function handleGoalSelect(goal) {
    setMessage({ type: '', text: '' });
    setSelectedGoal(goal);
    const combined = goalCustomNote ? `${goal}; ${goalCustomNote}` : goal;
    setForm((f) => ({ ...f, health_goals: combined }));
  }

  function handleGoalNoteChange(e) {
    const note = e.target.value;
    setGoalCustomNote(note);
    const combined = selectedGoal ? (note ? `${selectedGoal}; ${note}` : selectedGoal) : note;
    setForm((f) => ({ ...f, health_goals: combined }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setMessage({ type: '', text: '' });

    if (form.age && (parseInt(form.age, 10) < 1 || parseInt(form.age, 10) > 120)) {
      setMessage({ type: 'error', text: 'Age must be between 1 and 120 years.' });
      return;
    }
    if (form.height_cm && (parseFloat(form.height_cm) < 50 || parseFloat(form.height_cm) > 260)) {
      setMessage({ type: 'error', text: 'Height must be between 50 cm and 260 cm.' });
      return;
    }
    if (form.weight_kg && (parseFloat(form.weight_kg) < 20 || parseFloat(form.weight_kg) > 400)) {
      setMessage({ type: 'error', text: 'Weight must be between 20 kg and 400 kg.' });
      return;
    }

    setSaving(true);

    // Build payload, converting empty strings to null
    const payload = {};
    for (const [key, val] of Object.entries(form)) {
      if (val === '' || val === null) {
        payload[key] = null;
      } else if (key === 'age') {
        payload[key] = parseInt(val, 10);
      } else if (key === 'height_cm' || key === 'weight_kg') {
        payload[key] = parseFloat(val);
      } else {
        payload[key] = val;
      }
    }

    // Ensure conditional pregnancy is null if not female
    if (form.gender !== 'female') {
      payload.pregnancy_status = null;
    }

    try {
      let savedData;
      if (profileExists) {
        savedData = await updateHealthProfile(payload);
        setMessage({ type: 'success', text: 'Health profile updated successfully! Values synchronized.' });
      } else {
        try {
          savedData = await createHealthProfile(payload);
          setProfileExists(true);
          setProfileState(savedData);
          navigate('/dashboard', { replace: true });
          return;
        } catch (createErr) {
          if (createErr.response?.status === 409) {
            savedData = await updateHealthProfile(payload);
            setProfileExists(true);
            setMessage({ type: 'success', text: 'Health profile updated successfully! Values synchronized.' });
          } else {
            throw createErr;
          }
        }
      }

      if (savedData) {
        setForm({
          age: savedData.age ?? '',
          gender: savedData.gender ?? '',
          height_cm: savedData.height_cm ?? '',
          weight_kg: savedData.weight_kg ?? '',
          activity_level: savedData.activity_level ?? '',
          dietary_preference: savedData.dietary_preference ?? '',
          allergies: savedData.allergies ?? '',
          medical_conditions: savedData.medical_conditions ?? '',
          health_goals: savedData.health_goals ?? '',
          cuisine_preference: savedData.cuisine_preference ?? '',
          smoking_status: savedData.smoking_status ?? '',
          pregnancy_status: savedData.pregnancy_status ?? '',
        });
        parseHealthGoals(savedData.health_goals);
        parseAllergies(savedData.allergies);
      }
    } catch (err) {
      const detail = err.response?.data?.detail;
      let errorMsg = 'Failed to save profile.';
      if (typeof detail === 'string') {
        errorMsg = detail;
      } else if (Array.isArray(detail)) {
        errorMsg = detail.map((d) => d.msg || d.message || JSON.stringify(d)).join(', ');
      }
      setMessage({ type: 'error', text: errorMsg });
    } finally {
      setSaving(false);
    }
  }

  // Computed BMI
  const bmi =
    form.height_cm && form.weight_kg
      ? (parseFloat(form.weight_kg) / Math.pow(parseFloat(form.height_cm) / 100, 2)).toFixed(1)
      : null;

  function bmiCategory(val) {
    if (!val) return '';
    const n = parseFloat(val);
    if (n < 18.5) return 'Underweight';
    if (n < 25) return 'Normal';
    if (n < 30) return 'Overweight';
    return 'Obese';
  }

  function bmiColor(val) {
    if (!val) return 'var(--text-muted)';
    const n = parseFloat(val);
    if (n < 18.5) return 'var(--accent-amber)';
    if (n < 25) return 'var(--accent-green)';
    if (n < 30) return 'var(--accent-amber)';
    return 'var(--accent-rose)';
  }

  const showPregnancy = form.gender === 'female' || form.gender === 'other';

  if (loading) {
    return (
      <div className="page-container" style={{ textAlign: 'center', paddingTop: '4rem' }}>
        <div className="hp-loading-spinner" />
        <p style={{ color: 'var(--text-primary)', fontWeight: 500, marginTop: 'var(--space-md)' }}>
          Loading your health profile…
        </p>
      </div>
    );
  }

  return (
    <div className="page-container">
      <div className="page-header fade-in">
        <div className="eyebrow-label">Biometrics &amp; Metabolic Baseline</div>
        <h1>Health Profile</h1>
        <p className="page-header-subtitle">
          Curate your physical parameters, metabolic activity, and personalized dietary blueprint.
        </p>
      </div>

      {/* Message banner */}
      {message.text && (
        <div className={`hp-message hp-message--${message.type} fade-in`} id="hp-message">
          <span className="hp-msg-icon">
            {message.type === 'success' ? (
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <polyline points="20 6 9 17 4 12" />
              </svg>
            ) : (
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="12" cy="12" r="10" />
                <line x1="12" y1="8" x2="12" y2="12" />
                <line x1="12" y1="16" x2="12.01" y2="16" />
              </svg>
            )}
          </span>
          <span>{message.text}</span>
        </div>
      )}

      <div className="hp-layout">
        {/* Left: Form */}
        <form className="glass-card hp-form fade-in fade-in-delay-1" onSubmit={handleSubmit} id="health-profile-form">
          <h2 className="hp-form-title">
            {profileExists ? 'Edit Profile' : 'Create Profile'}
          </h2>

          {/* Bio Section */}
          <div className="hp-section">
            <h3 className="hp-section-title">Biometrics</h3>

            <div className="hp-row">
              <div className="hp-field">
                <label htmlFor="hp-age">Age</label>
                <input
                  type="number"
                  id="hp-age"
                  name="age"
                  min="1"
                  max="150"
                  placeholder="e.g. 25"
                  value={form.age}
                  onChange={handleChange}
                />
              </div>
              <div className="hp-field">
                <label htmlFor="hp-gender">Gender</label>
                <select id="hp-gender" name="gender" value={form.gender} onChange={handleChange}>
                  <option value="">Select gender</option>
                  {GENDERS.map((g) => (
                    <option key={g.value} value={g.value}>{g.label}</option>
                  ))}
                </select>
              </div>
            </div>

            <div className="hp-row">
              <div className="hp-field">
                <label htmlFor="hp-height">Height (cm)</label>
                <input
                  type="number"
                  id="hp-height"
                  name="height_cm"
                  min="50"
                  max="260"
                  step="0.1"
                  placeholder="e.g. 175"
                  value={form.height_cm}
                  onChange={handleChange}
                />
              </div>
              <div className="hp-field">
                <label htmlFor="hp-weight">Weight (kg)</label>
                <input
                  type="number"
                  id="hp-weight"
                  name="weight_kg"
                  min="20"
                  max="400"
                  step="0.1"
                  placeholder="e.g. 70"
                  value={form.weight_kg}
                  onChange={handleChange}
                />
              </div>
            </div>

            {bmi && (
              <div className="hp-bmi-inline-badge">
                <span className="hp-bmi-inline-text">
                  Calculated BMI: <strong>{bmi} kg/m²</strong>
                </span>
                <span className="badge hp-bmi-tag" style={{ background: bmiColor(bmi) }}>
                  {bmiCategory(bmi)}
                </span>
              </div>
            )}
          </div>

          {/* Lifestyle & Dietary Section */}
          <div className="hp-section">
            <h3 className="hp-section-title">Lifestyle &amp; Diet</h3>

            <div className="hp-field">
              <label htmlFor="hp-activity">Activity Level</label>
              <div className="hp-activity-grid">
                {ACTIVITY_LEVELS.map((level) => (
                  <button
                    key={level.value}
                    type="button"
                    className={`hp-activity-btn ${form.activity_level === level.value ? 'hp-activity-btn--active' : ''}`}
                    onClick={() => {
                      setForm((prev) => ({ ...prev, activity_level: level.value }));
                      setMessage({ type: '', text: '' });
                    }}
                  >
                    <span className="hp-activity-label">{level.label}</span>
                    <span className="hp-activity-desc">{level.desc}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="hp-row">
              <div className="hp-field">
                <label htmlFor="hp-diet">Dietary Preference</label>
                <select id="hp-diet" name="dietary_preference" value={form.dietary_preference} onChange={handleChange}>
                  <option value="">Select preference</option>
                  {DIETARY_PREFERENCES.map((d) => (
                    <option key={d} value={d}>{d.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}</option>
                  ))}
                </select>
              </div>

              <div className="hp-field">
                <label htmlFor="hp-cuisine">Cuisine Preference</label>
                <select id="hp-cuisine" name="cuisine_preference" value={form.cuisine_preference} onChange={handleChange}>
                  <option value="">Select cuisine</option>
                  {CUISINE_OPTIONS.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
                <span className="hp-field-hint">Used to prioritize local and tailored meal suggestions</span>
              </div>
            </div>

            <div className="hp-row">
              <div className="hp-field">
                <label htmlFor="hp-smoking">Smoking Status</label>
                <select id="hp-smoking" name="smoking_status" value={form.smoking_status} onChange={handleChange}>
                  <option value="">Select status</option>
                  {SMOKING_OPTIONS.map((s) => (
                    <option key={s.value} value={s.value}>{s.label}</option>
                  ))}
                </select>
              </div>

              {showPregnancy && (
                <div className="hp-field fade-in" id="hp-pregnancy-field">
                  <label htmlFor="hp-pregnancy">Pregnancy / Postpartum Status</label>
                  <select id="hp-pregnancy" name="pregnancy_status" value={form.pregnancy_status} onChange={handleChange}>
                    <option value="">Select status</option>
                    {PREGNANCY_OPTIONS.map((p) => (
                      <option key={p.value} value={p.value}>{p.label}</option>
                    ))}
                  </select>
                  <span className="hp-field-hint">Affects folate, iron, and iodine nutritional targets</span>
                </div>
              )}
            </div>
          </div>

          {/* Health Goals Section */}
          <div className="hp-section">
            <h3 className="hp-section-title">Health Goals</h3>
            <div className="hp-field">
              <label>Primary Health Goal</label>
              <div className="hp-goals-grid">
                {HEALTH_GOALS_OPTIONS.map((goal) => (
                  <button
                    key={goal}
                    type="button"
                    className={`hp-chip-btn ${selectedGoal === goal ? 'hp-chip-btn--active' : ''}`}
                    onClick={() => handleGoalSelect(goal)}
                  >
                    <span className="hp-chip-indicator">{selectedGoal === goal ? '✓' : '+'}</span>
                    <span>{goal}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="hp-field" style={{ marginTop: '0.85rem' }}>
              <label htmlFor="hp-goal-notes">Custom Goal Notes (Optional)</label>
              <input
                type="text"
                id="hp-goal-notes"
                name="goal_notes"
                placeholder="e.g. Target 12% body fat, run 5k, improve lipid profile"
                value={goalCustomNote}
                onChange={handleGoalNoteChange}
                maxLength={300}
              />
              <span className="hp-field-hint">Add specific targets or milestones alongside your primary goal</span>
            </div>
          </div>

          {/* Allergies & Intolerances */}
          <div className="hp-section">
            <h3 className="hp-section-title">Allergies &amp; Intolerances</h3>
            <div className="hp-field">
              <label>Select Known Allergies &amp; Intolerances</label>
              <div className="hp-allergies-grid">
                {COMMON_ALLERGIES.map((item) => {
                  const isChecked = selectedAllergies.includes(item);
                  return (
                    <button
                      key={item}
                      type="button"
                      className={`hp-chip-btn ${isChecked ? 'hp-chip-btn--active' : ''}`}
                      onClick={() => toggleAllergy(item)}
                    >
                      <span className="hp-chip-indicator">{isChecked ? '✓' : '+'}</span>
                      <span>{item}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="hp-field" style={{ marginTop: '0.85rem' }}>
              <label htmlFor="hp-custom-allergy">Custom Allergies or Dietary Exclusions</label>
              <div className="hp-custom-input-group">
                <input
                  type="text"
                  id="hp-custom-allergy"
                  placeholder="Type an item and press Enter (e.g. Strawberries, Sulfites)"
                  value={customAllergyInput}
                  onChange={(e) => setCustomAllergyInput(e.target.value)}
                  onKeyDown={handleAddCustomAllergy}
                />
                <button
                  type="button"
                  className="btn btn-secondary hp-add-btn"
                  onClick={handleAddCustomAllergy}
                >
                  Add
                </button>
              </div>

              {selectedAllergies.length > 0 && (
                <div className="hp-active-tags-container">
                  <span className="hp-tags-label">Active exclusions:</span>
                  <div className="hp-tag-list">
                    {selectedAllergies.map((allergy) => (
                      <span key={allergy} className="hp-allergy-tag">
                        {allergy}
                        <button
                          type="button"
                          className="hp-remove-tag-btn"
                          onClick={() => removeAllergy(allergy)}
                          aria-label={`Remove ${allergy}`}
                        >
                          ×
                        </button>
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Medical Conditions */}
          <div className="hp-section">
            <h3 className="hp-section-title">Medical Conditions</h3>
            <div className="hp-field">
              <label htmlFor="hp-medical-conditions">Diagnosed Conditions or Health Notes</label>
              <textarea
                id="hp-medical-conditions"
                name="medical_conditions"
                rows="3"
                placeholder="e.g. Type 2 Diabetes, Hypertension, Hashimoto's Thyroiditis"
                value={form.medical_conditions}
                onChange={handleChange}
                maxLength={500}
              />
              <span className="hp-field-hint">Separate multiple conditions with commas</span>
            </div>
          </div>

          <button
            type="submit"
            className="btn btn-primary hp-submit"
            disabled={saving}
            id="hp-submit-btn"
          >
            {saving ? 'Saving…' : profileExists ? 'Update Profile' : 'Create Profile'}
          </button>
        </form>

        {/* Right: Preview Cards */}
        <div className="hp-sidebar fade-in fade-in-delay-2">
          {/* BMI Card */}
          <div className="glass-card hp-bmi-card" id="hp-bmi-card">
            <h3 className="hp-card-title">BMI Calculator</h3>
            {bmi ? (
              <div className="hp-bmi-content">
                <div className="hp-bmi-value" style={{ color: bmiColor(bmi) }}>
                  {bmi}
                </div>
                <div className="hp-bmi-category" style={{ color: bmiColor(bmi) }}>
                  {bmiCategory(bmi)}
                </div>
                <div className="hp-bmi-bar">
                  <div
                    className="hp-bmi-indicator"
                    style={{
                      left: `${Math.min(Math.max(((parseFloat(bmi) - 15) / 25) * 100, 0), 100)}%`,
                      background: bmiColor(bmi),
                    }}
                  />
                </div>
                <div className="hp-bmi-labels">
                  <span>15</span><span>18.5</span><span>25</span><span>30</span><span>40</span>
                </div>
              </div>
            ) : (
              <p className="hp-card-empty">Enter height and weight to see your BMI</p>
            )}
          </div>

          {/* Profile Summary Card */}
          <div className="glass-card hp-summary-card" id="hp-summary-card">
            <h3 className="hp-card-title">Profile Summary</h3>
            <div className="hp-summary-items">
              <SummaryItem
                icon={
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
                    <line x1="16" y1="2" x2="16" y2="6" />
                    <line x1="8" y1="2" x2="8" y2="6" />
                    <line x1="3" y1="10" x2="21" y2="10" />
                  </svg>
                }
                label="Age"
                value={form.age ? `${form.age} years` : '—'}
              />
              <SummaryItem
                icon={
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                    <circle cx="12" cy="7" r="4" />
                  </svg>
                }
                label="Gender"
                value={form.gender ? form.gender.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()) : '—'}
              />
              <SummaryItem
                icon={
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="12" y1="2" x2="12" y2="22" />
                    <polyline points="19 15 12 22 5 15" />
                    <polyline points="19 9 12 2 5 9" />
                  </svg>
                }
                label="Height"
                value={form.height_cm ? `${form.height_cm} cm` : '—'}
              />
              <SummaryItem
                icon={
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z" />
                    <line x1="7" y1="7" x2="7.01" y2="7" />
                  </svg>
                }
                label="Weight"
                value={form.weight_kg ? `${form.weight_kg} kg` : '—'}
              />
              <SummaryItem
                icon={
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
                  </svg>
                }
                label="Activity"
                value={form.activity_level ? form.activity_level.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()) : '—'}
              />
              <SummaryItem
                icon={
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z" />
                    <path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12" />
                  </svg>
                }
                label="Diet"
                value={form.dietary_preference ? form.dietary_preference.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()) : '—'}
              />
              <SummaryItem
                icon={
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="12" cy="12" r="10" />
                    <line x1="2" y1="12" x2="22" y2="12" />
                    <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" />
                  </svg>
                }
                label="Cuisine"
                value={form.cuisine_preference || '—'}
              />
              <SummaryItem
                icon={
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M18 12h4" />
                    <path d="M18 16h4" />
                    <line x1="2" y1="12" x2="14" y2="12" />
                    <line x1="2" y1="16" x2="14" y2="16" />
                    <rect x="2" y="8" width="12" height="12" rx="1" />
                  </svg>
                }
                label="Smoking"
                value={
                  form.smoking_status
                    ? SMOKING_OPTIONS.find((s) => s.value === form.smoking_status)?.label || form.smoking_status
                    : '—'
                }
              />
              {showPregnancy && form.pregnancy_status && (
                <SummaryItem
                  icon={
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z" />
                    </svg>
                  }
                  label="Pregnancy"
                  value={
                    PREGNANCY_OPTIONS.find((p) => p.value === form.pregnancy_status)?.label || form.pregnancy_status
                  }
                />
              )}
              <SummaryItem
                icon={
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="12" cy="12" r="10" />
                    <line x1="12" y1="8" x2="12" y2="12" />
                    <line x1="12" y1="16" x2="12.01" y2="16" />
                  </svg>
                }
                label="Allergies"
                value={form.allergies || '—'}
              />
              <SummaryItem
                icon={
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <rect x="2" y="7" width="20" height="14" rx="2" ry="2" />
                    <path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16" />
                  </svg>
                }
                label="Conditions"
                value={form.medical_conditions || '—'}
              />
              <SummaryItem
                icon={
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="12" cy="12" r="10" />
                    <circle cx="12" cy="12" r="6" />
                    <circle cx="12" cy="12" r="2" />
                  </svg>
                }
                label="Goals"
                value={form.health_goals || '—'}
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function SummaryItem({ icon, label, value }) {
  return (
    <div className="hp-summary-item">
      <span className="hp-summary-icon" aria-hidden="true">{icon}</span>
      <div className="hp-summary-text-wrap">
        <div className="hp-summary-label">{label}</div>
        <div className="hp-summary-value">{value}</div>
      </div>
    </div>
  );
}
