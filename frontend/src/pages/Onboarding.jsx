/**
 * Onboarding — multi-step guided setup for new NutriWise users.
 * Enforces minimum required baseline (Age, Gender, Height, Weight, Dietary Preference, Primary Health Goal)
 * while allowing optional lifestyle, cuisine, allergy, and medical details.
 */
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createHealthProfile, updateHealthProfile } from '../api/healthProfile';
import { useAuth } from '../context/AuthContext';
import { LeafLogo } from '../components/Navbar';
import InfoTooltip from '../components/InfoTooltip';
import {
  DIETARY_PREFERENCES,
  COMMON_ALLERGENS,
  HEALTH_GOALS_OPTIONS,
  ACTIVITY_LEVELS,
  GENDERS,
  SMOKING_OPTIONS,
  PREGNANCY_OPTIONS,
  CUISINE_OPTIONS,
  combineHealthGoal,
} from '../constants/healthOptions';
import './Onboarding.css';

const STEPS = [
  { id: 1, short: 'Biometrics', title: 'Physical Baseline', subtitle: 'Your measurements power personalized calorie and BMI targets.' },
  { id: 2, short: 'Diet & Goals', title: 'Diet & Health Goals', subtitle: 'Choose your eating pattern and primary wellness objective.' },
  { id: 3, short: 'Lifestyle', title: 'Lifestyle & Cuisine', subtitle: 'Optional context to fine-tune energy and local meal ideas.' },
  { id: 4, short: 'Allergies', title: 'Allergies & Medical Context', subtitle: 'Optional exclusions so every recommendation stays safe.' },
];

