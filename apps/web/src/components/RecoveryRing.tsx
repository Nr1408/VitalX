import React from 'react';

interface RecoveryRingProps {
  score: number;
  status: 'optimal' | 'moderate' | 'low';
  headline: string;
}

const COLOR_MAP = {
  optimal: { stroke: '#22e58b', glow: 'rgba(34,229,139,0.28)', badge: 'bg-pulse/15 text-pulse border-pulse/30' },
  moderate: { stroke: '#f59e0b', glow: 'rgba(245,158,11,0.26)', badge: 'bg-amberWarn/15 text-amberWarn border-amberWarn/30' },
  low: { stroke: '#fb7185', glow: 'rgba(251,113,133,0.26)', badge: 'bg-roseAlert/15 text-roseAlert border-roseAlert/30' },
};

export const RecoveryRing: React.FC<RecoveryRingProps> = ({ score, status, headline }) => {
  const size = 188;
  const strokeWidth = 14;
  const r = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, score));
  const offset = circumference - (pct / 100) * circumference;
  const palette = COLOR_MAP[status] || COLOR_MAP.optimal;

  return (
    <div className="flex flex-col items-center justify-center">
      <div className="relative flex items-center justify-center" style={{ width: size, height: size }}>
        <svg className="-rotate-90" width={size} height={size}>
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="transparent"
            stroke="#1b263b"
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
          <span className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-400">Recovery</span>
          <span className="text-5xl font-extrabold tracking-tight text-white">{score}</span>
          <span className="text-xs text-slate-500">/ 100</span>
        </div>
      </div>
      <span className={`mt-3 rounded-full border px-3 py-1 text-xs font-semibold ${palette.badge}`}>
        {headline}
      </span>
    </div>
  );
};
