import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  Dumbbell,
  HeartPulse,
  LayoutDashboard,
  Link2,
  Moon,
  RefreshCw,
  Sparkles,
  Sun,
  UtensilsCrossed,
  Zap,
} from 'lucide-react';
import { api } from './api';
import { hasDashboardRecords } from './dashboardData';
import type {
  BodyMetric,
  CardioActivity,
  CardioSummary,
  DailyBiometric,
  NutritionEntry,
  NutritionSummary,
  OverviewResponse,
  Workout,
  WorkoutSummary,
} from './types';
import { OverviewView } from './views/OverviewView';
import { TrainingView } from './views/TrainingView';
import { BiometricsView } from './views/BiometricsView';
import { NutritionView } from './views/NutritionView';
import { CoachView } from './views/CoachView';
import { ConnectionsView } from './views/ConnectionsView';
import { HealthConnectStatus } from './components/HealthConnectStatus';

const NAV = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'training', label: 'Training', icon: Dumbbell },
  { id: 'biometrics', label: 'Biometrics', icon: HeartPulse },
  { id: 'nutrition', label: 'Nutrition', icon: UtensilsCrossed },
  { id: 'coach', label: 'AI Coach', icon: Sparkles },
  { id: 'connections', label: 'Connections', icon: Link2 },
];