export default function Onboarding() {
  const navigate = useNavigate();
  const { setProfileState } = useAuth();

  const [step, setStep] = useState(1);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const [form, setForm] = useState({
    age: '',
    gender: '',
    height_cm: '',
    weight_kg: '',
    dietary_preference: '',
    activity_level: '',
    cuisine_preference: '',
    smoking_status: '',
    pregnancy_status: '',
    medical_conditions: '',
  });

  const [selectedGoal, setSelectedGoal] = useState('');
  const [goalCustomNote, setGoalCustomNote] = useState('');
  const [selectedAllergies, setSelectedAllergies] = useState([]);
  const [customAllergyInput, setCustomAllergyInput] = useState('');

  const showPregnancy = form.gender === 'female' || form.gender === 'other';

  const bmi =
    form.height_cm && form.weight_kg
      ? (parseFloat(form.weight_kg) / Math.pow(parseFloat(form.height_cm) / 100, 2)).toFixed(1)
      : null;

  function handleChange(e) {
    const { name, value } = e.target;
    setForm((prev) => {
      const next = { ...prev, [name]: value };
      if (name === 'gender' && value !== 'female' && value !== 'other') {
        next.pregnancy_status = '';
      }
      return next;
    });
    setError('');
  }

  function validateStep(currentStep) {
    if (currentStep === 1) {
      const ageNum = parseInt(form.age, 10);
      const heightNum = parseFloat(form.height_cm);
      const weightNum = parseFloat(form.weight_kg);

      if (!form.age || Number.isNaN(ageNum) || ageNum < 1 || ageNum > 120) {
        return 'Please enter a valid age between 1 and 120.';
      }
      if (!form.gender) {
        return 'Please select your gender.';
      }
      if (!form.height_cm || Number.isNaN(heightNum) || heightNum < 50 || heightNum > 260) {
        return 'Please enter a valid height between 50 cm and 260 cm.';
      }
      if (!form.weight_kg || Number.isNaN(weightNum) || weightNum < 20 || weightNum > 400) {
        return 'Please enter a valid weight between 20 kg and 400 kg.';
      }
    }

    if (currentStep === 2) {
      if (!form.dietary_preference) {
        return 'Please select a dietary preference.';
      }
      if (!selectedGoal) {
        return 'Please select at least one primary health goal.';
      }
    }

    return '';
  }

  function handleNext() {
    const validationError = validateStep(step);
    if (validationError) {
      setError(validationError);
      return;
    }
    setError('');
    setStep((s) => Math.min(s + 1, STEPS.length));
  }

  function handleBack() {
    setError('');
    setStep((s) => Math.max(s - 1, 1));
  }

  function toggleAllergy(allergy) {
    setSelectedAllergies((prev) =>
      prev.includes(allergy) ? prev.filter((a) => a !== allergy) : [...prev, allergy]
    );
  }

  function handleAddCustomAllergy(e) {
    if (e.key && e.key !== 'Enter') return;
    if (e.preventDefault) e.preventDefault();
    const clean = customAllergyInput.trim();
    if (!clean) return;
    if (!selectedAllergies.includes(clean)) {
      setSelectedAllergies((prev) => [...prev, clean]);
    }
    setCustomAllergyInput('');
  }

  async function handleComplete(e) {
    e.preventDefault();
    const err1 = validateStep(1);
    if (err1) {
      setStep(1);
      setError(err1);
      return;
    }
    const err2 = validateStep(2);
    if (err2) {
      setStep(2);
      setError(err2);
      return;
    }

    setSaving(true);
    setError('');

    const payload = {
      age: parseInt(form.age, 10),
      gender: form.gender,
      height_cm: parseFloat(form.height_cm),
      weight_kg: parseFloat(form.weight_kg),
      dietary_preference: form.dietary_preference,
      health_goals: combineHealthGoal(selectedGoal, goalCustomNote),
      activity_level: form.activity_level || null,
      cuisine_preference: form.cuisine_preference || null,
      smoking_status: form.smoking_status || null,
      pregnancy_status: showPregnancy ? (form.pregnancy_status || null) : null,
      allergies: selectedAllergies.length > 0 ? selectedAllergies.join(', ') : null,
      medical_conditions: form.medical_conditions.trim() || null,
    };

    try {
      let savedData;
      try {
        savedData = await createHealthProfile(payload);
      } catch (createErr) {
        if (createErr.response?.status === 409) {
          savedData = await updateHealthProfile(payload);
        } else {
          throw createErr;
        }
      }
      setProfileState(savedData);
      navigate('/dashboard', { replace: true });
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(typeof detail === 'string' ? detail : 'Failed to save your profile. Please try again.');
    } finally {
      setSaving(false);
    }
  }

  const currentStepMeta = STEPS[step - 1];
  const progressPercent = (step / STEPS.length) * 100;

  return (
    <div className="ob-shell">
      <div className="onboarding-wrapper fade-in">
        <div className="ob-brand-header">
          <div className="ob-brand-row">
            <LeafLogo size={32} />
            <span className="ob-brand-wordmark">NutriWise</span>
          </div>
          <p className="ob-brand-tagline">Quick personalized setup before your first assessment</p>
        </div>

        <div className="nw-card onboarding-card">
          {/* Stepper Pills & Progress Track */}
          <div className="onboarding-progress-header">
            <div className="ob-stepper-pills">
              {STEPS.map((s) => (
                <div
                  key={s.id}
                  className={`ob-stepper-pill ${s.id === step ? 'active' : s.id < step ? 'done' : ''}`}
                >
                  <span className="ob-stepper-num">{s.id < step ? '✓' : s.id}</span>
                  <span>{s.short}</span>
                </div>
              ))}
            </div>
            <div
              className="onboarding-progress-track"
              role="progressbar"
              aria-valuenow={progressPercent}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <div className="onboarding-progress-fill" style={{ width: `${progressPercent}%` }} />
            </div>
          </div>

          <div className="onboarding-title-block">
            <h1 className="onboarding-title">{currentStepMeta.title}</h1>
            <p className="onboarding-subtitle">{currentStepMeta.subtitle}</p>
          </div>

          {error && (
            <div className="onboarding-error" id="onboarding-error" role="alert">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="12" r="10" />
                <line x1="12" y1="8" x2="12" y2="12" />
                <line x1="12" y1="16" x2="12.01" y2="16" />
              </svg>
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={(e) => e.preventDefault()}>
            {/* Step 1: Biometrics (Required) */}
            {step === 1 && (
              <div className="onboarding-step-content fade-in">
                <div className="onboarding-row">
                  <div className="onboarding-field">
                    <label htmlFor="ob-age">Age <span className="req-mark">*</span></label>
                    <input
                      type="number"
                      id="ob-age"
                      name="age"
                      min="1"
                      max="120"
                      placeholder="e.g. 28"
                      value={form.age}
                      onChange={handleChange}
                    />
                  </div>
                  <div className="onboarding-field">
                    <label htmlFor="ob-gender">Gender <span className="req-mark">*</span></label>
                    <select id="ob-gender" name="gender" value={form.gender} onChange={handleChange}>
                      <option value="">Select gender</option>
                      {GENDERS.map((g) => (
                        <option key={g.value} value={g.value}>{g.label}</option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="onboarding-row">
                  <div className="onboarding-field">
                    <label htmlFor="ob-height">Height (cm) <span className="req-mark">*</span></label>
                    <input
                      type="number"
                      id="ob-height"
                      name="height_cm"
                      min="50"
                      max="260"
                      step="0.1"
                      placeholder="e.g. 172"
                      value={form.height_cm}
                      onChange={handleChange}
                    />
                  </div>
                  <div className="onboarding-field">
                    <label htmlFor="ob-weight">Weight (kg) <span className="req-mark">*</span></label>
                    <input
                      type="number"
                      id="ob-weight"
                      name="weight_kg"
                      min="20"
                      max="400"
                      step="0.1"
                      placeholder="e.g. 68"
                      value={form.weight_kg}
                      onChange={handleChange}
                    />
                  </div>
                </div>

                {bmi && (
                  <div className="onboarding-bmi-preview">
                    <span>Estimated BMI</span>
                    <strong>{bmi} kg/m²</strong>
                  </div>
                )}
              </div>
            )}

            {/* Step 2: Diet & Goals (Required) */}
            {step === 2 && (
              <div className="onboarding-step-content fade-in">
                <div className="onboarding-field">
                  <label htmlFor="ob-diet">
                    Dietary Preference <span className="req-mark">*</span>
                    <InfoTooltip
                      title="Dietary preference filtering"
                      text="Determines which whole foods and meal recipes appear in your 7-Day Meal Planner and Food Recommendations."
                    />
                  </label>
                  <select id="ob-diet" name="dietary_preference" value={form.dietary_preference} onChange={handleChange}>
                    <option value="">Select preference</option>
                    {DIETARY_PREFERENCES.map((d) => (
                      <option key={d.value} value={d.value}>
                        {d.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="onboarding-field">
                  <label>Primary Health Goal <span className="req-mark">*</span></label>
                  <div className="onboarding-chip-grid">
                    {HEALTH_GOALS_OPTIONS.map((goal) => (
                      <button
                        key={goal}
                        type="button"
                        className={`onboarding-chip ${selectedGoal === goal ? 'onboarding-chip--active' : ''}`}
                        onClick={() => {
                          setSelectedGoal(goal);
                          setError('');
                        }}
                      >
                        <span>{selectedGoal === goal ? '✓' : '+'}</span>
                        <span>{goal}</span>
                      </button>
                    ))}
                  </div>
                </div>

                <div className="onboarding-field">
                  <label htmlFor="ob-goal-notes">Custom Goal Notes (Optional)</label>
                  <input
                    type="text"
                    id="ob-goal-notes"
                    placeholder="e.g. Improve energy levels, target 5km run"
                    value={goalCustomNote}
                    onChange={(e) => setGoalCustomNote(e.target.value)}
                    maxLength={300}
                  />
                </div>
              </div>
            )}

            {/* Step 3: Lifestyle & Cuisine (Optional) */}
            {step === 3 && (
              <div className="onboarding-step-content fade-in">
                <div className="onboarding-field">
                  <label>
                    Activity Level (Optional)
                    <InfoTooltip
                      title="Activity level impact"
                      text="Adjusts your daily calorie target (TDEE) and protein/micronutrient requirements."
                    />
                  </label>
                  <div className="onboarding-activity-grid">
                    {ACTIVITY_LEVELS.map((level) => (
                      <button
                        key={level.value}
                        type="button"
                        className={`onboarding-activity-btn ${form.activity_level === level.value ? 'onboarding-activity-btn--active' : ''}`}
                        onClick={() =>
                          setForm((prev) => ({
                            ...prev,
                            activity_level: prev.activity_level === level.value ? '' : level.value,
                          }))
                        }
                      >
                        <span className="onboarding-activity-label">{level.shortLabel}</span>
                        <span className="onboarding-activity-desc">{level.desc}</span>
                      </button>
                    ))}
                  </div>
                </div>

                <div className="onboarding-row">
                  <div className="onboarding-field">
                    <label htmlFor="ob-cuisine">Cuisine Preference (Optional)</label>
                    <select id="ob-cuisine" name="cuisine_preference" value={form.cuisine_preference} onChange={handleChange}>
                      <option value="">Select cuisine</option>
                      {CUISINE_OPTIONS.map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                  </div>

                  <div className="onboarding-field">
                    <label htmlFor="ob-smoking">Smoking Status (Optional)</label>
                    <select id="ob-smoking" name="smoking_status" value={form.smoking_status} onChange={handleChange}>
                      <option value="">Select status</option>
                      {SMOKING_OPTIONS.map((s) => (
                        <option key={s.value} value={s.value}>{s.label}</option>
                      ))}
                    </select>
                  </div>
                </div>

                {showPregnancy && (
                  <div className="onboarding-field">
                    <label htmlFor="ob-pregnancy">Pregnancy / Postpartum Status (Optional)</label>
                    <select id="ob-pregnancy" name="pregnancy_status" value={form.pregnancy_status} onChange={handleChange}>
                      <option value="">Select status</option>
                      {PREGNANCY_OPTIONS.map((p) => (
                        <option key={p.value} value={p.value}>{p.label}</option>
                      ))}
                    </select>
                  </div>
                )}
              </div>
            )}

            {/* Step 4: Allergies & Medical Notes (Optional) */}
            {step === 4 && (
              <div className="onboarding-step-content fade-in">
                <div className="onboarding-field">
                  <label>
                    Allergies &amp; Intolerances (Optional)
                    <InfoTooltip
                      title="Allergy exclusion rules"
                      text="Selected allergens are strictly excluded from all generated meal plans and food recommendations."
                    />
                  </label>
                  <div className="onboarding-chip-grid">
                    {COMMON_ALLERGENS.map((item) => {
                      const active = selectedAllergies.includes(item);
                      return (
                        <button
                          key={item}
                          type="button"
                          className={`onboarding-chip ${active ? 'onboarding-chip--active' : ''}`}
                          onClick={() => toggleAllergy(item)}
                        >
                          <span>{active ? '✓' : '+'}</span>
                          <span>{item}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="onboarding-field">
                  <label htmlFor="ob-custom-allergy">Custom Exclusions (Optional)</label>
                  <div className="onboarding-custom-row">
                    <input
                      type="text"
                      id="ob-custom-allergy"
                      placeholder="Type an item and press Enter"
                      value={customAllergyInput}
                      onChange={(e) => setCustomAllergyInput(e.target.value)}
                      onKeyDown={handleAddCustomAllergy}
                    />
                    <button type="button" className="btn btn-secondary" onClick={handleAddCustomAllergy}>
                      Add
                    </button>
                  </div>
                  {selectedAllergies.length > 0 && (
                    <div className="onboarding-tag-list">
                      {selectedAllergies.map((a) => (
                        <span key={a} className="onboarding-tag">
                          {a}
                          <button type="button" onClick={() => toggleAllergy(a)} aria-label={`Remove ${a}`}>×</button>
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="onboarding-field">
                  <label htmlFor="ob-medical">Medical Conditions (Optional)</label>
                  <textarea
                    id="ob-medical"
                    name="medical_conditions"
                    rows="3"
                    placeholder="e.g. Type 2 Diabetes, Thyroid, Anemia (you can also update this later)"
                    value={form.medical_conditions}
                    onChange={handleChange}
                    maxLength={500}
                  />
                </div>
              </div>
            )}

            {/* Navigation Footer */}
            <div className="onboarding-actions">
              {step > 1 ? (
                <button type="button" className="btn btn-secondary onboarding-back-btn" onClick={handleBack} disabled={saving}>
                  Back
                </button>
              ) : (
                <div />
              )}

              <div className="onboarding-actions-right">
                {step === 3 && (
                  <button
                    type="button"
                    key="skip-step-3"
                    className="btn btn-secondary onboarding-skip-btn"
                    onClick={handleNext}
                    id="onboarding-skip-btn"
                  >
                    Skip
                  </button>
                )}

                {step < STEPS.length ? (
                  <button
                    type="button"
                    key="proceed-btn"
                    className="btn btn-primary onboarding-next-btn"
                    onClick={handleNext}
                    id="onboarding-proceed-btn"
                  >
                    Continue →
                  </button>
                ) : (
                  <button
                    type="button"
                    key="complete-btn"
                    className="btn btn-primary onboarding-next-btn"
                    onClick={handleComplete}
                    disabled={saving}
                    id="onboarding-complete-btn"
                  >
                    {saving ? 'Saving Profile…' : 'Complete Setup & Go to Dashboard'}
                  </button>
                )}
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
