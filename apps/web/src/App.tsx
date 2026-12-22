import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  Dumbbell,
  HeartPulse,
  LayoutDashboard,
  Link2,
  RefreshCw,
  Sparkles,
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

const NAV = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'training', label: 'Training', icon: Dumbbell },
  { id: 'biometrics', label: 'Biometrics', icon: HeartPulse },
  { id: 'nutrition', label: 'Nutrition', icon: UtensilsCrossed },
  { id: 'coach', label: 'AI Coach', icon: Sparkles },
  { id: 'connections', label: 'Connections', icon: Link2 },
];

export default function App() {
  const [tab, setTab] = useState('overview');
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
    <div className="flex min-h-screen flex-col lg:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col justify-between border-r border-borderSubtle/80 bg-surface/60 p-5 lg:flex">
        <div>
          <div className="mb-8 flex items-center gap-3 px-2">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-pulse/15 text-pulse ring-1 ring-pulse/30">
              <Zap className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-extrabold tracking-tight text-white">VitalX</h1>
              <p className="text-[11px] text-slate-400">AI Recovery & Performance</p>
            </div>
          </div>

          <nav className="space-y-1">
            {NAV.map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                    active
                      ? 'bg-pulse/15 text-pulse ring-1 ring-pulse/25'
                      : 'text-slate-400 hover:bg-surfaceElevated/70 hover:text-white'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="rounded-xl border border-borderSubtle/70 bg-obsidian/50 p-3.5 text-xs">
          <p className="font-semibold text-slate-300">Connected Sources (5)</p>
          <p className="mt-1 text-slate-500">Hevy • Strava • OpenScale • Gadgetbridge • MyFitnessPal</p>
          {overview?.has_demo_data && (
            <span className="mt-2 inline-block rounded-md bg-amberWarn/15 px-2 py-0.5 text-[10px] font-semibold text-amberWarn">
              DEMO DATA ACTIVE
            </span>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-borderSubtle/80 bg-obsidian/80 px-5 py-3.5 backdrop-blur-md">
          <div className="flex items-center gap-2.5">
            <Activity className="h-5 w-5 text-pulse lg:hidden" />
            <span className="text-sm font-bold text-white lg:hidden">VitalX</span>
            <span className="hidden text-sm font-semibold text-slate-300 lg:inline">
              {NAV.find((n) => n.id === tab)?.label}
            </span>
          </div>
          <div className="flex items-center gap-2">
            {overview?.last_mobile_sync_at && (
              <span className="hidden text-xs text-slate-400 lg:inline" title={new Date(overview.last_mobile_sync_at).toLocaleString()}>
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
              <span className="hidden rounded-full border border-borderSubtle bg-surface px-3 py-1 text-xs text-slate-300 sm:inline-flex">
                Recovery: <strong className="ml-1 text-pulse">{overview.snapshot.score}</strong>
              </span>
            )}
            <button onClick={loadAll} className="vx-btn-secondary px-3 py-1.5 text-xs">
              <RefreshCw className="h-3.5 w-3.5" /> Refresh
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-5 pb-24 lg:p-8 lg:pb-8">
          {error && (
            <div className="mb-5 rounded-xl border border-roseAlert/40 bg-roseAlert/10 p-4 text-sm text-roseAlert">
              {error} — Make sure the VitalX API is running on port 8000.
            </div>
          )}

          {loading || !overview ? (
            <div className="flex h-64 items-center justify-center text-sm text-slate-400">
              Loading your VitalX metrics...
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

      {/* Mobile Bottom Nav */}
      <nav className="fixed bottom-0 left-0 right-0 z-30 flex items-center justify-around border-t border-borderSubtle bg-surface/95 px-2 py-2 backdrop-blur-md lg:hidden">
        {NAV.map((item) => {
          const Icon = item.icon;
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setTab(item.id)}
              className={`flex flex-col items-center gap-0.5 rounded-lg px-2.5 py-1 text-[10px] font-medium ${
                active ? 'text-pulse' : 'text-slate-400'
              }`}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </button>
          );
        })}
      </nav>
    </div>
  );
}
