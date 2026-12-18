import React from 'react';

export default function ProgressBar({ percent = 0 }) {
  const value = Math.max(0, Math.min(100, Number(percent) || 0));
  return (
    <div className="flex items-center gap-2">
      <div className="w-full h-2 bg-slate-200 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full ${value >= 95 ? 'bg-emerald-600' : 'bg-slate-900'}`}
          style={{ width: `${value}%` }}
        />
      </div>
      <span className="text-xs font-medium text-slate-700 w-9 text-right">{value}%</span>
    </div>
  );
}
