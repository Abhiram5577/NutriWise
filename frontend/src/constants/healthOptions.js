export const DIETARY_PREFERENCES = [
  { value: 'omnivore', label: 'Omnivore' },
  { value: 'vegetarian', label: 'Vegetarian' },
  { value: 'eggetarian', label: 'Eggetarian' },
  { value: 'vegan', label: 'Vegan' },
  { value: 'pescatarian', label: 'Pescatarian' },
  { value: 'keto', label: 'Keto' },
  { value: 'paleo', label: 'Paleo' },
];

export const COMMON_ALLERGENS = [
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

export const HEALTH_GOALS_OPTIONS = [
  'Improve nutrient intake',
  'Weight Loss',
  'Weight Gain',
  'Muscle Building',
  'Maintaining Weight',
  'General Wellness',
];

export const ACTIVITY_LEVELS = [
  { value: 'sedentary', label: 'Sedentary (Little or no exercise)', shortLabel: 'Sedentary', desc: 'Little or no exercise' },
  { value: 'light', label: 'Light (1–3 days/week)', shortLabel: 'Light', desc: '1–3 days/week' },
  { value: 'moderate', label: 'Moderate (3–5 days/week)', shortLabel: 'Moderate', desc: '3–5 days/week' },
  { value: 'active', label: 'Active (6–7 days/week)', shortLabel: 'Active', desc: '6–7 days/week' },
  { value: 'very_active', label: 'Very Active (Intense daily)', shortLabel: 'Very Active', desc: 'Intense daily exercise' },
];

export const GENDERS = [
  { value: 'female', label: 'Female' },
  { value: 'male', label: 'Male' },
  { value: 'other', label: 'Other' },
  { value: 'prefer_not_to_say', label: 'Prefer not to say' },
];

export const SMOKING_OPTIONS = [
  { value: 'non_smoker', label: 'Non-Smoker' },
  { value: 'former_smoker', label: 'Former Smoker' },
  { value: 'occasional', label: 'Occasional Smoker' },
  { value: 'regular', label: 'Regular Smoker' },
];

export const PREGNANCY_OPTIONS = [
  { value: 'not_pregnant', label: 'Not Pregnant' },
  { value: 'pregnant_first_trimester', label: 'Pregnant (1st Trimester)' },
  { value: 'pregnant_second_trimester', label: 'Pregnant (2nd Trimester)' },
  { value: 'pregnant_third_trimester', label: 'Pregnant (3rd Trimester)' },
  { value: 'postpartum_lactating', label: 'Postpartum / Breastfeeding' },
];

export const CUISINE_OPTIONS = [
  'Any / Diverse',
  'Indian',
  'Mediterranean',
  'Asian',
  'Mexican',
  'Italian',
  'Middle Eastern',
  'American',
];

export function parseHealthGoal(rawGoal) {
  if (!rawGoal || typeof rawGoal !== 'string') {
    return { goal: '', note: '' };
  }
  const sepIdx = rawGoal.indexOf(';');
  if (sepIdx !== -1) {
    const first = rawGoal.slice(0, sepIdx).trim();
    const rest = rawGoal.slice(sepIdx + 1).trim();
    if (HEALTH_GOALS_OPTIONS.includes(first)) {
      return { goal: first, note: rest };
    }
    return { goal: '', note: rawGoal.trim() };
  }
  if (HEALTH_GOALS_OPTIONS.includes(rawGoal.trim())) {
    return { goal: rawGoal.trim(), note: '' };
  }
  return { goal: '', note: rawGoal.trim() };
}

export function combineHealthGoal(goal, note) {
  const cleanGoal = (goal || '').trim();
  const cleanNote = (note || '').trim();
  if (cleanGoal && cleanNote) return `${cleanGoal}; ${cleanNote}`;
  return cleanGoal || cleanNote || null;
}
