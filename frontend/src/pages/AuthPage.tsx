import { useState } from 'react';
import FoldSend from '../components/FoldSend.jsx';
import CircularText from '../components/CircularText.jsx';
import type { User } from '../App';

interface AuthPageProps {
  onAuthenticated: (user: User) => void;
}

function CookingPanMark() {
  return (
    <svg
      width="74"
      height="74"
      viewBox="0 0 80 80"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      aria-label="Frying pan cooking food"
      style={{ display: 'block', overflow: 'visible' }}
    >
      {/* Rising steam / aroma */}
      <path
        d="M27 25C25.5 21.5 28.5 18.5 27 15"
        stroke="var(--accent)"
        strokeWidth="2.6"
        strokeLinecap="round"
      />
      <path
        d="M36 23C34.5 19 37.5 16 36 12"
        stroke="var(--accent)"
        strokeWidth="2.6"
        strokeLinecap="round"
      />
      <path
        d="M45 25C43.5 21.5 46.5 18.5 45 15"
        stroke="var(--accent)"
        strokeWidth="2.6"
        strokeLinecap="round"
      />

      {/* Food items cooking inside the pan */}
      <ellipse cx="31" cy="36" rx="5.5" ry="3.2" fill="var(--accent)" fillOpacity="0.22" stroke="var(--accent)" strokeWidth="2.2" />
      <circle cx="41" cy="35" r="3.6" fill="var(--accent)" fillOpacity="0.35" stroke="var(--accent)" strokeWidth="2.2" />
      <path
        d="M46 37.5C48.5 35.5 51.5 36.5 52 39"
        stroke="var(--accent)"
        strokeWidth="2.4"
        strokeLinecap="round"
      />

      {/* Pan handle */}
      <path
        d="M57 42L72 37.5"
        stroke="var(--accent)"
        strokeWidth="4.2"
        strokeLinecap="round"
      />

      {/* Skillet / frying pan body */}
      <path
        d="M17 40H57V46.5C57 52.8513 51.8513 58 45.5 58H28.5C22.1487 58 17 52.8513 17 46.5V40Z"
        fill="var(--accent)"
        fillOpacity="0.14"
        stroke="var(--accent)"
        strokeWidth="3"
        strokeLinejoin="round"
      />
      <line
        x1="15"
        y1="40"
        x2="59"
        y2="40"
        stroke="var(--accent)"
        strokeWidth="3.2"
        strokeLinecap="round"
      />
    </svg>
  );
}

export default function AuthPage({ onAuthenticated }: AuthPageProps) {
  const [mode, setMode] = useState<'login' | 'signup' | 'forgot'>('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [error, setError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');

  const resetFeedback = () => {
    setError('');
    setSuccessMessage('');
  };

  const handleSubmit = async () => {
    resetFeedback();

    if (mode === 'forgot') {
      const res = await fetch('/api/reset-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ email, new_password: newPassword })
      });
      const data = await res.json();
      if (!res.ok) {
        const msg = data.error || 'Could not reset password.';
        setError(msg);
        throw new Error(msg);
      }
      setNewPassword('');
      setSuccessMessage(
        data.message || 'Password updated. Switch to Login to sign in.'
      );
      return;
    }

    const endpoint = mode === 'login' ? '/api/login' : '/api/signup';
    const payload =
      mode === 'login' ? { email, password } : { name, email, password };

    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok) {
      const msg = data.error || 'Authentication failed.';
      setError(msg);
      throw new Error(msg);
    }
    onAuthenticated(data.user);
  };

  return (
    <div className="grid-2" style={{ alignItems: 'center', marginTop: '1rem' }}>
      <div
        className="card"
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          textAlign: 'center',
          padding: '2rem 1.5rem'
        }}
      >
        <CircularText
          text="MEALMETRIC • NUTRITION INTELLIGENCE • "
          size={215}
          fontSize={13}
          fontWeight={800}
          spinDuration={22}
          hoverTilt={14}
          draggable
          ring
        >
          <CookingPanMark />
        </CircularText>
        <h2 style={{ marginTop: '1.25rem', marginBottom: '0.4rem' }}>
          Track Every Bite Smarter
        </h2>
        <p className="page-subtitle">
          Daily calorie logs, ML-optimized meal plans, BMI insights, and Cloudflare AI home recipes.
        </p>
      </div>

      <div className="card">
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '1.25rem' }}>
          <button
            type="button"
            className="theme-toggle-btn"
            style={{
              height: 38,
              background: mode === 'login' ? 'var(--accent)' : 'var(--surface-2)',
              color: mode === 'login' ? '#ffffff' : 'var(--text)'
            }}
            onClick={() => {
              setMode('login');
              resetFeedback();
            }}
          >
            Login
          </button>
          <button
            type="button"
            className="theme-toggle-btn"
            style={{
              height: 38,
              background: mode === 'signup' ? 'var(--accent)' : 'var(--surface-2)',
              color: mode === 'signup' ? '#ffffff' : 'var(--text)'
            }}
            onClick={() => {
              setMode('signup');
              resetFeedback();
            }}
          >
            Sign Up
          </button>
          <button
            type="button"
            className="theme-toggle-btn"
            style={{
              height: 38,
              background: mode === 'forgot' ? 'var(--accent)' : 'var(--surface-2)',
              color: mode === 'forgot' ? '#ffffff' : 'var(--text)'
            }}
            onClick={() => {
              setMode('forgot');
              resetFeedback();
            }}
          >
            Forgot Password
          </button>
        </div>

        <form
          className="form-grid"
          onSubmit={e => {
            e.preventDefault();
          }}
        >
          {mode === 'signup' && (
            <div className="field-group">
              <label className="field-label" htmlFor="auth-name">
                Full Name
              </label>
              <input
                id="auth-name"
                className="input"
                type="text"
                placeholder="Kartik Kumar"
                value={name}
                onChange={e => setName(e.target.value)}
                required
              />
            </div>
          )}

          <div className="field-group">
            <label className="field-label" htmlFor="auth-email">
              Email
            </label>
            <input
              id="auth-email"
              className="input"
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={e => setEmail(e.target.value)}
              required
            />
          </div>

          {mode === 'forgot' ? (
            <div className="field-group">
              <label className="field-label" htmlFor="auth-new-password">
                New Password (min 8 characters)
              </label>
              <input
                id="auth-new-password"
                className="input"
                type="password"
                placeholder="At least 8 characters"
                value={newPassword}
                onChange={e => setNewPassword(e.target.value)}
                required
              />
            </div>
          ) : (
            <div className="field-group">
              <label className="field-label" htmlFor="auth-password">
                Password
              </label>
              <input
                id="auth-password"
                className="input"
                type="password"
                placeholder="••••••••"
                value={password}
                onChange={e => setPassword(e.target.value)}
                required
              />
            </div>
          )}

          {error && <div className="alert-error">{error}</div>}
          {successMessage && <div className="alert-success">{successMessage}</div>}

          <div style={{ marginTop: '0.4rem' }}>
            <FoldSend
              label={
                mode === 'login'
                  ? 'Sign In'
                  : mode === 'signup'
                    ? 'Create Account'
                    : 'Reset Password'
              }
              pendingLabel={mode === 'forgot' ? 'Updating' : 'Signing in'}
              successLabel={mode === 'forgot' ? 'Updated' : 'Welcome'}
              retryLabel="Try again"
              background="var(--accent)"
              color="#ffffff"
              width={195}
              height={48}
              onSend={handleSubmit}
            />
          </div>
        </form>
      </div>
    </div>
  );
}
