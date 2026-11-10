import { useState, useEffect } from 'react';
import { mealPlansApi } from '../api/mealPlans';
import { recipesApi } from '../api/recipes';
import './MealPlanner.css';

export default function MealPlanner() {
  const [currentPlan, setCurrentPlan] = useState(null);
  const [selectedDayIndex, setSelectedDayIndex] = useState(0);
  const [selectedRecipe, setSelectedRecipe] = useState(null);
  const [recipeModalOpen, setRecipeModalOpen] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    loadMealPlan();
  }, []);

  const loadMealPlan = async () => {
    try {
      setLoading(true);
      setError(null);
      const plan = await mealPlansApi.getCurrent();
      setCurrentPlan(plan);
    } catch (err) {
      setError('Could not load active meal plan.');
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateNewPlan = async () => {
    try {
      setGenerating(true);
      setError(null);
      const newPlan = await mealPlansApi.generate({});
      setCurrentPlan(newPlan);
      setSelectedDayIndex(0);
    } catch (err) {
      setError('Failed to generate a new meal plan. Please check your network and try again.');
    } finally {
      setGenerating(false);
    }
  };

  const openRecipeDetails = async (recipeId, fallbackTitle) => {
    try {
      if (recipeId) {
        const recipe = await recipesApi.getById(recipeId);
        setSelectedRecipe(recipe);
      } else {
        const results = await recipesApi.search({ q: fallbackTitle });
        setSelectedRecipe(results && results.length > 0 ? results[0] : null);
      }
      setRecipeModalOpen(true);
    } catch (err) {
      console.error('Error fetching recipe', err);
    }
  };

  const currentDay = currentPlan?.days?.[selectedDayIndex];

  return (
    <div className="meal-planner-container">
      <div className="meal-planner-header">
        <div>
          <span className="eyebrow-label">Clinical Dietary Guidance</span>
          <h2 className="section-title">7-Day Personalized Meal Planner</h2>
          <p className="section-subtitle">
            Tailored daily breakfast, lunch, dinner, and snack suggestions formulated to address your specific deficiency risks.
          </p>
        </div>
        <button
          className="btn btn-primary generate-plan-btn"
          onClick={handleGenerateNewPlan}
          disabled={generating}
        >
          {generating ? 'Formulating Plan…' : '⚡ Generate 7-Day Plan'}
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <div className="loading-state">
          <span>⏳</span> Loading your personalized meal schedule…
        </div>
      ) : !currentPlan ? (
        <div className="empty-plan-card">
          <span className="empty-icon">🥗</span>
          <h3>No Active 7-Day Meal Plan Found</h3>
          <p>
            Generate a personalized schedule targeting your nutritional deficiencies with tailored portions and recipes.
          </p>
          <button className="btn btn-primary" onClick={handleGenerateNewPlan} disabled={generating}>
            {generating ? 'Formulating…' : 'Generate My First 7-Day Plan'}
          </button>
        </div>
      ) : (
        <div className="meal-plan-active-view">
          {/* Plan Meta Banner */}
          <div className="plan-meta-banner">
            <div className="plan-meta-chip">
              <strong>Diet:</strong> {currentPlan.dietary_preference || 'Omnivore'}
            </div>
            <div className="plan-meta-chip">
              <strong>Allergies:</strong> {currentPlan.allergies || 'None declared'}
            </div>
            <div className="plan-meta-chip">
              <strong>Target Deficiencies:</strong>{' '}
              {Array.isArray(currentPlan.target_deficiencies)
                ? currentPlan.target_deficiencies.join(', ')
                : 'Balanced'}
            </div>
          </div>

          {/* Day Navigation Tabs */}
          <div className="day-selector-tabs">
            {currentPlan.days?.map((day, idx) => (
              <button
                key={day.day_number}
                className={`day-tab-btn ${selectedDayIndex === idx ? 'active' : ''}`}
                onClick={() => setSelectedDayIndex(idx)}
              >
                <span className="day-name">{day.day_name}</span>
                <span className="day-number">Day {day.day_number}</span>
              </button>
            ))}
          </div>

          {/* Current Day Meal Cards */}
          {currentDay && (
            <div className="daily-meals-grid">
              {['breakfast', 'lunch', 'dinner', 'snack'].map((mealType) => {
                const meal = currentDay[mealType];
                if (!meal) return null;
                const emojiMap = { breakfast: '🌅', lunch: '☀️', dinner: '🌙', snack: '🍎' };
                return (
                  <div key={mealType} className="meal-card">
                    <div className="meal-card-header">
                      <span className="meal-type-badge">
                        {emojiMap[mealType]} {mealType.toUpperCase()}
                      </span>
                      <span className="meal-calories">{meal.calories} kcal</span>
                    </div>
                    <h4 className="meal-title">{meal.name}</h4>
                    <p className="meal-portion"><strong>Portion:</strong> {meal.portion}</p>

                    {meal.superfood_addition && (
                      <div className="superfood-pill">
                        ✨ <strong>Superfood Boost:</strong> {meal.superfood_addition.name} ({meal.superfood_addition.serving}) — {meal.superfood_addition.reason}
                      </div>
                    )}

                    <div className="meal-card-actions">
                      <button
                        className="btn-recipe-link"
                        onClick={() => openRecipeDetails(meal.recipe_id, meal.name)}
                      >
                        📖 View Recipe &amp; Instructions
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Recipe Modal */}
      {recipeModalOpen && selectedRecipe && (
        <div className="recipe-modal-backdrop" onClick={() => setRecipeModalOpen(false)}>
          <div className="recipe-modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="recipe-modal-header">
              <div>
                <span className="recipe-cuisine-badge">{selectedRecipe.cuisine || 'Healthy'} Cuisine</span>
                <h3>{selectedRecipe.title}</h3>
              </div>
              <button className="recipe-modal-close" onClick={() => setRecipeModalOpen(false)}>
                ✕
              </button>
            </div>

            <div className="recipe-meta-row">
              <span>⏱️ Prep: {selectedRecipe.prep_time_minutes || 15} mins</span>
              <span>🍳 Cook: {selectedRecipe.cook_time_minutes || 20} mins</span>
              <span>🔥 Calories: {selectedRecipe.calories_per_serving || 400} kcal</span>
            </div>

            {selectedRecipe.deficiency_benefit && (
              <div className="recipe-benefit-box">
                💡 <strong>Nutritional Benefit:</strong> {selectedRecipe.deficiency_benefit}
              </div>
            )}

            <div className="recipe-body-grid">
              <div className="recipe-ingredients-pane">
                <h4>Ingredients</h4>
                <ul>
                  {selectedRecipe.ingredients?.map((ing, i) => (
                    <li key={i}>{ing}</li>
                  ))}
                </ul>
              </div>

              <div className="recipe-instructions-pane">
                <h4>Preparation Instructions</h4>
                <div className="instructions-text">
                  {selectedRecipe.instructions?.split('\n').map((step, i) => (
                    <p key={i}>{step}</p>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

