/**
 * RecipeModal — full-screen overlay showing recipe details for a meal plan item.
 */
import { useState, useEffect } from 'react';
import { getRecipeForMeal } from '../../api/recipes';

const DIET_HIERARCHY = ['vegan', 'vegetarian', 'eggetarian', 'pescatarian', 'non_vegetarian'];
const ALLERGEN_FREE_TAGS = new Set(['dairy_free', 'gluten_free', 'nut_free']);

function formatRecipeBadges(tags) {
  if (!Array.isArray(tags) || tags.length === 0) return [];
  const lower = new Set(tags.map((t) => String(t).toLowerCase()));
  const out = [];
  const strictest = DIET_HIERARCHY.find((d) => lower.has(d));
  if (strictest) {
    out.push(
      strictest === 'non_vegetarian'
        ? 'Non-Vegetarian'
        : strictest.charAt(0).toUpperCase() + strictest.slice(1)
    );
  }
  tags.forEach((t) => {
    const k = String(t).toLowerCase();
    if (ALLERGEN_FREE_TAGS.has(k)) {
      out.push(
        k.split('_').map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join('-')
      );
    }
  });
  return out;
}

export default function RecipeModal({ itemId, mealName, onClose }) {
  const [recipe, setRecipe] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!itemId) return;
    setLoading(true);
    getRecipeForMeal(itemId)
      .then((data) => {
        const r = Array.isArray(data?.recipes) ? data.recipes[0] : data?.recipe || data;
        setRecipe(r || null);
      })
      .catch(() => setError('Could not load recipe.'))
      .finally(() => setLoading(false));
  }, [itemId]);

  function handleBackdrop(e) {
    if (e.target === e.currentTarget) onClose();
  }

  return (
    <div className="recipe-modal-overlay" onClick={handleBackdrop} role="dialog" aria-modal="true" aria-label={`Recipe for ${mealName}`}>
      <div className="recipe-modal-box">
        <button className="recipe-modal-close" onClick={onClose} aria-label="Close recipe">✕</button>

        {loading && (
          <div className="widget-loading-inner" style={{ minHeight: 200 }}>
            <div className="widget-spinner" />
            <span>Loading recipe…</span>
          </div>
        )}
        {error && <div className="widget-error">{error}</div>}

        {!loading && !error && !recipe && (
          <div className="widget-empty">
            <div className="widget-empty-icon">🍳</div>
            <p className="widget-empty-text">No recipe found for this meal.</p>
          </div>
        )}

        {!loading && !error && recipe && (
          <>
            <div className="recipe-modal-header">
              {recipe.image_url && (
                <img src={recipe.image_url} alt={recipe.title} className="recipe-modal-img" loading="lazy" />
              )}
              <div className="recipe-modal-meta">
                <span className={`recipe-source-badge ${recipe.source === 'themealdb' ? 'recipe-source-badge--mealdb' : 'recipe-source-badge--nutriwise'}`}>
                  {recipe.source === 'themealdb' ? 'TheMealDB' : 'NutriWise Culinary'}
                </span>
                <h2 className="recipe-modal-title">{recipe.title}</h2>
                <div className="recipe-modal-info">
                  {recipe.cuisine && <span>🌍 {recipe.cuisine}</span>}
                  {recipe.category && <span>🍽 {recipe.category}</span>}
                  {recipe.prep_time_minutes && <span>⏱ {recipe.prep_time_minutes} min</span>}
                  {recipe.servings && <span>👥 {recipe.servings} servings</span>}
                </div>
                {formatRecipeBadges(recipe.dietary_tags).length > 0 && (
                  <div className="recipe-modal-tags">
                    {formatRecipeBadges(recipe.dietary_tags).map((t) => (
                      <span key={t} className="food-recs-filter-badge">{t}</span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="recipe-modal-body">
              {recipe.ingredients?.length > 0 && (
                <div className="recipe-modal-block">
                  <h4>Ingredients</h4>
                  <table className="recipe-ingredients-table">
                    <thead><tr><th>Ingredient</th><th>Measure</th></tr></thead>
                    <tbody>
                      {recipe.ingredients.map((ing, i) => (
                        <tr key={i}><td>{ing.name}</td><td>{ing.measure}</td></tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {recipe.instructions?.length > 0 && (
                <div className="recipe-modal-block">
                  <h4>Instructions</h4>
                  <ol className="recipe-steps-list">
                    {recipe.instructions.map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ol>
                </div>
              )}

              {recipe.source_url && (
                <a href={recipe.source_url} target="_blank" rel="noopener noreferrer" className="btn btn-secondary" style={{ fontSize: '0.82rem', marginTop: '0.75rem' }}>
                  View Full Recipe →
                </a>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
