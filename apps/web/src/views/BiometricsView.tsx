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
import { api } from '../api';
import type { BodyMetric, DailyBiometric } from '../types';

interface Props {
  biometrics: DailyBiometric[];
  bodyMetrics: BodyMetric[];
  onRefresh: () => Promise<void>;
}

export const BiometricsView: React.FC<Props> = ({ biometrics, bodyMetrics, onRefresh }) => {
  const [weightInput, setWeightInput] = useState('');
  const [fatInput, setFatInput] = useState('');
  const [notesInput, setNotesInput] = useState('');
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const recentBio = biometrics.slice(-21).map((b) => ({
    ...b,
    label: b.day.slice(5),
    deep_h: b.deep_sleep_min ? Number((b.deep_sleep_min / 60).toFixed(2)) : 0,
    rem_h: b.rem_sleep_min ? Number((b.rem_sleep_min / 60).toFixed(2)) : 0,
    light_h: b.light_sleep_min ? Number((b.light_sleep_min / 60).toFixed(2)) : 0,
  }));

  const weightChart = bodyMetrics.slice(-30).map((m) => ({
    date: m.measured_at.slice(5, 10),
    weight_kg: m.weight_kg,
    moving_avg_7d: m.moving_avg_7d,
    body_fat_pct: m.body_fat_pct,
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
      <div>
        <h2 className="text-xl font-bold text-white">Biometrics & Body Composition</h2>
        <p className="text-xs text-slate-400">Gadgetbridge watch sleep, heart rate & steps (via Health Connect) + Simple Weight Tracker trends</p>
      </div>

      {/* Sleep Stages */}
      <div className="vx-card p-6">
        <div className="mb-4 flex items-center gap-2">
          <Moon className="h-4 w-4 text-cyanGlow" />
          <h3 className="text-sm font-bold text-white">Sleep Stages Breakdown (Hours)</h3>
        </div>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={recentBio}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1b263b" vertical={false} />
              <XAxis dataKey="label" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} />
              <Tooltip
                contentStyle={{ backgroundColor: '#0d1320', border: '1px solid #1f2b42', borderRadius: '12px', fontSize: '12px' }}
              />
              <Bar dataKey="deep_h" stackId="sleep" fill="#38bdf8" name="Deep (h)" />
              <Bar dataKey="rem_h" stackId="sleep" fill="#a78bfa" name="REM (h)" />
              <Bar dataKey="light_h" stackId="sleep" fill="#1e3a5f" name="Light (h)" radius={[4, 4, 0, 0]} />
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
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={recentBio}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1b263b" vertical={false} />
                <XAxis dataKey="label" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0d1320', border: '1px solid #1f2b42', borderRadius: '12px', fontSize: '12px' }}
                />
                <Line type="monotone" dataKey="resting_hr" stroke="#fb7185" strokeWidth={2.5} dot={{ r: 2.5 }} name="Resting HR (bpm)" />
                <Line type="monotone" dataKey="hrv_ms" stroke="#22e58b" strokeWidth={2} dot={false} name="HRV (ms)" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="vx-card p-6">
          <div className="mb-4 flex items-center gap-2">
            <Footprints className="h-4 w-4 text-pulse" />
            <h3 className="text-sm font-bold text-white">Daily Steps (Gadgetbridge Watch)</h3>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={recentBio}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1b263b" vertical={false} />
                <XAxis dataKey="label" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0d1320', border: '1px solid #1f2b42', borderRadius: '12px', fontSize: '12px' }}
                />
                <Bar dataKey="steps" fill="#22e58b" radius={[4, 4, 0, 0]} name="Steps" />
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
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={weightChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1b263b" vertical={false} />
                <XAxis dataKey="date" stroke="#64748b" fontSize={11} />
                <YAxis domain={['auto', 'auto']} stroke="#64748b" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0d1320', border: '1px solid #1f2b42', borderRadius: '12px', fontSize: '12px' }}
                />
                <Scatter dataKey="weight_kg" fill="#94a3b8" name="Weigh-in (kg)" />
                <Line type="monotone" dataKey="moving_avg_7d" stroke="#22e58b" strokeWidth={2.5} dot={false} name="7d Moving Avg" />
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
