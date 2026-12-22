import React, { useState } from 'react';
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Droplets, Flame, Plus, UtensilsCrossed } from 'lucide-react';
import { createChartTooltipFormatter } from '../components/ChartTooltip';
import { ChartPeriodToggle } from '../components/ChartPeriodToggle';
import { average, groupByPeriod, type ChartPeriod } from '../chartPeriods';
import { api } from '../api';
import type { NutritionEntry, NutritionSummary } from '../types';

interface Props {
  entries: NutritionEntry[];
  summary: NutritionSummary | null;
  latestWeightKg: number | null;
  onRefresh: () => Promise<void>;
}

export const NutritionView: React.FC<Props> = ({ entries, summary, latestWeightKg, onRefresh }) => {
  const [period, setPeriod] = useState<ChartPeriod>('daily');
  const [mealName, setMealName] = useState('Lunch');
  const [calories, setCalories] = useState('');
  const [protein, setProtein] = useState('');
  const [carbs, setCarbs] = useState('');
  const [fat, setFat] = useState('');
  const [water, setWater] = useState('');
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const avg = summary?.avg_7d;
  const calTarget = summary?.calorie_target ?? 2350;
  const protTarget = summary?.protein_target_g ?? 165;
  const proteinPerKg = avg && latestWeightKg ? (avg.protein_g / latestWeightKg).toFixed(2) : '—';

  const macroTotalKcal = avg ? avg.protein_g * 4 + avg.carbs_g * 4 + avg.fat_g * 9 : 1;
  const pPct = avg ? Math.round(((avg.protein_g * 4) / macroTotalKcal) * 100) : 0;
  const cPct = avg ? Math.round(((avg.carbs_g * 4) / macroTotalKcal) * 100) : 0;
  const fPct = avg ? Math.max(0, 100 - pPct - cPct) : 0;

  const chartData = groupByPeriod(summary?.daily_trend ?? [], period, (item) => item.day)
    .slice(period === 'daily' ? -30 : -12)
    .map(({ label, items }) => ({
      label,
      calories: average(items.map((item) => item.calories)),
      protein_g: average(items.map((item) => item.protein_g)),
    }));

  const handleLogMeal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!calories) return;
    setSaving(true);
    setMsg(null);
    try {
      await api.logMeal({
        meal_name: mealName,
        calories: parseFloat(calories),
        protein_g: parseFloat(protein || '0'),
        carbs_g: parseFloat(carbs || '0'),
        fat_g: parseFloat(fat || '0'),
        water_ml: water ? parseFloat(water) : null,
      });
      setCalories('');
      setProtein('');
      setCarbs('');
      setFat('');
      setWater('');
      setMsg(`Logged ${mealName} to VitalX.`);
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
          <h2 className="text-xl font-bold text-white">Nutrition & Macros</h2>
          <p className="mt-1 text-xs text-slate-400">
            MyFitnessPal intake and hydration · charted by {period === 'daily' ? 'day' : period === 'weekly' ? 'week' : 'month'}
          </p>
        </div>
        <ChartPeriodToggle value={period} onChange={setPeriod} />
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="vx-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase text-slate-400">7d Avg Calories</span>
            <Flame className="h-4 w-4 text-amberWarn" />
          </div>
          <p className="mt-2 text-2xl font-bold text-white">{avg?.calories ?? 0} kcal</p>
          <p className="mt-1 text-xs text-slate-500">Target: {calTarget} kcal/day</p>
        </div>

        <div className="vx-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase text-slate-400">7d Avg Protein</span>
            <UtensilsCrossed className="h-4 w-4 text-pulse" />
          </div>
          <p className="mt-2 text-2xl font-bold text-pulse">{avg?.protein_g ?? 0} g</p>
          <p className="mt-1 text-xs text-slate-500">{proteinPerKg} g/kg • Target {protTarget} g</p>
        </div>

        <div className="vx-card p-5">
          <span className="text-xs uppercase text-slate-400">Macro Split (7d)</span>
          <p className="mt-2 text-lg font-bold text-white">
            <span className="text-pulse">{pPct}% P</span> • <span className="text-cyanGlow">{cPct}% C</span> •{' '}
            <span className="text-amberWarn">{fPct}% F</span>
          </p>
          <div className="mt-2.5 flex h-2 overflow-hidden rounded-full bg-obsidian">
            <div className="bg-pulse" style={{ width: `${pPct}%` }} />
            <div className="bg-cyanGlow" style={{ width: `${cPct}%` }} />
            <div className="bg-amberWarn" style={{ width: `${fPct}%` }} />
          </div>
        </div>

        <div className="vx-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase text-slate-400">Hydration (7d avg)</span>
            <Droplets className="h-4 w-4 text-cyanGlow" />
          </div>
          <p className="mt-2 text-2xl font-bold text-cyanGlow">{((avg?.water_ml ?? 0) / 1000).toFixed(2)} L</p>
          <p className="mt-1 text-xs text-slate-500">Carbs {avg?.carbs_g ?? 0}g • Fat {avg?.fat_g ?? 0}g</p>
        </div>
      </div>

      {/* Chart + Quick Meal Logger */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="vx-card p-6 xl:col-span-8">
          <h3 className="mb-1 text-sm font-bold text-white">Calories & protein trend</h3>
          <p className="mb-4 text-xs text-slate-400">
            Average daily intake · {period === 'daily' ? 'last 30 days' : `last 12 ${period === 'weekly' ? 'weeks' : 'months'}`}
          </p>
          <div className="h-64 min-w-0 sm:h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--vx-chart-grid)" vertical={false} />
                <XAxis dataKey="label" stroke="#64748b" fontSize={10} interval={period === 'daily' ? 5 : 0} />
                <YAxis yAxisId="left" stroke="#64748b" fontSize={11} />
                <YAxis yAxisId="right" orientation="right" stroke="#64748b" fontSize={11} />
                <Tooltip formatter={createChartTooltipFormatter({ calories: 'kcal', protein_g: 'g' })} />
                <ReferenceLine yAxisId="left" y={calTarget} stroke="var(--vx-chart-amber)" strokeDasharray="4 4" />
                <Bar yAxisId="left" dataKey="calories" fill="var(--vx-chart-cyan)" opacity={0.75} radius={[4, 4, 0, 0]} name="Calories (kcal)" />
                <Line yAxisId="right" type="monotone" dataKey="protein_g" stroke="var(--vx-chart-green)" strokeWidth={2.5} dot={{ r: 2.5 }} name="Protein (g)" />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="vx-card p-6 xl:col-span-4">
          <h3 className="mb-1 text-sm font-bold text-white">Quick Meal Log</h3>
          <p className="mb-4 text-xs text-slate-400">Add a meal directly or sync automatically from MyFitnessPal</p>
          <form onSubmit={handleLogMeal} className="space-y-2.5">
            <select value={mealName} onChange={(e) => setMealName(e.target.value)} className="vx-input">
              <option>Breakfast</option>
              <option>Lunch</option>
              <option>Dinner</option>
              <option>Snacks</option>
              <option>Post-Workout</option>
            </select>
            <input type="number" required placeholder="Calories (kcal)" value={calories} onChange={(e) => setCalories(e.target.value)} className="vx-input" />
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              <input type="number" step="0.1" placeholder="Prot (g)" value={protein} onChange={(e) => setProtein(e.target.value)} className="vx-input" />
              <input type="number" step="0.1" placeholder="Carbs (g)" value={carbs} onChange={(e) => setCarbs(e.target.value)} className="vx-input" />
              <input type="number" step="0.1" placeholder="Fat (g)" value={fat} onChange={(e) => setFat(e.target.value)} className="vx-input" />
            </div>
            <input type="number" placeholder="Water (ml, optional)" value={water} onChange={(e) => setWater(e.target.value)} className="vx-input" />
            <button type="submit" disabled={saving} className="vx-btn-primary w-full">
              <Plus className="h-4 w-4" /> {saving ? 'Saving...' : 'Log Meal'}
            </button>
            {msg && <p className="text-center text-xs text-pulse">{msg}</p>}
          </form>
        </div>
      </div>

      {/* Recent Meal Log */}
      <div className="vx-card p-6">
        <h3 className="mb-4 text-sm font-bold text-white">Recent Meal Entries</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-borderSubtle text-slate-500">
              <tr>
                <th className="pb-2">Date</th>
                <th className="pb-2">Meal</th>
                <th className="pb-2">Calories</th>
                <th className="pb-2">Protein</th>
                <th className="pb-2">Carbs</th>
                <th className="pb-2">Fat</th>
                <th className="pb-2">Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderSubtle/40 text-slate-300">
              {entries.slice(0, 20).map((e) => (
                <tr key={e.id} className="hover:bg-obsidian/40">
                  <td className="py-2">{e.day}</td>
                  <td className="py-2 font-semibold text-white">{e.meal_name}</td>
                  <td className="py-2">{Math.round(e.calories)} kcal</td>
                  <td className="py-2 text-pulse">{e.protein_g.toFixed(1)} g</td>
                  <td className="py-2 text-cyanGlow">{e.carbs_g.toFixed(1)} g</td>
                  <td className="py-2 text-amberWarn">{e.fat_g.toFixed(1)} g</td>
                  <td className="py-2 text-slate-500">{e.source}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
