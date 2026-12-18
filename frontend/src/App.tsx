import { useCallback, useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { Moon, Sun, Utensils } from 'lucide-react';
import BubbleMenu from './components/BubbleMenu.jsx';
import CircularText from './components/CircularText.jsx';
import AuthPage from './pages/AuthPage';
import DashboardPage from './pages/DashboardPage';
import PlannerPage from './pages/PlannerPage';
import RecipePage from './pages/RecipePage';
import BmiPage from './pages/BmiPage';

export interface User {
  id: number;
  name: string;
  email: string;
}

function MealMetricShell() {
  const navigate = useNavigate();
  const [user, setUser] = useState<User | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    const saved = localStorage.getItem('mealmetric-theme');
    return saved === 'dark' ? 'dark' : 'light';
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('mealmetric-theme', theme);
  }, [theme]);

  const refreshSession = useCallback(async () => {
    try {
      const res = await fetch('/api/session', { credentials: 'include' });
      const data = await res.json();
      setUser(data.authenticated ? data.user : null);
    } catch {
      setUser(null);
    } finally {
      setCheckingSession(false);
    }
  }, []);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  const handleLogout = async () => {
    await fetch('/api/logout', { method: 'POST', credentials: 'include' });
    setUser(null);
    navigate('/auth', { replace: true });
  };

  const menuBg = theme === 'dark' ? '#1a1e26' : '#ffffff';
  const menuColor = theme === 'dark' ? '#f3f5f8' : '#14161a';

  const navItems = user
    ? [
        {
          label: 'dashboard',
          href: '/',
          rotation: -6,
          hoverStyles: { bgColor: '#1f8f5f', textColor: '#ffffff' }
        },
        {
          label: 'planner',
          href: '/planner',
          rotation: 5,
          hoverStyles: { bgColor: '#d96c3d', textColor: '#ffffff' }
        },
        {
          label: 'recipes',
          href: '/recipe-page',
          rotation: -4,
          hoverStyles: { bgColor: '#e09f24', textColor: '#111111' }
        },
        {
          label: 'bmi',
          href: '/bmi-page',
          rotation: 6,
          hoverStyles: { bgColor: '#4c6ef5', textColor: '#ffffff' }
        },
        {
          label: 'logout',
          href: '/logout',
          rotation: -5,
          onClick: handleLogout,
          hoverStyles: { bgColor: '#dc3745', textColor: '#ffffff' }
        }
      ]
    : [
        {
          label: 'login / signup',
          href: '/auth',
          rotation: -4,
          hoverStyles: { bgColor: '#1f8f5f', textColor: '#ffffff' }
        }
      ];

  if (checkingSession) {
    return (
      <div className="loading-center">
        <CircularText
          text="MEALMETRIC • TRACK SMART • "
          size={150}
          fontSize={13}
          fontWeight={800}
          spinDuration={10}
          ring
        >
          <Utensils size={24} color="var(--accent)" />
        </CircularText>
        <p className="page-subtitle">Checking session...</p>
      </div>
    );
  }

  return (
    <>
      <BubbleMenu
        logo={
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontWeight: 800 }}>
            <Utensils size={18} color="var(--accent)" />
            <span>MealMetric</span>
          </span>
        }
        items={navItems}
        menuBg={menuBg}
        menuContentColor={menuColor}
        useFixedPosition
      />

      <div className="app-topbar-actions">
        <button
          type="button"
          className="theme-toggle-btn"
          onClick={() => setTheme(prev => (prev === 'light' ? 'dark' : 'light'))}
          aria-label="Toggle theme"
        >
          {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
          <span>{theme === 'dark' ? 'Light' : 'Dark'}</span>
        </button>
      </div>

      <main className="app-shell">
        <Routes>
          <Route
            path="/auth"
            element={
              user ? (
                <Navigate to="/" replace />
              ) : (
                <AuthPage onAuthenticated={(loggedInUser: User) => setUser(loggedInUser)} />
              )
            }
          />
          <Route
            path="/"
            element={
              user ? (
                <DashboardPage user={user} onLogout={handleLogout} />
              ) : (
                <Navigate to="/auth" replace />
              )
            }
          />
          <Route
            path="/planner"
            element={user ? <PlannerPage /> : <Navigate to="/auth" replace />}
          />
          <Route
            path="/recipe-page"
            element={user ? <RecipePage /> : <Navigate to="/auth" replace />}
          />
          <Route
            path="/bmi-page"
            element={user ? <BmiPage /> : <Navigate to="/auth" replace />}
          />
          <Route path="*" element={<Navigate to={user ? '/' : '/auth'} replace />} />
        </Routes>
      </main>
    </>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <MealMetricShell />
    </BrowserRouter>
  );
}