export default function App() {
  const [tab, setTab] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    return params.has('huawei') ? 'connections' : 'overview';
  });
  const [theme, setTheme] = useState<'light' | 'dark'>(() =>
    localStorage.getItem('vitalx-theme') === 'dark' ? 'dark' : 'light',
  );
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [workouts, setWorkouts] = useState<Workout[]>([]);
  const [workoutSummary, setWorkoutSummary] = useState<WorkoutSummary | null>(null);
  const [cardio, setCardio] = useState<CardioActivity[]>([]);
  const [cardioSummary, setCardioSummary] = useState<CardioSummary | null>(null);
  const [biometrics, setBiometrics] = useState<DailyBiometric[]>([]);
  const [bodyMetrics, setBodyMetrics] = useState<BodyMetric[]>([]);
  const [nutrition, setNutrition] = useState<NutritionEntry[]>([]);
  const [nutritionSummary, setNutritionSummary] = useState<NutritionSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [aiLoading, setAiLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const loadingRef = useRef(false);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem('vitalx-theme', theme);
  }, [theme]);

  const loadAll = useCallback(async () => {
    if (loadingRef.current) return;
    loadingRef.current = true;
    try {
      setError(null);
      const [ov, w, ws, c, cs, b, bm, n, ns] = await Promise.all([
        api.getOverview(),
        api.getWorkouts(),
        api.getWorkoutSummary(),
        api.getCardio(),
        api.getCardioSummary(),
        api.getBiometrics(),
        api.getBodyMetrics(),
        api.getNutrition(),
        api.getNutritionSummary(),
      ]);
      setOverview(ov);
      setWorkouts(w);
      setWorkoutSummary(ws);
      setCardio(c);
      setCardioSummary(cs);
      setBiometrics(b);
      setBodyMetrics(bm);
      setNutrition(n);
      setNutritionSummary(ns);
      setLastChecked(new Date());
    } catch (err: any) {
      setError(err.message || 'Unable to reach VitalX API.');
    } finally {
      loadingRef.current = false;
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
    const refreshVisible = () => {
      if (document.visibilityState === 'visible') void loadAll();
    };
    const timer = window.setInterval(refreshVisible, 30_000);
    document.addEventListener('visibilitychange', refreshVisible);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', refreshVisible);
    };
  }, [loadAll]);

  const handleRunAI = async () => {
    setAiLoading(true);
    try {
      await api.runAIAnalysis();
      await loadAll();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setAiLoading(false);
    }
  };

  return (
    <div className="min-h-screen lg:flex">
      <aside className="hidden w-64 shrink-0 flex-col justify-between border-r border-borderSubtle/80 bg-surface/70 p-5 lg:fixed lg:inset-y-0 lg:flex">
        <div>
          <div className="mb-9 flex items-center gap-3 px-2">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-pulse/15 text-pulse ring-1 ring-pulse/30">
              <Zap className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-extrabold tracking-tight text-white">VitalX</h1>
              <p className="text-[10px] uppercase tracking-[0.16em] text-slate-500">Recovery, refined</p>
            </div>
          </div>

          <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-600">Workspace</p>
          <nav className="space-y-1" aria-label="Main navigation">
            {NAV.map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  aria-current={active ? 'page' : undefined}
                  className={`group flex w-full items-center gap-3 rounded-xl px-3.5 py-3 text-sm font-medium transition ${
                    active
                      ? 'bg-pulse/10 text-pulse ring-1 ring-pulse/20'
                      : 'text-slate-400 hover:bg-surfaceElevated/70 hover:text-white'
                  }`}
                >
                  <Icon className={`h-4 w-4 ${active ? 'text-pulse' : 'text-slate-500 group-hover:text-slate-200'}`} />
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="rounded-2xl border border-borderSubtle/70 bg-obsidian/50 p-4 text-xs">
          <div className="flex items-center gap-2 font-semibold text-slate-300">
            <span className="h-2 w-2 rounded-full bg-pulse shadow-[0_0_12px_rgba(34,229,139,0.65)]" />
            Your data, connected
          </div>
          <p className="mt-2 leading-relaxed text-slate-500">Hevy · Cardio · OpenScale · Gadgetbridge · MyFitnessPal</p>
          {overview?.has_demo_data && (
            <span className="mt-2 inline-block rounded-md bg-amberWarn/15 px-2 py-0.5 text-[10px] font-semibold text-amberWarn">
              DEMO DATA ACTIVE
            </span>
          )}
        </div>
      </aside>

      <div className="flex min-h-screen min-w-0 flex-col lg:ml-64 lg:flex-1">
        <header className="sticky top-0 z-20 flex min-h-[68px] items-center justify-between border-b border-borderSubtle/80 bg-obsidian/85 px-4 py-3 backdrop-blur-xl sm:px-6 lg:px-8">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-pulse/10 text-pulse lg:hidden">
              <Activity className="h-4 w-4" />
            </div>
            <div>
              <span className="block text-sm font-bold text-white lg:hidden">VitalX</span>
              <span className="hidden text-sm font-semibold text-white lg:block">
                {NAV.find((n) => n.id === tab)?.label}
              </span>
              <span className="hidden text-[11px] text-slate-500 lg:block">Your personal performance overview</span>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <HealthConnectStatus />
            <span className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[10px] font-medium sm:inline-flex ${
              error
                ? 'border-roseAlert/20 bg-roseAlert/5 text-roseAlert'
                : 'border-pulse/20 bg-pulse/5 text-pulse'
            }`}>
              <span className={`h-1.5 w-1.5 rounded-full ${error ? 'bg-roseAlert' : 'bg-pulse'}`} />
              {error ? 'Offline' : lastChecked ? 'Live' : 'Connecting'}
            </span>
            {overview?.last_mobile_sync_at && (
              <span className="hidden text-xs text-slate-400 xl:inline" title={new Date(overview.last_mobile_sync_at).toLocaleString()}>
                Phone sync {new Date(overview.last_mobile_sync_at).toLocaleString([], {
                  month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
                })}
              </span>
            )}
            {lastChecked && (
              <span className="hidden text-xs text-slate-400 md:inline" title="Checks for new server data every 30 seconds">
                Checked {lastChecked.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </span>
            )}
            {overview && hasDashboardRecords(overview) && (
              <span className="hidden rounded-full border border-borderSubtle bg-surface px-3 py-1.5 text-xs text-slate-300 md:inline-flex">
                Readiness <strong className="ml-1.5 text-pulse">{overview.snapshot.score ?? '—'}</strong>
              </span>
            )}
            <button
              type="button"
              onClick={() => setTheme((current) => current === 'dark' ? 'light' : 'dark')}
              className="vx-btn-secondary px-3 py-2 text-xs"
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
              aria-pressed={theme === 'dark'}
              title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
            >
              {theme === 'dark' ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              <span className="hidden md:inline">{theme === 'dark' ? 'Light' : 'Dark'}</span>
            </button>
            <button onClick={loadAll} className="vx-btn-secondary px-3 py-2 text-xs" aria-label="Refresh dashboard">
              <RefreshCw className="h-3.5 w-3.5" /> <span className="hidden sm:inline">Refresh</span>
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1600px] min-w-0 flex-1 px-4 py-5 pb-28 sm:px-6 sm:py-7 sm:pb-28 lg:px-8 lg:py-8 lg:pb-10">
          {error && (
            <div className="mb-5 rounded-xl border border-roseAlert/40 bg-roseAlert/10 p-4">
              <div className="text-sm text-roseAlert mb-2">
                {error} — Make sure the VitalX API is running on port 8000.
              </div>
              <details className="text-xs text-slate-400 mt-2">
                <summary className="cursor-pointer hover:text-slate-200">Debug Info</summary>
                <div className="mt-2 space-y-1 font-mono bg-obsidian/50 p-2 rounded">
                  <div>Protocol: {window.location.protocol}</div>
                  <div>Href: {window.location.href}</div>
                  <div>Origin: {window.location.origin}</div>
                  <div>Is Capacitor: {window.location.protocol === 'capacitor:' ? 'YES' : 'NO'}</div>
                </div>
              </details>
            </div>
          )}

          {loading ? (
            <div className="flex h-64 items-center justify-center text-sm text-slate-400">
              Loading your VitalX metrics...
            </div>
          ) : !overview ? (
            <div className="vx-card flex min-h-[16rem] flex-col items-center justify-center p-6 text-center">
              <Activity className="mb-3 h-8 w-8 text-roseAlert" />
              <h2 className="text-base font-semibold text-white">Dashboard unavailable</h2>
              <p className="mt-1 max-w-md text-sm text-slate-400">Reconnect to the VitalX API, then try loading your metrics again.</p>
              <button onClick={loadAll} className="vx-btn-secondary mt-4 text-xs">
                <RefreshCw className="h-3.5 w-3.5" /> Try again
              </button>
            </div>
          ) : tab === 'overview' ? (
            <OverviewView data={overview} onRunAI={handleRunAI} aiLoading={aiLoading} onNavigate={setTab} />
          ) : tab === 'training' ? (
            <TrainingView workouts={workouts} workoutSummary={workoutSummary} cardio={cardio} cardioSummary={cardioSummary} />
          ) : tab === 'biometrics' ? (
            <BiometricsView biometrics={biometrics} bodyMetrics={bodyMetrics} onRefresh={loadAll} />
          ) : tab === 'nutrition' ? (
            <NutritionView
              entries={nutrition}
              summary={nutritionSummary}
              latestWeightKg={overview.snapshot.latest_weight_kg}
              onRefresh={loadAll}
            />
          ) : tab === 'coach' ? (
            <CoachView insight={overview.insight} onRunAI={handleRunAI} aiLoading={aiLoading} />
          ) : (
            <ConnectionsView hasDemo={overview.has_demo_data} onRefresh={loadAll} />
          )}
        </main>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-30 flex items-center justify-around border-t border-borderSubtle bg-surface/95 px-1 pt-2 pb-[calc(0.5rem+env(safe-area-inset-bottom))] shadow-[0_-12px_32px_rgba(0,0,0,0.28)] backdrop-blur-xl lg:hidden" aria-label="Mobile navigation">
        {NAV.map((item) => {
          const Icon = item.icon;
          const active = tab === item.id;
          const mobileLabel: Record<string, string> = {
            overview: 'Home',
            training: 'Train',
            biometrics: 'Vitals',
            nutrition: 'Food',
            coach: 'Coach',
            connections: 'Sync',
          };
          return (
            <button
              key={item.id}
              onClick={() => setTab(item.id)}
              aria-current={active ? 'page' : undefined}
              aria-label={item.label}
              className={`flex min-w-0 flex-1 flex-col items-center gap-1 rounded-xl px-1 py-1.5 text-[10px] font-medium transition ${
                active ? 'text-pulse' : 'text-slate-500 hover:text-slate-200'
              }`}
            >
              <Icon className={`h-[18px] w-[18px] ${active ? 'drop-shadow-[0_0_8px_rgba(34,229,139,0.45)]' : ''}`} />
              <span className="truncate">{mobileLabel[item.id]}</span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}
