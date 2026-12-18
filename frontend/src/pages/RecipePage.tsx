import { useState } from 'react';
import { ChefHat } from 'lucide-react';
import FoldSend from '../components/FoldSend.jsx';
import CircularText from '../components/CircularText.jsx';

interface RecipeIngredient {
  food: string;
  serving: string;
  calories: number;
  category?: string;
}

interface RecipeResponse {
  name: string;
  meal_type: string;
  goal: string;
  source: string;
  tip: string;
  prep_time: string;
  summary: string;
  estimated_calories: number;
  ingredients: RecipeIngredient[];
  steps: string[];
}

export default function RecipePage() {
  const [ingredient, setIngredient] = useState('rice, curd, onion, tomato');
  const [mealType, setMealType] = useState('lunch');
  const [goal, setGoal] = useState('maintain');
  const [loadingRecipe, setLoadingRecipe] = useState(false);
  const [error, setError] = useState('');
  const [recipe, setRecipe] = useState<RecipeResponse | null>(null);

  const handleGenerateRecipe = async () => {
    setError('');
    setLoadingRecipe(true);
    try {
      const res = await fetch('/api/recipe', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          ingredient,
          meal_type: mealType,
          goal
        })
      });
      const json = await res.json();
      if (!res.ok) {
        const msg = json.error || 'Could not generate recipe.';
        setError(msg);
        throw new Error(msg);
      }
      setRecipe(json);
    } finally {
      setLoadingRecipe(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <span className="badge">Cloudflare Workers AI</span>
          <h1 className="page-title" style={{ marginTop: '0.5rem' }}>
            Home Ingredient Recipe Generator
          </h1>
          <p className="page-subtitle">
            Turn everyday kitchen ingredients into simple, goal-friendly meals.
          </p>
        </div>
      </div>

      <div className="grid-2" style={{ alignItems: 'start' }}>
        <div className="card">
          <form
            className="form-grid"
            onSubmit={e => {
              e.preventDefault();
            }}
          >
            <div className="field-group">
              <label className="field-label" htmlFor="recipe-ingredients">
                Ingredients Available at Home
              </label>
              <input
                id="recipe-ingredients"
                className="input"
                type="text"
                placeholder="e.g., roti, dal, paneer, curd, onion"
                value={ingredient}
                onChange={e => setIngredient(e.target.value)}
                required
              />
            </div>

            <div className="grid-2" style={{ gap: '0.75rem' }}>
              <div className="field-group">
                <label className="field-label" htmlFor="recipe-meal">
                  Meal Type
                </label>
                <select
                  id="recipe-meal"
                  className="select"
                  value={mealType}
                  onChange={e => setMealType(e.target.value)}
                >
                  <option value="breakfast">Breakfast</option>
                  <option value="lunch">Lunch</option>
                  <option value="dinner">Dinner</option>
                  <option value="snack">Snack</option>
                </select>
              </div>

              <div className="field-group">
                <label className="field-label" htmlFor="recipe-goal">
                  Goal
                </label>
                <select
                  id="recipe-goal"
                  className="select"
                  value={goal}
                  onChange={e => setGoal(e.target.value)}
                >
                  <option value="lose">Lose Weight</option>
                  <option value="maintain">Maintain</option>
                  <option value="gain">Gain Weight</option>
                </select>
              </div>
            </div>

            {error && <div className="alert-error">{error}</div>}

            <div style={{ marginTop: '0.25rem' }}>
              <FoldSend
                label="Generate Recipe"
                pendingLabel="Cooking"
                successLabel="Ready"
                retryLabel="Retry"
                background="var(--accent)"
                color="#ffffff"
                width={185}
                height={48}
                onSend={handleGenerateRecipe}
              />
            </div>
          </form>
        </div>

        <div className="card">
          {loadingRecipe ? (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', padding: '1.5rem 0' }}>
              <CircularText
                text="CRAFTING • RECIPE • "
                size={150}
                fontSize={12}
                fontWeight={800}
                spinDuration={7}
                ring
              >
                <ChefHat size={22} color="var(--accent)" />
              </CircularText>
              <p className="page-subtitle">Generating home recipe...</p>
            </div>
          ) : !recipe ? (
            <p className="page-subtitle">
              Enter what&apos;s in your kitchen and click <strong>Generate Recipe</strong>.
            </p>
          ) : (
            <div>
              <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: '0.5rem' }}>
                <span className="badge">{recipe.source}</span>
                <span className="badge">
                  {recipe.prep_time} • ~{recipe.estimated_calories} kcal
                </span>
              </div>

              <h2 style={{ margin: '0.75rem 0 0.35rem' }}>{recipe.name}</h2>
              <p className="page-subtitle" style={{ marginTop: 0 }}>
                {recipe.tip}
              </p>

              <h3 style={{ marginBottom: '0.5rem', fontSize: '1rem' }}>Ingredients</h3>
              <div className="log-list" style={{ marginBottom: '1rem' }}>
                {recipe.ingredients.map((ing, i) => (
                  <div key={`${ing.food}-${i}`} className="log-item" style={{ padding: '0.6rem 0.85rem' }}>
                    <div>
                      <strong>{ing.food}</strong>{' '}
                      <span className="page-subtitle" style={{ fontSize: '0.82rem' }}>
                        ({ing.serving})
                      </span>
                    </div>
                    <span className="badge">{ing.calories} kcal</span>
                  </div>
                ))}
              </div>

              <h3 style={{ marginBottom: '0.4rem', fontSize: '1rem' }}>Steps</h3>
              <ol className="step-list">
                {recipe.steps.map((st, idx) => (
                  <li key={idx}>{st}</li>
                ))}
              </ol>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
