import React, { useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, ChevronDown, ChevronUp, Dumbbell, Trophy } from 'lucide-react';
import { createChartTooltipFormatter } from '../components/ChartTooltip';
import { ChartPeriodToggle } from '../components/ChartPeriodToggle';
import { average, groupByPeriod, type ChartPeriod } from '../chartPeriods';
import type { CardioActivity, CardioSummary, Workout, WorkoutSummary } from '../types';

interface Props {
  workouts: Workout[];
  workoutSummary: WorkoutSummary | null;
  cardio: CardioActivity[];
  cardioSummary: CardioSummary | null;
}

export const TrainingView: React.FC<Props> = ({ workouts, workoutSummary, cardio, cardioSummary }) => {
  const [tab, setTab] = useState<'strength' | 'cardio'>('strength');
  const [period, setPeriod] = useState<ChartPeriod>('daily');
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [cardioTypeFilter, setCardioTypeFilter] = useState<string>('All');
  const bucketsToShow = period === 'daily' ? 30 : 12;
  const totalSets = workouts.reduce((sum, w) => sum + (w.total_sets || 0), 0);
  const avgDurationMin = workouts.length
    ? Math.round(workouts.reduce((sum, w) => sum + (w.duration_minutes || 0), 0) / workouts.length)
    : 0;
  const cardioTypes = ['All', ...Array.from(new Set(cardio.map((c) => c.activity_type)))];
  const filteredCardio = cardioTypeFilter === 'All'
    ? cardio
    : cardio.filter((c) => c.activity_type === cardioTypeFilter);
  const filteredTrend = cardioTypeFilter === 'All'
    ? (cardioSummary?.trend ?? [])
    : (cardioSummary?.trend ?? []).filter((t) => t.type === cardioTypeFilter);
  const volumeTrend = groupByPeriod(workoutSummary?.volume_trend ?? [], period, (item) => item.date)
    .slice(-bucketsToShow)
    .map(({ key, label, items }) => ({
      key,
      label,
      volume_kg: items.reduce((total, item) => total + item.volume_kg, 0),
      duration_min: items.reduce((total, item) => total + item.duration_min, 0),
      avg_rpe: average(items.map((item) => item.avg_rpe)),
    }));
  const cardioTrend = groupByPeriod(filteredTrend, period, (item) => item.date)
    .slice(-bucketsToShow)
    .map(({ key, label, items }) => ({
      key,
      label,
      distance_km: items.reduce((total, item) => total + item.distance_km, 0),
      duration_min: items.reduce((total, item) => total + item.duration_min, 0),
      avg_hr: average(items.map((item) => item.avg_hr)),
    }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white">Training & Endurance</h2>
          <p className="text-xs text-slate-400">Strength logs from Hevy and cardio activity from Health Connect</p>
        </div>
        <div className="inline-flex rounded-xl border border-borderSubtle bg-surface p-1">
          <button
            onClick={() => setTab('strength')}
            className={`flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold transition ${
              tab === 'strength' ? 'bg-violetLift/20 text-violetLift' : 'text-slate-400 hover:text-white'
            }`}
          >
            <Dumbbell className="h-3.5 w-3.5" /> Hevy Strength
          </button>
          <button
            onClick={() => setTab('cardio')}
            className={`flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold transition ${
              tab === 'cardio' ? 'bg-cyanGlow/20 text-cyanGlow' : 'text-slate-400 hover:text-white'
            }`}
          >
            <Activity className="h-3.5 w-3.5" /> Cardio
          </button>
        </div>
      </div>

      {tab === 'strength' ? (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="vx-card p-5">
              <p className="text-xs uppercase text-slate-400">Total Tonnage</p>
              <p className="mt-1 text-2xl font-bold text-violetLift">
                {(workoutSummary?.total_volume_kg ?? 0).toLocaleString()} kg
              </p>
            </div>
            <div className="vx-card p-5">
              <p className="text-xs uppercase text-slate-400">Tracked Sessions</p>
              <p className="mt-1 text-2xl font-bold text-white">{workoutSummary?.total_workouts ?? workouts.length}</p>
            </div>
            <div className="vx-card p-5">
              <p className="text-xs uppercase text-slate-400">Total Sets · Avg Session</p>
              <p className="mt-1 text-2xl font-bold text-pulse">
                {totalSets.toLocaleString()} <span className="text-sm font-medium text-slate-400">· {avgDurationMin} min</span>
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
            <div className="vx-card p-6 xl:col-span-7">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-sm font-bold text-white">Training volume</h3>
                  <p className="mt-1 text-xs text-slate-400">
                    {workoutSummary?.total_workouts ?? 0} sessions · {(workoutSummary?.total_volume_kg ?? 0).toLocaleString()} kg total
                  </p>
                </div>
                <ChartPeriodToggle value={period} onChange={setPeriod} />
              </div>
              <div className="h-60 min-w-0 sm:h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={volumeTrend}>
                    <defs>
                      <linearGradient id="volGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="var(--vx-chart-violet)" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="var(--vx-chart-violet)" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--vx-chart-grid)" vertical={false} />
                    <XAxis dataKey="label" stroke="#64748b" fontSize={10} interval={period === 'daily' ? 5 : 0} />
                    <YAxis stroke="#64748b" fontSize={11} />
                    <Tooltip formatter={createChartTooltipFormatter({ volume_kg: 'kg', duration_min: 'min', avg_rpe: 'RPE' })} />
                    <Area type="monotone" dataKey="volume_kg" stroke="var(--vx-chart-violet)" strokeWidth={2.5} fill="url(#volGrad)" name="Volume (kg)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="vx-card p-6 xl:col-span-5">
              <h3 className="mb-1 text-sm font-bold text-white">Volume by muscle group</h3>
              <p className="mb-4 text-xs text-slate-400">Working set tonnage distribution</p>
              <div className="h-60 min-w-0 sm:h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={workoutSummary?.muscle_breakdown ?? []} layout="vertical" margin={{ left: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--vx-chart-grid)" horizontal={false} />
                    <XAxis type="number" stroke="#64748b" fontSize={11} />
                    <YAxis type="category" dataKey="muscle" stroke="#94a3b8" fontSize={11} width={76} />
                    <Tooltip formatter={createChartTooltipFormatter({ volume_kg: 'kg' })} />
                    <Bar dataKey="volume_kg" fill="var(--vx-chart-violet)" radius={[0, 6, 6, 0]} name="Volume (kg)" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* PR Highlights */}
          <div className="vx-card p-6">
            <h3 className="mb-4 flex items-center gap-2 text-sm font-bold text-white">
              <Trophy className="h-4 w-4 text-amberWarn" /> Estimated 1RM Highlights
            </h3>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {(workoutSummary?.personal_records ?? []).slice(0, 8).map((pr) => (
                <div key={pr.exercise} className="rounded-xl border border-borderSubtle/70 bg-obsidian/50 p-3.5">
                  <p className="text-xs font-medium text-violetLift">{pr.muscle_group}</p>
                  <p className="mt-0.5 truncate text-sm font-semibold text-white">{pr.exercise}</p>
                  <p className="mt-2 text-lg font-bold text-pulse">{pr.est_1rm} kg</p>
                  <p className="text-[11px] text-slate-500">
                    Best set: {pr.weight_kg} kg × {pr.reps} • {pr.date}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Expandable Workout Log */}
          <div className="vx-card p-6">
            <h3 className="mb-4 text-sm font-bold text-white">Recent Hevy Workouts</h3>
            <div className="space-y-2.5">
              {workouts.map((w) => {
                const open = expandedId === w.id;
                return (
                  <div key={w.id} className="overflow-hidden rounded-xl border border-borderSubtle/70 bg-obsidian/40">
                    <button
                      onClick={() => setExpandedId(open ? null : w.id)}
                      className="flex w-full items-center justify-between gap-4 p-4 text-left transition hover:bg-surfaceElevated/50"
                    >
                      <div>
                        <p className="text-sm font-semibold text-white">{w.title}</p>
                        <p className="mt-0.5 text-xs text-slate-400">
                          {new Date(w.started_at).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' })} •{' '}
                          {w.duration_minutes.toFixed(0)} min • {w.total_sets} sets • RPE {w.avg_rpe ?? '—'}
                        </p>
                      </div>
                      <div className="flex items-center gap-4">
                        <span className="text-sm font-bold text-violetLift">{w.total_volume_kg.toLocaleString()} kg</span>
                        {open ? <ChevronUp className="h-4 w-4 text-slate-400" /> : <ChevronDown className="h-4 w-4 text-slate-400" />}
                      </div>
                    </button>
                    {open && (
                      <div className="border-t border-borderSubtle/70 bg-obsidian/60 p-4">
                        {w.workout_url && (
                          <a href={w.workout_url} target="_blank" rel="noreferrer"
                            className="mb-3 inline-block text-xs font-semibold text-violetLift hover:underline">
                            Open shared workout in Hevy
                          </a>
                        )}
                        {w.sets.length === 0 && (
                          <p className="mb-3 text-xs text-slate-400">
                            Session synced. Set details are pending or unavailable.
                          </p>
                        )}
                        <div className="overflow-x-auto">
                          <table className="w-full text-left text-xs">
                            <thead className="text-slate-500">
                              <tr>
                                <th className="pb-2">Exercise</th>
                                <th className="pb-2">Muscle</th>
                                <th className="pb-2">Set</th>
                                <th className="pb-2">Weight</th>
                                <th className="pb-2">Reps</th>
                                <th className="pb-2">RPE</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-borderSubtle/40 text-slate-300">
                              {w.sets.map((st) => (
                                <tr key={st.id}>
                                  <td className="py-1.5 font-medium text-white">
                                    {st.exercise_name}{' '}
                                    {st.is_pr && (
                                      <span className="ml-1 rounded bg-amberWarn/20 px-1.5 py-0.5 text-[10px] font-semibold text-amberWarn">
                                        PR
                                      </span>
                                    )}
                                  </td>
                                  <td className="py-1.5 text-slate-400">{st.muscle_group}</td>
                                  <td className="py-1.5">{st.set_index}</td>
                                  <td className="py-1.5">{st.weight_kg} kg</td>
                                  <td className="py-1.5">{st.reps}</td>
                                  <td className="py-1.5">{st.rpe ?? '—'}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="vx-card p-5">
              <p className="text-xs uppercase text-slate-400">Total Distance</p>
              <p className="mt-1 text-2xl font-bold text-cyanGlow">{cardioSummary?.total_distance_km ?? 0} km</p>
            </div>
            <div className="vx-card p-5">
              <p className="text-xs uppercase text-slate-400">Total Moving Time</p>
              <p className="mt-1 text-2xl font-bold text-white">{Math.round(cardioSummary?.total_minutes ?? 0)} min</p>
            </div>
            <div className="vx-card p-5">
              <p className="text-xs uppercase text-slate-400">Elevation Gain</p>
              <p className="mt-1 text-2xl font-bold text-pulse">{Math.round(cardioSummary?.total_elevation_m ?? 0)} m</p>
            </div>
          </div>

          <div className="vx-card p-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-bold text-white">Distance & average heart rate</h3>
                <p className="mt-1 text-xs text-slate-400">Cardio totals by {period === 'daily' ? 'day' : period === 'weekly' ? 'week' : 'month'}</p>
              </div>
              <ChartPeriodToggle value={period} onChange={setPeriod} />
            </div>
            <div className="h-64 min-w-0 sm:h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={cardioTrend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--vx-chart-grid)" vertical={false} />
                  <XAxis dataKey="label" stroke="#64748b" fontSize={10} interval={period === 'daily' ? 5 : 0} />
                  <YAxis stroke="#64748b" fontSize={11} />
                  <Tooltip formatter={createChartTooltipFormatter({ distance_km: 'km', duration_min: 'min', avg_hr: 'bpm' })} />
                  <Bar dataKey="distance_km" fill="var(--vx-chart-cyan)" radius={[6, 6, 0, 0]} name="Distance (km)" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="vx-card p-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-bold text-white">Cardio Activity Log</h3>
              <div className="flex flex-wrap gap-1.5">
                {cardioTypes.map((typeName) => (
                  <button
                    key={typeName}
                    onClick={() => setCardioTypeFilter(typeName)}
                    className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                      cardioTypeFilter === typeName
                        ? 'border-cyanGlow/40 bg-cyanGlow/15 text-cyanGlow'
                        : 'border-borderSubtle bg-obsidian/40 text-slate-400 hover:text-white'
                    }`}
                  >
                    {typeName}
                  </button>
                ))}
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-borderSubtle text-slate-500">
                  <tr>
                    <th className="pb-2.5">Activity</th>
                    <th className="pb-2.5">Type</th>
                    <th className="pb-2.5">Date</th>
                    <th className="pb-2.5">Distance</th>
                    <th className="pb-2.5">Time</th>
                    <th className="pb-2.5">Avg HR</th>
                    <th className="pb-2.5">Pace</th>
                    <th className="pb-2.5">Calories</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-borderSubtle/40 text-slate-300">
                  {filteredCardio.map((c) => (
                    <tr key={c.id} className="hover:bg-obsidian/40">
                      <td className="py-2.5 font-semibold text-white">{c.name}</td>
                      <td className="py-2.5 text-cyanGlow">{c.activity_type}</td>
                      <td className="py-2.5">{new Date(c.started_at).toLocaleDateString()}</td>
                      <td className="py-2.5 font-medium">{c.distance_km.toFixed(2)} km</td>
                      <td className="py-2.5">{c.duration_minutes.toFixed(0)} min</td>
                      <td className="py-2.5">{c.avg_hr ? `${Math.round(c.avg_hr)} bpm` : '—'}</td>
                      <td className="py-2.5">{c.avg_pace_min_km ? `${c.avg_pace_min_km.toFixed(2)} /km` : '—'}</td>
                      <td className="py-2.5">{c.calories ? `${Math.round(c.calories)} kcal` : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
