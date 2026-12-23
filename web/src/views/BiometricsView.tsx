import React, { useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  LineChart,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Footprints, HeartPulse, Moon, Plus, Scale } from 'lucide-react';
import { createChartTooltipFormatter } from '../components/ChartTooltip';
import { SleepChartTooltip } from '../components/SleepChartTooltip';
import { ChartPeriodToggle } from '../components/ChartPeriodToggle';
import { average, groupByPeriod, type ChartPeriod } from '../chartPeriods';
import { api } from '../api';
import type { BodyMetric, DailyBiometric } from '../types';

interface Props {
  biometrics: DailyBiometric[];
  bodyMetrics: BodyMetric[];
  onRefresh: () => Promise<void>;
}

export const BiometricsView: React.FC<Props> = ({ biometrics, bodyMetrics, onRefresh }) => {
  const [period, setPeriod] = useState<ChartPeriod>('daily');
  const [weightInput, setWeightInput] = useState('');
  const [fatInput, setFatInput] = useState('');
  const [notesInput, setNotesInput] = useState('');
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const bucketsToShow = period === 'daily' ? 30 : 12;
  const recentBio = groupByPeriod(biometrics, period, (item) => item.day)
    .slice(-bucketsToShow)
    .map(({ label, items }) => ({
      label,
      deep_h: average(items.map((item) => item.deep_sleep_min == null ? null : item.deep_sleep_min / 60)),
      rem_h: average(items.map((item) => item.rem_sleep_min == null ? null : item.rem_sleep_min / 60)),
      light_h: average(items.map((item) => item.light_sleep_min == null ? null : item.light_sleep_min / 60)),
      resting_hr: average(items.map((item) => item.resting_hr)),
      hrv_ms: average(items.map((item) => item.hrv_ms)),
      steps: average(items.map((item) => item.steps)),
    }));

  const weightChart = groupByPeriod(bodyMetrics, period, (item) => item.measured_at)
    .slice(-bucketsToShow)
    .map(({ label, items }) => ({
      date: label,
      weight_kg: average(items.map((item) => item.weight_kg)),
      moving_avg_7d: average(items.map((item) => item.moving_avg_7d)),
      body_fat_pct: average(items.map((item) => item.body_fat_pct)),
    }));

  const handleLogWeight = async (e: React.FormEvent) => {
    e.preventDefault();
    const w = parseFloat(weightInput);
    if (Number.isNaN(w) || w < 20 || w > 350) return;
    setSaving(true);
    setMsg(null);
    try {
      await api.logWeight({
        weight_kg: w,
        body_fat_pct: fatInput ? parseFloat(fatInput) : null,
        notes: notesInput || undefined,
      });
      setWeightInput('');
      setFatInput('');
      setNotesInput('');
      setMsg(`Logged ${w.toFixed(1)} kg!`);
      await onRefresh();
    } catch (err: any) {
      setMsg(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white">Biometrics & Body Composition</h2>
          <p className="mt-1 text-xs text-slate-400">
            Sleep, heart rate, activity and body composition · grouped by {period === 'daily' ? 'day' : period === 'weekly' ? 'week' : 'month'}
          </p>
        </div>
        <ChartPeriodToggle value={period} onChange={setPeriod} />
      </div>

      {/* Sleep Stages */}
      <div className="vx-card p-6">
        <div className="mb-4 flex items-center gap-2">
          <Moon className="h-4 w-4 text-cyanGlow" />
          <h3 className="text-sm font-bold text-white">Sleep stages (average hours)</h3>
        </div>
        <div className="h-64 min-w-0 sm:h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={recentBio}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--vx-chart-grid)" vertical={false} />
              <XAxis dataKey="label" stroke="#64748b" fontSize={10} interval={period === 'daily' ? 5 : 0} />
              <YAxis stroke="#64748b" fontSize={11} />
              <Tooltip content={<SleepChartTooltip />} />
              <Bar dataKey="light_h" stackId="sleep" fill="var(--vx-chart-deep)" name="Light (h)" />
              <Bar dataKey="rem_h" stackId="sleep" fill="var(--vx-chart-violet)" name="REM (h)" />
              <Bar dataKey="deep_h" stackId="sleep" fill="var(--vx-chart-cyan)" name="Deep (h)" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* RHR + Steps */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="vx-card p-6">
          <div className="mb-4 flex items-center gap-2">
            <HeartPulse className="h-4 w-4 text-roseAlert" />
            <h3 className="text-sm font-bold text-white">Resting Heart Rate & HRV</h3>
          </div>
          <div className="h-60 min-w-0 sm:h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={recentBio}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--vx-chart-grid)" vertical={false} />
                <XAxis dataKey="label" stroke="#64748b" fontSize={10} interval={period === 'daily' ? 5 : 0} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip formatter={createChartTooltipFormatter({ resting_hr: 'bpm', hrv_ms: 'ms' })} />
                <Line type="monotone" dataKey="resting_hr" stroke="var(--vx-chart-rose)" strokeWidth={2.5} dot={{ r: 2.5 }} name="Resting HR (bpm)" />
                <Line type="monotone" dataKey="hrv_ms" stroke="var(--vx-chart-green)" strokeWidth={2} dot={false} name="HRV (ms)" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="vx-card p-6">
          <div className="mb-4 flex items-center gap-2">
            <Footprints className="h-4 w-4 text-pulse" />
            <h3 className="text-sm font-bold text-white">Average daily steps (Gadgetbridge Watch)</h3>
          </div>
          <div className="h-60 min-w-0 sm:h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={recentBio}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--vx-chart-grid)" vertical={false} />
                <XAxis dataKey="label" stroke="#64748b" fontSize={10} interval={period === 'daily' ? 5 : 0} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip formatter={createChartTooltipFormatter({ steps: 'steps' })} />
                <Bar dataKey="steps" fill="var(--vx-chart-green)" radius={[4, 4, 0, 0]} name="Steps" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Body Weight + Quick Log */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="vx-card p-6 xl:col-span-8">
          <div className="mb-4 flex items-center gap-2">
            <Scale className="h-4 w-4 text-violetLift" />
            <h3 className="text-sm font-bold text-white">Body Weight Trend vs 7-Day Moving Average</h3>
          </div>
          <div className="h-64 min-w-0 sm:h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={weightChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--vx-chart-grid)" vertical={false} />
                <XAxis dataKey="date" stroke="#64748b" fontSize={10} interval={period === 'daily' ? 5 : 0} />
                <YAxis domain={['auto', 'auto']} stroke="#64748b" fontSize={11} />
                <Tooltip formatter={createChartTooltipFormatter({ weight_kg: 'kg', moving_avg_7d: 'kg', body_fat_pct: '%' })} />
                <Scatter dataKey="weight_kg" fill="var(--vx-chart-neutral)" name="Weigh-in (kg)" />
                <Line type="monotone" dataKey="moving_avg_7d" stroke="var(--vx-chart-green)" strokeWidth={2.5} dot={false} name="7d Moving Avg" />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="vx-card p-6 xl:col-span-4">
          <h3 className="mb-1 text-sm font-bold text-white">Quick Weight Log</h3>
          <p className="mb-4 text-xs text-slate-400">Skip CSV export anytime by logging straight into VitalX</p>
          <form onSubmit={handleLogWeight} className="space-y-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Weight (kg) *</label>
              <input
                type="number"
                step="0.1"
                required
                placeholder="e.g. 77.2"
                value={weightInput}
                onChange={(e) => setWeightInput(e.target.value)}
                className="vx-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Body Fat % (optional)</label>
              <input
                type="number"
                step="0.1"
                placeholder="e.g. 16.0"
                value={fatInput}
                onChange={(e) => setFatInput(e.target.value)}
                className="vx-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Notes</label>
              <input
                type="text"
                placeholder="Morning fasted weigh-in"
                value={notesInput}
                onChange={(e) => setNotesInput(e.target.value)}
                className="vx-input"
              />
            </div>
            <button type="submit" disabled={saving} className="vx-btn-primary w-full">
              <Plus className="h-4 w-4" />
              {saving ? 'Saving...' : 'Log Weight'}
            </button>
            {msg && <p className="text-center text-xs text-pulse">{msg}</p>}
          </form>
        </div>
      </div>
    </div>
  );
};
