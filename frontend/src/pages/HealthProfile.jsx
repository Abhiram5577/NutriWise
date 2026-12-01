import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getHealthProfile, createHealthProfile, updateHealthProfile } from '../api/healthProfile';
import { useAuth } from '../context/AuthContext';
import InfoTooltip from '../components/InfoTooltip';
import {
  ACTIVITY_LEVELS,
  DIETARY_PREFERENCES,
  COMMON_ALLERGENS,
  HEALTH_GOALS_OPTIONS,
  GENDERS,
  SMOKING_OPTIONS,
  PREGNANCY_OPTIONS,
  parseHealthGoal,
  combineHealthGoal,
} from '../constants/healthOptions';
import './HealthProfile.css';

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
  const [addingAllergy, setAddingAllergy] = useState(false);
  const [customAllergyInput, setCustomAllergyInput] = useState('');

  const [profileExists, setProfileExists] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState({ type: '', text: '' });

  useEffect(() => {
    loadProfile();
  }, []);

  function parseAllergies(rawStr) {
    if (!rawStr) {
      setSelectedAllergies([]);
      return;
    }
    setSelectedAllergies(
      rawStr.split(',').map((s) => s.trim()).filter(Boolean)
    );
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
      parseAllergies(data.allergies);
      const parsedGoal = parseHealthGoal(data.health_goals);
      setSelectedGoal(parsedGoal.goal);
      setGoalCustomNote(parsedGoal.note);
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

  function handleAddAllergy(e) {
    if (e.key && e.key !== 'Enter') return;
    if (e.preventDefault) e.preventDefault();
    const clean = customAllergyInput.trim();
    if (clean && !selectedAllergies.includes(clean)) {
      const next = [...selectedAllergies, clean];
      setSelectedAllergies(next);
      setForm((f) => ({ ...f, allergies: next.join(', ') }));
    }
    setCustomAllergyInput('');
    setAddingAllergy(false);
  }

  function toggleAllergy(allergy) {
    setSelectedAllergies((prev) => {
      const next = prev.includes(allergy)
        ? prev.filter((a) => a !== allergy)
        : [...prev, allergy];
      setForm((f) => ({ ...f, allergies: next.join(', ') }));
      return next;
    });
    setMessage({ type: '', text: '' });
  }

  function removeAllergy(allergy) {
    setSelectedAllergies((prev) => {
      const next = prev.filter((a) => a !== allergy);
      setForm((f) => ({ ...f, allergies: next.join(', ') }));
      return next;
    });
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
    if (form.gender !== 'female') payload.pregnancy_status = null;
    payload.health_goals = combineHealthGoal(selectedGoal, goalCustomNote);

    try {
      let savedData;
      if (profileExists) {
        savedData = await updateHealthProfile(payload);
        setMessage({ type: 'success', text: 'Health profile updated successfully!' });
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
            setMessage({ type: 'success', text: 'Health profile updated successfully!' });
          } else {
            throw createErr;
          }
        }
      }
      if (savedData) {
        setProfileState(savedData);
        parseAllergies(savedData.allergies);
      }
    } catch (err) {
      setMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to save health profile.',
      });
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="page-container">
        <div className="nw-card widget-loading">
          <div className="widget-loading-inner">
            <div className="widget-spinner" />
            <span>Loading health profile…</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <form className="page-container fade-in" onSubmit={handleSubmit} id="health-profile-form">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Health Profile</h1>
          <p className="page-subtitle">
            Your health details help us give accurate insights and recommendations.
          </p>
        </div>
        <button type="submit" className="btn btn-primary" disabled={saving} id="save-health-profile-btn">
          {saving ? 'Saving…' : 'Save Changes'}
        </button>
      </div>

      {message.text && (
        <div className={`hp-alert hp-alert--${message.type}`} role="status">
          {message.text}
        </div>
      )}

      <div className="hp-grid">
        {/* ── Left Card: Basic Information ── */}
        <div className="nw-card hp-card">
          <div className="hp-card-title">
            <span className="hp-card-icon">📊</span>
            <h2>Basic Information</h2>
          </div>

          <div className="hp-form-rows">
            <div className="hp-field-row">
              <label htmlFor="hp-age">Age</label>
              <input
                id="hp-age"
                type="number"
                name="age"
                min="1"
                max="120"
                placeholder="25"
                value={form.age}
                onChange={handleChange}
                className="hp-input"
              />
            </div>

            <div className="hp-field-row">
              <label htmlFor="hp-gender">Gender</label>
              <select
                id="hp-gender"
                name="gender"
                value={form.gender}
                onChange={handleChange}
                className="hp-input"
              >
                <option value="">Select gender</option>
                {GENDERS.map((g) => (
                  <option key={g.value} value={g.value}>{g.label}</option>
                ))}
              </select>
            </div>

            <div className="hp-field-row">
              <label htmlFor="hp-height">Height</label>
              <div className="hp-unit-input">
                <input
                  id="hp-height"
                  type="number"
                  step="0.1"
                  name="height_cm"
                  placeholder="165"
                  value={form.height_cm}
                  onChange={handleChange}
                  className="hp-input"
                />
                <span className="hp-unit-tag">cm</span>
              </div>
            </div>

            <div className="hp-field-row">
              <label htmlFor="hp-weight">Weight</label>
              <div className="hp-unit-input">
                <input
                  id="hp-weight"
                  type="number"
                  step="0.1"
                  name="weight_kg"
                  placeholder="60"
                  value={form.weight_kg}
                  onChange={handleChange}
                  className="hp-input"
                />
                <span className="hp-unit-tag">kg</span>
              </div>
            </div>

            <div className="hp-field-row">
              <label htmlFor="hp-activity">
                Activity Level
                <InfoTooltip
                  title="Activity level impact"
                  text="Adjusts your daily calorie target (TDEE multiplier) and physical workload nutrient needs."
                />
              </label>
              <select
                id="hp-activity"
                name="activity_level"
                value={form.activity_level}
                onChange={handleChange}
                className="hp-input"
              >
                <option value="">Select activity level</option>
                {ACTIVITY_LEVELS.map((a) => (
                  <option key={a.value} value={a.value}>{a.label}</option>
                ))}
              </select>
            </div>

            <div className="hp-field-row">
              <label htmlFor="hp-smoking">Smoking Status</label>
              <select
                id="hp-smoking"
                name="smoking_status"
                value={form.smoking_status}
                onChange={handleChange}
                className="hp-input"
              >
                <option value="">Select status</option>
                {SMOKING_OPTIONS.map((s) => (
                  <option key={s.value} value={s.value}>{s.label}</option>
                ))}
              </select>
            </div>

            {form.gender === 'female' && (
              <div className="hp-field-row">
                <label htmlFor="hp-pregnancy">Pregnancy / Lactation</label>
                <select
                  id="hp-pregnancy"
                  name="pregnancy_status"
                  value={form.pregnancy_status}
                  onChange={handleChange}
                  className="hp-input"
                >
                  <option value="">Select status</option>
                  {PREGNANCY_OPTIONS.map((p) => (
                    <option key={p.value} value={p.value}>{p.label}</option>
                  ))}
                </select>
              </div>
            )}
          </div>
        </div>

        {/* ── Right Card: Health & Lifestyle ── */}
        <div className="nw-card hp-card">
          <div className="hp-card-title">
            <span className="hp-card-icon">💚</span>
            <h2>Health &amp; Lifestyle</h2>
          </div>

          <div className="hp-form-rows">
            <div className="hp-field-row">
              <label htmlFor="hp-diet">
                Dietary Preference
                <InfoTooltip
                  title="Dietary preference filtering"
                  text="Filters Food Recommendations and 7-Day Meal Plans automatically to match your eating pattern."
                />
              </label>
              <select
                id="hp-diet"
                name="dietary_preference"
                value={form.dietary_preference}
                onChange={handleChange}
                className="hp-input"
              >
                <option value="">Select preference</option>
                {DIETARY_PREFERENCES.map((d) => (
                  <option key={d.value} value={d.value}>{d.label}</option>
                ))}
                {form.dietary_preference &&
                  !DIETARY_PREFERENCES.some((d) => d.value === form.dietary_preference) && (
                    <option value={form.dietary_preference}>{form.dietary_preference}</option>
                  )}
              </select>
            </div>

            <div className="hp-field-row hp-field-row--top">
              <label>
                Food Allergies
                <InfoTooltip
                  title="Allergy exclusion rules"
                  text="Selected allergens are strictly excluded from all Meal Planner suggestions, swaps, and Food Recommendations."
                />
              </label>
              <div className="hp-allergy-box">
                {selectedAllergies.map((alg) => (
                  <span key={alg} className="hp-allergy-chip">
                    {alg}
                    <button
                      type="button"
                      className="hp-allergy-remove"
                      onClick={() => removeAllergy(alg)}
                      aria-label={`Remove ${alg}`}
                    >
                      ×
                    </button>
                  </span>
                ))}

                {addingAllergy ? (
                  <input
                    type="text"
                    className="hp-allergy-inline-input"
                    placeholder="Type & Enter"
                    value={customAllergyInput}
                    onChange={(e) => setCustomAllergyInput(e.target.value)}
                    onKeyDown={handleAddAllergy}
                    onBlur={() => {
                      if (customAllergyInput.trim()) handleAddAllergy({});
                      else setAddingAllergy(false);
                    }}
                    autoFocus
                  />
                ) : (
                  <button
                    type="button"
                    className="hp-add-chip-btn"
                    onClick={() => setAddingAllergy(true)}
                  >
                    + Custom
                  </button>
                )}

                <div className="hp-allergy-presets" role="group" aria-label="Common allergens">
                  {COMMON_ALLERGENS.map((alg) => {
                    const active = selectedAllergies.includes(alg);
                    return (
                      <button
                        key={alg}
                        type="button"
                        className={`hp-preset-chip ${active ? 'active' : ''}`}
                        onClick={() => toggleAllergy(alg)}
                        aria-pressed={active}
                      >
                        {active ? `✓ ${alg}` : `+ ${alg}`}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            <div className="hp-field-row hp-field-row--top">
              <label htmlFor="hp-goal">Health Goal</label>
              <div className="hp-goal-stack">
                <select
                  id="hp-goal"
                  value={selectedGoal}
                  onChange={(e) => {
                    setSelectedGoal(e.target.value);
                    setMessage({ type: '', text: '' });
                  }}
                  className="hp-input"
                >
                  <option value="">Select health goal</option>
                  {HEALTH_GOALS_OPTIONS.map((g) => (
                    <option key={g} value={g}>{g}</option>
                  ))}
                </select>
                <input
                  id="hp-goal-note"
                  type="text"
                  className="hp-input"
                  placeholder="Optional focus note (e.g., boost iron & energy)"
                  value={goalCustomNote}
                  onChange={(e) => {
                    setGoalCustomNote(e.target.value);
                    setMessage({ type: '', text: '' });
                  }}
                />
              </div>
            </div>

            <div className="hp-field-row">
              <label htmlFor="hp-conditions">Medical Conditions</label>
              <input
                id="hp-conditions"
                type="text"
                name="medical_conditions"
                placeholder="None or specify (e.g., Anemia, Thyroid)"
                value={form.medical_conditions}
                onChange={handleChange}
                className="hp-input"
              />
            </div>

            <div className="hp-field-row">
              <label htmlFor="hp-cuisine">Preferred Cuisine</label>
              <input
                id="hp-cuisine"
                type="text"
                name="cuisine_preference"
                placeholder="e.g., Indian, Mediterranean"
                value={form.cuisine_preference}
                onChange={handleChange}
                className="hp-input"
              />
            </div>
          </div>
        </div>
      </div>
    </form>
  );
}
