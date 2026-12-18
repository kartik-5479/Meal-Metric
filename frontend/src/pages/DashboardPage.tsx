import { useCallback, useEffect, useState } from 'react';
import { History, Trash2 } from 'lucide-react';
import FoldSend from '../components/FoldSend.jsx';
import HoldButton from '../components/HoldButton.jsx';
import CircularText from '../components/CircularText.jsx';
import type { User } from '../App';

interface FoodLogEntry {
  id: number;
  food: string;
  calories: number;
  created_at: string;
  day?: string;
}

interface DailyPoint {
  date: string;
  total: number;
}

interface DashboardResponse {
  user: User;
  range: string;
  logs: FoodLogEntry[];
  range_calories: number;
  total_calories: number;
  food_names: string[];
  analytics: {
    daily_data: DailyPoint[];
    summary: {
      total_entries: number;
      total_calories: number;
      today_calories: number;
      yesterday_calories: number;
      last_7_days_calories: number;
      avg_calories: number;
      active_days: number;
      best_day: number;
    };
  };
}

interface DashboardPageProps {
  user: User;
  onLogout: () => void;
}

type RangeFilter = 'all' | 'today' | 'yesterday' | 'week';

export default function DashboardPage({ user }: DashboardPageProps) {
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [range, setRange] = useState<RangeFilter>('all');
  const [food, setFood] = useState('');
  const [calories, setCalories] = useState('');
  const [mealDate, setMealDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [servingHint, setServingHint] = useState('');
  const [error, setError] = useState('');
  const [seeding, setSeeding] = useState(false);

  const loadDashboard = useCallback(async (activeRange: RangeFilter = range) => {
    try {
      const res = await fetch(
        `/api/dashboard?range=${encodeURIComponent(activeRange)}`,
        { credentials: 'include' }
      );
      if (res.ok) {
        const json = await res.json();
        setData(json);
      }
    } finally {
      setLoading(false);
    }
  }, [range]);

  useEffect(() => {
    loadDashboard(range);
  }, [loadDashboard, range]);

  const handleFoodChange = async (value: string) => {
    setFood(value);
    const trimmed = value.trim();
    if (!trimmed) {
      setServingHint('');
      return;
    }
    try {
      const res = await fetch(
        `/api/get_calories?food_name=${encodeURIComponent(trimmed)}`,
        { credentials: 'include' }
      );
      if (res.ok) {
        const lookup = await res.json();
        if (lookup.calories > 0) {
          setCalories(String(lookup.calories));
          setServingHint(lookup.serving ? `Suggested: ${lookup.serving}` : '');
        }
      }
    } catch {
      // ignore lookup error
    }
  };

  const handleAddFood = async () => {
    setError('');
    const res = await fetch('/api/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify({ food, calories, meal_date: mealDate })
    });
    const json = await res.json();
    if (!res.ok) {
      const msg = json.error || 'Could not add food.';
      setError(msg);
      throw new Error(msg);
    }
    setFood('');
    setCalories('');
    setServingHint('');
    await loadDashboard(range);
  };

  const handleDeleteLog = async (id: number) => {
    const res = await fetch(`/api/delete/${id}`, {
      method: 'POST',
      credentials: 'include'
    });
    if (res.ok) {
      await loadDashboard(range);
    }
  };

  const handleSeedHistory = async () => {
    setSeeding(true);
    try {
      const res = await fetch('/api/seed-history', {
        method: 'POST',
        credentials: 'include'
      });
      if (res.ok) {
        await loadDashboard(range);
      }
    } finally {
      setSeeding(false);
    }
  };

  if (loading || !data) {
    return (
      <div className="loading-center">
        <CircularText
          text="LOADING • MEAL HISTORY • "
          size={150}
          fontSize={13}
          fontWeight={800}
          spinDuration={9}
          ring
        />
      </div>
    );
  }

  const maxDayCal = Math.max(
    1,
    ...(data.analytics.daily_data.map(d => d.total) || [1])
  );

  const rangeLabels: Record<RangeFilter, string> = {
    all: 'All History',
    today: 'Today',
    yesterday: 'Yesterday',
    week: 'Last 7 Days'
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <span className="badge">Dashboard &amp; History</span>
          <h1 className="page-title" style={{ marginTop: '0.5rem' }}>
            Hi, {user.name}
          </h1>
          <p className="page-subtitle">
            Track today&apos;s intake and review meals from yesterday or last week.
          </p>
        </div>

        <button
          type="button"
          className="theme-toggle-btn"
          style={{ height: 38 }}
          disabled={seeding}
          onClick={handleSeedHistory}
        >
          <History size={15} />
          <span>{seeding ? 'Adding...' : 'Load Sample Past Meals'}</span>
        </button>
      </div>

      <div className="grid-4" style={{ marginBottom: '1.35rem' }}>
        <div className="card">
          <div className="stat-label">Today&apos;s Calories</div>
          <div className="stat-value">{data.analytics.summary.today_calories} kcal</div>
        </div>
        <div className="card">
          <div className="stat-label">Yesterday&apos;s Calories</div>
          <div className="stat-value">{data.analytics.summary.yesterday_calories} kcal</div>
        </div>
        <div className="card">
          <div className="stat-label">Last 7 Days</div>
          <div className="stat-value">{data.analytics.summary.last_7_days_calories} kcal</div>
        </div>
        <div className="card">
          <div className="stat-label">All-Time Total</div>
          <div className="stat-value">{data.total_calories} kcal</div>
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: '1.35rem' }}>
        <div className="card">
          <h2 style={{ marginTop: 0, marginBottom: '0.9rem' }}>Log a Meal</h2>
          <form
            className="form-grid"
            onSubmit={e => {
              e.preventDefault();
            }}
          >
            <div className="field-group">
              <label className="field-label" htmlFor="food-input">
                Food Name
              </label>
              <input
                id="food-input"
                list="food-suggestions"
                className="input"
                placeholder="e.g., Banana, Oats, Roti..."
                value={food}
                onChange={e => handleFoodChange(e.target.value)}
                required
              />
              <datalist id="food-suggestions">
                {data.food_names.map(name => (
                  <option key={name} value={name} />
                ))}
              </datalist>
              {servingHint && (
                <span className="page-subtitle" style={{ fontSize: '0.8rem' }}>
                  {servingHint}
                </span>
              )}
            </div>

            <div className="grid-2" style={{ gap: '0.75rem' }}>
              <div className="field-group">
                <label className="field-label" htmlFor="cal-input">
                  Calories (kcal)
                </label>
                <input
                  id="cal-input"
                  className="input"
                  type="number"
                  min="0"
                  placeholder="e.g., 120"
                  value={calories}
                  onChange={e => setCalories(e.target.value)}
                  required
                />
              </div>

              <div className="field-group">
                <label className="field-label" htmlFor="meal-date-input">
                  Date
                </label>
                <input
                  id="meal-date-input"
                  className="input"
                  type="date"
                  value={mealDate}
                  onChange={e => setMealDate(e.target.value)}
                  required
                />
              </div>
            </div>

            {error && <div className="alert-error">{error}</div>}

            <div style={{ marginTop: '0.25rem' }}>
              <FoldSend
                label="Add Food"
                pendingLabel="Saving"
                successLabel="Added"
                retryLabel="Retry"
                background="var(--accent)"
                color="#ffffff"
                width={165}
                height={46}
                onSend={handleAddFood}
              />
            </div>
          </form>
        </div>

        <div className="card">
          <h2 style={{ marginTop: 0, marginBottom: '0.4rem' }}>Daily Calorie Trend</h2>
          <p className="page-subtitle" style={{ marginTop: 0 }}>
            Active days logged ({data.analytics.summary.active_days} recent days)
          </p>
          {data.analytics.daily_data.length === 0 ? (
            <p className="page-subtitle" style={{ marginTop: '2rem' }}>
              No daily entries yet. Add a food item or click <strong>Load Sample Past Meals</strong>.
            </p>
          ) : (
            <div className="bar-chart">
              {data.analytics.daily_data.map(pt => {
                const heightPct = Math.max(8, Math.round((pt.total / maxDayCal) * 100));
                return (
                  <div key={pt.date} className="bar-col" title={`${pt.date}: ${pt.total} kcal`}>
                    <span className="bar-label">{pt.total}</span>
                    <div className="bar-fill" style={{ height: `${heightPct}%` }} />
                    <span className="bar-label">{pt.date.slice(5)}</span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      <div className="card">
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '0.75rem',
            marginBottom: '1rem'
          }}
        >
          <div>
            <h2 style={{ margin: 0 }}>Meal History ({rangeLabels[range]})</h2>
            <p className="page-subtitle" style={{ margin: '0.2rem 0 0', fontSize: '0.85rem' }}>
              Showing {data.logs.length} entries • {data.range_calories} kcal in this view
            </p>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
            {(['all', 'today', 'yesterday', 'week'] as RangeFilter[]).map(tab => (
              <button
                key={tab}
                type="button"
                className="theme-toggle-btn"
                style={{
                  height: 34,
                  padding: '0 12px',
                  fontSize: '0.8rem',
                  background: range === tab ? 'var(--accent)' : 'var(--surface-2)',
                  color: range === tab ? '#ffffff' : 'var(--text)'
                }}
                onClick={() => setRange(tab)}
              >
                {rangeLabels[tab]}
              </button>
            ))}
          </div>
        </div>

        {data.logs.length === 0 ? (
          <p className="page-subtitle">No food logs recorded for {rangeLabels[range].toLowerCase()}.</p>
        ) : (
          <div className="log-list">
            {data.logs.map(item => (
              <div key={item.id} className="log-item">
                <div>
                  <strong>{item.food}</strong>
                  <div className="page-subtitle" style={{ fontSize: '0.8rem', marginTop: 2 }}>
                    {item.created_at}
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
                  <span className="badge">{item.calories} kcal</span>
                  <HoldButton
                    size="sm"
                    holdTime={1200}
                    fillColor="var(--danger)"
                    doneLabel="Deleted"
                    icon={<Trash2 size={14} />}
                    onHold={() => handleDeleteLog(item.id)}
                  >
                    Hold to delete
                  </HoldButton>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
