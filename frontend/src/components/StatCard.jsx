import React from 'react';

export default function StatCard({ title, value, subtitle, icon: Icon, tone = 'blue', onClick }) {
  const toneClasses = {
    blue: 'bg-blue-50 text-blue-600',
    emerald: 'bg-emerald-50 text-emerald-600',
    amber: 'bg-amber-50 text-amber-600',
    red: 'bg-red-50 text-red-600',
    slate: 'bg-slate-100 text-slate-700',
    indigo: 'bg-indigo-50 text-indigo-600',
  }[tone] || 'bg-blue-50 text-blue-600';

  const Wrapper = onClick ? 'button' : 'div';
  return (
    <Wrapper
      type={onClick ? 'button' : undefined}
      onClick={onClick}
      className={`text-left w-full rounded-xl border border-slate-200 bg-white p-4 shadow-xs transition-all ${
        onClick ? 'hover:border-blue-300 hover:shadow-sm cursor-pointer' : ''
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">{title}</p>
          <p className="mt-1.5 text-2xl font-semibold text-slate-900 tabular-nums">{value}</p>
          {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
        </div>
        {Icon && (
          <div className={`p-2 rounded-lg shrink-0 ${toneClasses}`}>
            <Icon className="w-4 h-4" aria-hidden="true" />
          </div>
        )}
      </div>
    </Wrapper>
  );
}
