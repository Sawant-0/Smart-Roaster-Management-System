import React from 'react';

const VARIANT_CLASSES = {
  // Roster statuses
  WORKING: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  WEEKLY_OFF: 'bg-slate-100 text-slate-700 border-slate-200',
  LEAVE: 'bg-amber-50 text-amber-800 border-amber-200',
  HOLIDAY: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  COMP_OFF: 'bg-cyan-50 text-cyan-800 border-cyan-200',
  UNASSIGNED: 'bg-rose-50 text-rose-700 border-rose-200',

  // General statuses
  ACTIVE: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  INACTIVE: 'bg-slate-100 text-slate-600 border-slate-200',
  ON_NOTICE: 'bg-amber-50 text-amber-700 border-amber-200',
  APPROVED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  PENDING: 'bg-amber-50 text-amber-800 border-amber-200',
  REJECTED: 'bg-red-50 text-red-700 border-red-200',
  DRAFT: 'bg-slate-100 text-slate-700 border-slate-200',
  PENDING_REVIEW: 'bg-amber-50 text-amber-800 border-amber-200',
  PUBLISHED: 'bg-blue-50 text-blue-700 border-blue-200',
  REVISED: 'bg-violet-50 text-violet-700 border-violet-200',
  CHANGES_REQUESTED: 'bg-red-50 text-red-700 border-red-200',

  // Severities
  CRITICAL: 'bg-red-50 text-red-700 border-red-200',
  HIGH: 'bg-orange-50 text-orange-700 border-orange-200',
  MEDIUM: 'bg-amber-50 text-amber-800 border-amber-200',
  LOW: 'bg-slate-100 text-slate-700 border-slate-200',
  OPEN: 'bg-red-50 text-red-700 border-red-200',
  RESOLVED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  ACKNOWLEDGED: 'bg-blue-50 text-blue-700 border-blue-200',

  // Calendars & roles
  '365_DAYS': 'bg-blue-50 text-blue-700 border-blue-200',
  DAILY_EXCEPT_HOLIDAYS: 'bg-teal-50 text-teal-700 border-teal-200',
  SUNDAYS_AND_HOLIDAYS_OFF: 'bg-slate-100 text-slate-700 border-slate-200',
  PRIMARY: 'bg-blue-50 text-blue-700 border-blue-200',
  SECONDARY: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  BACKUP: 'bg-slate-100 text-slate-700 border-slate-200',
};

export default function Badge({ value, label, className = '' }) {
  const key = String(value || '').toUpperCase();
  const styles = VARIANT_CLASSES[key] || 'bg-slate-100 text-slate-700 border-slate-200';
  const display = label || String(value || '').replace(/_/g, ' ');
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border whitespace-nowrap ${styles} ${className}`}
    >
      {display}
    </span>
  );
}
