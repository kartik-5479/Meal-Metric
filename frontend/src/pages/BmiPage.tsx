import { useState } from 'react';
import FoldSend from '../components/FoldSend.jsx';

interface BmiResult {
  bmi: number;
  category: string;
  advice: string;
}

export default function BmiPage() {
  const [weight, setWeight] = useState('70');
  const [height, setHeight] = useState('175');
  const [error, setError] = useState('');
  const [result, setResult] = useState<BmiResult | null>(null);

  const handleCalculateBmi = async () => {
    setError('');
    const res = await fetch('/api/bmi', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify({
        weight: Number(weight),
        height: Number(height)
      })
    });
    const json = await res.json();
    if (!res.ok) {
      const msg = json.error || 'Could not calculate BMI.';
      setError(msg);
      throw new Error(msg);
    }
    setResult(json);
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <span className="badge">Body Metrics</span>
          <h1 className="page-title" style={{ marginTop: '0.5rem' }}>
            BMI Calculator
          </h1>
          <p className="page-subtitle">
            Check your Body Mass Index and get practical guidance.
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
              <label className="field-label" htmlFor="bmi-weight">
                Weight (kg)
              </label>
              <input
                id="bmi-weight"
                className="input"
                type="number"
                step="0.1"
                value={weight}
                onChange={e => setWeight(e.target.value)}
                required
              />
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="bmi-height">
                Height (cm)
              </label>
              <input
                id="bmi-height"
                className="input"
                type="number"
                step="0.1"
                value={height}
                onChange={e => setHeight(e.target.value)}
                required
              />
            </div>

            {error && <div className="alert-error">{error}</div>}

            <div style={{ marginTop: '0.25rem' }}>
              <FoldSend
                label="Calculate BMI"
                pendingLabel="Calculating"
                successLabel="Calculated"
                retryLabel="Retry"
                background="var(--accent)"
                color="#ffffff"
                width={180}
                height={48}
                onSend={handleCalculateBmi}
              />
            </div>
          </form>
        </div>

        <div className="card">
          {!result ? (
            <p className="page-subtitle">
              Enter your weight and height, then click <strong>Calculate BMI</strong>.
            </p>
          ) : (
            <div>
              <div className="stat-label">Your BMI</div>
              <div className="stat-value" style={{ fontSize: '2.4rem' }}>
                {result.bmi}
              </div>
              <div style={{ marginTop: '0.5rem' }}>
                <span className="badge">{result.category}</span>
              </div>
              <p className="page-subtitle" style={{ marginTop: '1rem', lineHeight: 1.55 }}>
                {result.advice}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
