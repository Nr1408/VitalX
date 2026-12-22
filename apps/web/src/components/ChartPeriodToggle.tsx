import React from 'react';
import type { ChartPeriod } from '../chartPeriods';

interface Props {
  value: ChartPeriod;
  onChange: (value: ChartPeriod) => void;
}

const PERIODS: { value: ChartPeriod; label: string }[] = [
  { value: 'daily', label: 'Day' },
  { value: 'weekly', label: 'Week' },
  { value: 'monthly', label: 'Month' },
];

export const ChartPeriodToggle: React.FC<Props> = ({ value, onChange }) => (
  <div className="inline-flex shrink-0 rounded-xl border border-borderSubtle bg-obsidian/70 p-1" aria-label="Chart time period">
    {PERIODS.map((period) => (
      <button
        key={period.value}
        type="button"
        aria-pressed={value === period.value}
        onClick={() => onChange(period.value)}
        className={`rounded-lg px-2.5 py-1.5 text-[11px] font-semibold transition sm:px-3 ${
          value === period.value
            ? 'bg-pulse/15 text-pulse shadow-sm'
            : 'text-slate-400 hover:text-white'
        }`}
      >
        {period.label}
      </button>
    ))}
  </div>
);
