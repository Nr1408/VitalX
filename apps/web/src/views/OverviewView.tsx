import React from 'react';
import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  Dumbbell,
  Flame,
  HeartPulse,
  Moon,
  Scale,
  Smartphone,
  Sparkles,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import { RecoveryRing } from '../components/RecoveryRing';
import { hasDashboardRecords } from '../dashboardData';
import type { OverviewResponse } from '../types';

interface Props {
  data: OverviewResponse;
  onRunAI: () => void;
  aiLoading: boolean;
  onNavigate: (tab: string) => void;
}

export const OverviewView: React.FC<Props> = ({ data, onRunAI, aiLoading, onNavigate }) => {
  const { snapshot: s, insight, recovery_series, recent_timeline } = data;

  if (!hasDashboardRecords(data)) {
    return (
      <div className="vx-card max-w-2xl p-6 sm:p-8">
        <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-pulse/15 text-pulse">
          <Smartphone className="h-6 w-6" />
        </div>
        <h2 className="text-xl font-bold text-white">No fitness records yet</h2>
        <p className="mt-2 text-sm leading-relaxed text-slate-300">
          Health Connect records are read by VitalX Mobile on Android. This dashboard will show them after the phone syncs to this backend.
        </p>
        <p className="mt-2 text-sm leading-relaxed text-slate-400">
          {data.last_mobile_sync_at
            ? 'A phone sync was received, but no fitness records are available yet.'
            : 'No phone sync has reached this backend yet.'}
        </p>
        <button onClick={() => onNavigate('connections')} className="vx-btn-secondary mt-5 text-xs">
          View Connections
        </button>
      </div>
    );
  }

  const chartData = recovery_series.slice(-14).map((p) => ({
    ...p,
    label: p.day.slice(5),
  }));

  const kpis = [
    {
      label: 'Sleep Duration',
      value: s.sleep_hours_latest != null ? `${s.sleep_hours_latest.toFixed(1)}h` : '—',
      sub: s.sleep_baseline != null ? `14d avg ${s.sleep_baseline.toFixed(1)}h • Gadgetbridge` : 'Gadgetbridge',
      icon: Moon,
      accent: 'text-cyanGlow',
      bg: 'bg-cyanGlow/10',
    },
    {
      label: 'Resting HR',
      value: s.rhr_latest != null ? `${Math.round(s.rhr_latest)} bpm` : '—',
      sub:
        s.rhr_baseline != null
          ? `${(s.rhr_latest! - s.rhr_baseline).toFixed(1)} vs ${s.rhr_baseline.toFixed(0)} bpm avg`
          : 'Gadgetbridge Watch',
      icon: HeartPulse,
      accent: 'text-roseAlert',
      bg: 'bg-roseAlert/10',
    },
    {
      label: '7d Training Load',
      value: `${Math.round(s.week_strength_load + s.week_cardio_load)}`,
      sub: `ACWR ${s.acwr.toFixed(2)} • ${s.week_cardio_km.toFixed(1)} km cardio`,
      icon: Flame,
      accent: 'text-amberWarn',
      bg: 'bg-amberWarn/10',
    },
    {
      label: 'Body Weight',
      value: s.latest_weight_kg != null ? `${s.latest_weight_kg.toFixed(1)} kg` : '—',
      sub:
        s.weight_delta_14d != null
          ? `${s.weight_delta_14d > 0 ? '+' : ''}${s.weight_delta_14d.toFixed(2)} kg (14d)`
          : 'Weight Tracker',
      icon: Scale,
      accent: 'text-violetLift',
      bg: 'bg-violetLift/10',
    },
  ];

  const componentBars = [
    { label: 'Sleep Quality', val: s.sleep_component, color: 'bg-cyanGlow', weight: '40%' },
    { label: 'Resting HR & HRV', val: s.rhr_component, color: 'bg-pulse', weight: '30%' },
    { label: 'Load Balance (ACWR)', val: s.load_component, color: 'bg-violetLift', weight: '30%' },
  ];

  return (
    <div className="space-y-6">
      {/* Top Hero Grid */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="vx-card flex flex-col justify-between p-6 xl:col-span-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">Daily Readiness</h2>
              <p className="text-xs text-slate-500">Ref: {s.reference_day}</p>
            </div>
            <span className="rounded-lg border border-borderSubtle bg-obsidian/60 px-2.5 py-1 text-xs font-medium text-slate-300">
              ACWR {s.acwr.toFixed(2)}
            </span>
          </div>

          <div className="my-5">
            <RecoveryRing score={s.score} status={s.status} headline={s.headline} />
          </div>

          <div className="space-y-3 border-t border-borderSubtle/70 pt-4">
            {componentBars.map((b) => (
              <div key={b.label}>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="text-slate-300">
                    {b.label} <span className="text-slate-500">({b.weight})</span>
                  </span>
                  <span className="font-semibold text-white">{Math.round(b.val)}%</span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-obsidian">
                  <div
                    className={`h-full rounded-full ${b.color} transition-all duration-700`}
                    style={{ width: `${Math.min(100, Math.max(5, b.val))}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* AI Daily Brief */}
        <div className="vx-card flex flex-col justify-between p-6 xl:col-span-8">
          <div>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-pulse/15 text-pulse">
                  <Sparkles className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-white">AI Recovery Brief</h2>
                  <p className="text-xs text-slate-400">
                    Engine: <span className="font-medium uppercase text-slate-300">{insight.provider}</span> • Synthesizing all 5 sources
                  </p>
                </div>
              </div>
              <div className="flex gap-2">
                <button onClick={onRunAI} disabled={aiLoading} className="vx-btn-primary text-xs">
                  <Sparkles className="h-3.5 w-3.5" />
                  {aiLoading ? 'Analyzing...' : 'Refresh AI Brief'}
                </button>
                <button onClick={() => onNavigate('coach')} className="vx-btn-secondary text-xs">
                  Ask Coach
                </button>
              </div>
            </div>

            <p className="mt-4 rounded-xl border border-borderSubtle/70 bg-obsidian/50 p-4 text-sm leading-relaxed text-slate-200">
              {insight.summary}
            </p>

            <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
              <div className="rounded-xl border border-pulse/20 bg-pulse/5 p-3.5">
                <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-pulse">
                  <TrendingUp className="h-3.5 w-3.5" /> Wins
                </p>
                <ul className="space-y-1.5 text-xs text-slate-300">
                  {insight.wins.map((w, i) => (
                    <li key={i}>• {w}</li>
                  ))}
                </ul>
              </div>

              <div className="rounded-xl border border-amberWarn/20 bg-amberWarn/5 p-3.5">
                <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-amberWarn">
                  <TrendingDown className="h-3.5 w-3.5" /> Watch Out
                </p>
                <ul className="space-y-1.5 text-xs text-slate-300">
                  {insight.risks.map((r, i) => (
                    <li key={i}>• {r}</li>
                  ))}
                </ul>
              </div>

              <div className="rounded-xl border border-cyanGlow/20 bg-cyanGlow/5 p-3.5">
                <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-cyanGlow">
                  <Activity className="h-3.5 w-3.5" /> Action Plan
                </p>
                <ul className="space-y-1.5 text-xs text-slate-300">
                  {insight.recommendations.map((rec, i) => (
                    <li key={i}>• {rec}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>

          {/* Source Mini Pills */}
          <div className="mt-5 flex flex-wrap gap-2 border-t border-borderSubtle/70 pt-4 text-xs text-slate-400">
            <span className="rounded-lg bg-obsidian/70 px-2.5 py-1">
              Hevy: <strong className="text-slate-200">{data.counts.workouts}</strong> workouts
            </span>
            <span className="rounded-lg bg-obsidian/70 px-2.5 py-1">
              Strava: <strong className="text-slate-200">{data.counts.cardio}</strong> activities
            </span>
            <span className="rounded-lg bg-obsidian/70 px-2.5 py-1">
              Weight Tracker: <strong className="text-slate-200">{data.counts.weights}</strong> logs
            </span>
            <span className="rounded-lg bg-obsidian/70 px-2.5 py-1">
              Gadgetbridge: <strong className="text-slate-200">{data.counts.biometrics}</strong> days
            </span>
            <span className="rounded-lg bg-obsidian/70 px-2.5 py-1">
              MyFitnessPal: <strong className="text-pulse">{s.calories_avg_7d ? `${Math.round(s.calories_avg_7d)} kcal` : `${data.counts.nutrition ?? 0} logs`}</strong>
              {s.protein_avg_7d ? ` • ${Math.round(s.protein_avg_7d)}g P` : ''}
            </span>
          </div>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="vx-card flex items-start justify-between p-5">
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{k.label}</p>
                <p className="mt-2 text-2xl font-bold text-white">{k.value}</p>
                <p className="mt-1 text-xs text-slate-500">{k.sub}</p>
              </div>
              <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${k.bg} ${k.accent}`}>
                <Icon className="h-5 w-5" />
              </div>
            </div>
          );
        })}
      </div>

      {/* Chart + Timeline */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="vx-card p-6 xl:col-span-8">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-white">Recovery Score vs Training Load (14d)</h3>
              <p className="text-xs text-slate-400">Combined Hevy strength + Strava cardio load against daily recovery</p>
            </div>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={chartData}>
                <defs>
                  <linearGradient id="recGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#22e58b" stopOpacity={0.32} />
                    <stop offset="95%" stopColor="#22e58b" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1b263b" vertical={false} />
                <XAxis dataKey="label" stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
                <YAxis yAxisId="left" stroke="#64748b" fontSize={12} domain={[0, 100]} tickLine={false} axisLine={false} />
                <YAxis yAxisId="right" orientation="right" stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0d1320',
                    border: '1px solid #1f2b42',
                    borderRadius: '12px',
                    fontSize: '12px',
                  }}
                />
                <Bar yAxisId="right" dataKey="strength_load" stackId="load" fill="#a78bfa" name="Strength Load" radius={[0, 0, 0, 0]} />
                <Bar yAxisId="right" dataKey="cardio_load" stackId="load" fill="#38bdf8" name="Cardio Load" radius={[4, 4, 0, 0]} />
                <Area
                  yAxisId="left"
                  type="monotone"
                  dataKey="score"
                  stroke="#22e58b"
                  strokeWidth={2.5}
                  fill="url(#recGrad)"
                  name="Recovery Score"
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="vx-card p-6 xl:col-span-4">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-base font-bold text-white">Recent Feed</h3>
            <span className="text-xs text-slate-500">All sources</span>
          </div>
          <div className="space-y-3">
            {recent_timeline.map((item) => {
              const Icon = item.kind === 'workout' ? Dumbbell : item.kind === 'cardio' ? Activity : Scale;
              const tone =
                item.kind === 'workout'
                  ? 'bg-violetLift/15 text-violetLift'
                  : item.kind === 'cardio'
                  ? 'bg-cyanGlow/15 text-cyanGlow'
                  : 'bg-pulse/15 text-pulse';
              return (
                <div
                  key={item.id}
                  className="flex items-start gap-3 rounded-xl border border-borderSubtle/60 bg-obsidian/40 p-3"
                >
                  <div className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${tone}`}>
                    <Icon className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-sm font-semibold text-white">{item.title}</p>
                      <span className="shrink-0 text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                        {item.source}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400">{item.subtitle}</p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      {new Date(item.timestamp).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};
