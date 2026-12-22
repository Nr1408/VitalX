import React from 'react';

interface RecoveryRingProps {
  score: number | null;
  status: 'optimal' | 'moderate' | 'low' | 'unknown';
  headline: string;
}

const COLOR_MAP = {
  optimal: { stroke: 'var(--vx-chart-green)', glow: 'rgb(var(--vx-pulse) / 0.28)', badge: 'bg-pulse/15 text-pulse border-pulse/30' },
  moderate: { stroke: 'var(--vx-chart-amber)', glow: 'rgb(var(--vx-amber) / 0.26)', badge: 'bg-amberWarn/15 text-amberWarn border-amberWarn/30' },
  low: { stroke: 'var(--vx-chart-rose)', glow: 'rgb(var(--vx-rose) / 0.26)', badge: 'bg-roseAlert/15 text-roseAlert border-roseAlert/30' },
  unknown: { stroke: 'var(--vx-ring-track)', glow: 'transparent', badge: 'border-borderSubtle bg-surfaceElevated text-slate-400' },
};

export const RecoveryRing: React.FC<RecoveryRingProps> = ({ score, status, headline }) => {
  const size = 188;
  const strokeWidth = 14;
  const r = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * r;
  const pct = score == null ? 0 : Math.max(0, Math.min(100, score));
  const offset = circumference - (pct / 100) * circumference;
  const palette = COLOR_MAP[status];

  return (
    <div className="flex flex-col items-center justify-center">
      <div className="relative flex items-center justify-center" style={{ width: size, height: size }}>
        <svg className="-rotate-90" width={size} height={size}>
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="transparent"
            stroke="var(--vx-ring-track)"
            strokeWidth={strokeWidth}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="transparent"
            stroke={palette.stroke}
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            style={{
              filter: `drop-shadow(0 0 12px ${palette.glow})`,
              transition: 'stroke-dashoffset 0.8s cubic-bezier(0.22, 1, 0.36, 1)',
            }}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-400">Estimate</span>
          <span className="text-5xl font-extrabold tracking-tight text-white">{score ?? '—'}</span>
          <span className="text-xs text-slate-500">{score == null ? 'insufficient data' : '/ 100'}</span>
        </div>
      </div>
      <span className={`mt-3 rounded-full border px-3 py-1 text-xs font-semibold ${palette.badge}`}>
        {headline}
      </span>
    </div>
  );
};
