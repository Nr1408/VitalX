import React from 'react';
import type { TooltipProps } from 'recharts';

type ChartValue = number | string | (number | string)[];
type ChartName = number | string;

export const SleepChartTooltip: React.FC<TooltipProps<ChartValue, ChartName>> = ({
  active,
  payload,
  label,
}) => {
  if (!active || !payload || payload.length === 0) {
    return null;
  }

  const deepH = payload.find((p) => p.dataKey === 'deep_h')?.value as number | undefined;
  const remH = payload.find((p) => p.dataKey === 'rem_h')?.value as number | undefined;
  const lightH = payload.find((p) => p.dataKey === 'light_h')?.value as number | undefined;
  const napH = payload.find((p) => p.dataKey === 'nap_h')?.value as number | undefined;

  const total = (deepH ?? 0) + (remH ?? 0) + (lightH ?? 0) + (napH ?? 0);

  const formatValue = (value: number | undefined) => {
    if (value == null || !Number.isFinite(value)) return 'N/A';
    return new Intl.NumberFormat(undefined, {
      maximumFractionDigits: 2,
    }).format(value);
  };

  return (
    <div className="rounded-lg border border-slate-300 bg-white p-3 shadow-xl dark:border-slate-700 dark:bg-slate-800/95">
      <p className="mb-2 text-xs font-medium text-slate-700 dark:text-slate-300">{label}</p>
      <div className="space-y-1">
        <div className="flex items-center justify-between gap-4 border-b border-slate-300 pb-1 dark:border-slate-700">
          <span className="text-xs font-semibold text-slate-900 dark:text-white">Total Sleep:</span>
          <span className="text-xs font-semibold text-slate-900 dark:text-white">{formatValue(total)} h</span>
        </div>
        {deepH != null && deepH > 0 && (
          <div className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-xs text-slate-700 dark:text-slate-300">
              <span className="inline-block h-2 w-2 rounded-sm" style={{ backgroundColor: 'var(--vx-chart-cyan)' }} />
              Deep:
            </span>
            <span className="text-xs text-slate-900 dark:text-white">{formatValue(deepH)} h</span>
          </div>
        )}
        {remH != null && remH > 0 && (
          <div className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-xs text-slate-700 dark:text-slate-300">
              <span className="inline-block h-2 w-2 rounded-sm" style={{ backgroundColor: 'var(--vx-chart-violet)' }} />
              REM:
            </span>
            <span className="text-xs text-slate-900 dark:text-white">{formatValue(remH)} h</span>
          </div>
        )}
        {lightH != null && lightH > 0 && (
          <div className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-xs text-slate-700 dark:text-slate-300">
              <span className="inline-block h-2 w-2 rounded-sm" style={{ backgroundColor: 'var(--vx-chart-deep)' }} />
              Light:
            </span>
            <span className="text-xs text-slate-900 dark:text-white">{formatValue(lightH)} h</span>
          </div>
        )}
        {napH != null && napH > 0 && (
          <div className="flex items-center justify-between gap-4 border-t border-slate-200 pt-1 dark:border-slate-700">
            <span className="flex items-center gap-1.5 text-xs text-slate-700 dark:text-slate-300">
              <span className="inline-block h-2 w-2 rounded-sm" style={{ backgroundColor: 'var(--vx-chart-amber)' }} />
              Naps:
            </span>
            <span className="text-xs font-medium text-amberWarn">{Math.round(napH * 60)} min</span>
          </div>
        )}
      </div>
    </div>
  );
};
