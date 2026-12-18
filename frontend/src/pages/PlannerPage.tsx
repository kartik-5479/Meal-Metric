import { useState } from 'react';
import { Sparkles } from 'lucide-react';
import FoldSend from '../components/FoldSend.jsx';
import CircularText from '../components/CircularText.jsx';

interface MealSuggestion {
  meal: string;
  target: number;
  food: string;
  serving: string;
  calories: number;
  match_score: number;
  tip: string;
}

interface PlanResult {
  target_calories: number;
  goal: string;
  ml_match_score: number;
  advice: string;
  meals: MealSuggestion[];
}

export default function PlannerPage() {
  const [age, setAge] = useState('22');
  const [weight, setWeight] = useState('70');
  const [height, setHeight] = useState('175');
  const [gender, setGender] = useState('male');
  const [activity, setActivity] = useState('moderate');
  const [goal, setGoal] = useState('maintain');
  const [loadingPlan, setLoadingPlan] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<PlanResult | null>(null);

  const handleGeneratePlan = async () => {
    setError('');
    setLoadingPlan(true);
    try {
      const res = await fetch('/api/plan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          age: Number(age),
          weight: Number(weight),
          height: Number(height),
          gender,
          activity,
          goal
        })
      });
      const json = await res.json();
      if (!res.ok) {
        const msg = json.error || 'Could not generate plan.';
        setError(msg);
        throw new Error(msg);
      }
      setResult(json);
    } finally {
      setLoadingPlan(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <span className="badge">ML Diet Planner</span>
          <h1 className="page-title" style={{ marginTop: '0.5rem' }}>
            Smart Daily Meal Plan
          </h1>
          <p className="page-subtitle">
            Calorie-distance portion optimizer tailored to your BMR, activity level, and goal.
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
            <div className="grid-2" style={{ gap: '0.75rem' }}>
              <div className="field-group">
                <label className="field-label" htmlFor="plan-age">Age</label>
                <input id="plan-age" className="input" type="number" value={age} onChange={e => setAge(e.target.value)} required />
              </div>
              <div className="field-group">
                <label className="field-label" htmlFor="plan-gender">Gender</label>
                <select id="plan-gender" className="select" value={gender} onChange={e => setGender(e.target.value)}>
                  <option value="male">Male</option>
                  <option value="female">Female</option>
                </select>
              </div>
            </div>

            <div className="grid-2" style={{ gap: '0.75rem' }}>
              <div className="field-group">
                <label className="field-label" htmlFor="plan-weight">Weight (kg)</label>
                <input id="plan-weight" className="input" type="number" step="0.1" value={weight} onChange={e => setWeight(e.target.value)} required />
              </div>
              <div className="field-group">
                <label className="field-label" htmlFor="plan-height">Height (cm)</label>
                <input id="plan-height" className="input" type="number" step="0.1" value={height} onChange={e => setHeight(e.target.value)} required />
              </div>
            </div>

            <div className="grid-2" style={{ gap: '0.75rem' }}>
              <div className="field-group">
                <label className="field-label" htmlFor="plan-activity">Activity</label>
                <select id="plan-activity" className="select" value={activity} onChange={e => setActivity(e.target.value)}>
                  <option value="sedentary">Sedentary</option>
                  <option value="light">Lightly Active</option>
                  <option value="moderate">Moderately Active</option>
                  <option value="active">Very Active</option>
                </select>
              </div>
              <div className="field-group">
                <label className="field-label" htmlFor="plan-goal">Goal</label>
                <select id="plan-goal" className="select" value={goal} onChange={e => setGoal(e.target.value)}>
                  <option value="lose">Lose Weight</option>
                  <option value="maintain">Maintain</option>
                  <option value="gain">Gain Weight</option>
                </select>
              </div>
            </div>

            {error && <div className="alert-error">{error}</div>}

            <div style={{ marginTop: '0.25rem' }}>
              <FoldSend
                label="Build ML Plan"
                pendingLabel="Optimizing"
                successLabel="Plan Ready"
                retryLabel="Retry"
                background="var(--accent)"
                color="#ffffff"
                width={180}
                height={48}
                onSend={handleGeneratePlan}
              />
            </div>
          </form>
        </div>

        <div className="card">
          {loadingPlan ? (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', padding: '1.5rem 0' }}>
              <CircularText
                text="OPTIMIZING • PORTIONS • "
                size={150}
                fontSize={12}
                fontWeight={800}
                spinDuration={7}
                ring
              >
                <Sparkles size={22} color="var(--accent)" />
              </CircularText>
              <p className="page-subtitle">Running ML calorie-distance optimizer...</p>
            </div>
          ) : !result ? (
            <p className="page-subtitle">
              Enter your details and click <strong>Build ML Plan</strong> to generate a 4-meal calorie-matched plan.
            </p>
          ) : (
            <div>
              <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: '0.5rem', marginBottom: '0.75rem' }}>
                <div>
                  <div className="stat-label">Daily Target</div>
                  <div className="stat-value">{result.target_calories} kcal</div>
                </div>
                <span className="badge">ML Match: {result.ml_match_score}%</span>
              </div>
              <p className="page-subtitle" style={{ marginTop: 0, marginBottom: '1rem' }}>
                {result.advice}
              </p>

              <div className="log-list">
                {result.meals.map(m => (
                  <div key={m.meal} className="log-item" style={{ flexDirection: 'column', alignItems: 'stretch', gap: '0.35rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <strong>{m.meal}</strong>
                      <span className="badge">
                        {m.calories} / {m.target} kcal ({m.match_score}% match)
                      </span>
                    </div>
                    <div style={{ fontSize: '0.92rem' }}>{m.food}</div>
                    <div className="page-subtitle" style={{ fontSize: '0.8rem', margin: 0 }}>
                      {m.serving}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
