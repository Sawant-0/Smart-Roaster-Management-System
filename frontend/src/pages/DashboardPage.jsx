import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertOctagon,
  AlertTriangle,
  CalendarDays,
  CalendarPlus,
  CheckCircle2,
  Clock,
  GitBranch,
  Layers,
  Plus,
  Store,
  UserCheck,
  UserMinus,
  Users,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import api from '../services/api';
import StatCard from '../components/StatCard';
import Badge from '../components/Badge';

const PIE_COLORS = ['#2563eb', '#0d9488', '#6366f1', '#d97706', '#64748b'];

export default function DashboardPage() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/dashboard')
      .then((res) => setData(res.data))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {Array.from({ length: 8 }).map((_, i) => (
          <div key={i} className="h-24 rounded-xl bg-white border border-slate-200 animate-pulse" />
        ))}
      </div>
    );
  }

  if (!data) {
    return <div className="p-6 text-sm text-red-600">Failed to load dashboard statistics.</div>;
  }

  const { kpis, charts, latest_roster } = data;

  return (
    <div className="space-y-6">
      {/* Quick Actions Banner */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-semibold text-slate-900">Operations Control Center</h2>
            {latest_roster && <Badge value={latest_roster.status} />}
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            {latest_roster
              ? `Active Roster: ${latest_roster.name} • ${latest_roster.coverage_percentage}% Slot Coverage`
              : 'No monthly roster generated yet. Generate a roster to track daily coverage.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => navigate('/employees?action=add')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700"
          >
            <Plus className="w-3.5 h-3.5" /> Add Employee
          </button>
          <button
            type="button"
            onClick={() => navigate('/brands?action=add')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700"
          >
            <Plus className="w-3.5 h-3.5" /> Add Brand
          </button>
          <button
            type="button"
            onClick={() => navigate('/processes?action=add')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700"
          >
            <Plus className="w-3.5 h-3.5" /> Add Process
          </button>
          <button
            type="button"
            onClick={() => navigate('/leaves?action=add')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700"
          >
            <CalendarPlus className="w-3.5 h-3.5" /> Apply Leave
          </button>
          <button
            type="button"
            onClick={() => navigate('/rosters')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-xs font-semibold text-white"
          >
            <CalendarDays className="w-3.5 h-3.5" /> Generate Roster
          </button>
          <button
            type="button"
            onClick={() => navigate('/conflicts')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-red-200 bg-red-50 hover:bg-red-100 text-xs font-semibold text-red-700"
          >
            <AlertTriangle className="w-3.5 h-3.5" /> Review Conflicts ({kpis.total_scheduling_conflicts})
          </button>
        </div>
      </div>

      {/* 11 KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-3.5">
        <StatCard title="Total Employees" value={kpis.total_employees} icon={Users} tone="blue" onClick={() => navigate('/employees')} />
        <StatCard title="Active Employees" value={kpis.active_employees} icon={UserCheck} tone="emerald" onClick={() => navigate('/employees')} />
        <StatCard title="Total Brands" value={kpis.total_brands} icon={Store} tone="indigo" onClick={() => navigate('/brands')} />
        <StatCard title="Total Processes" value={kpis.total_processes} icon={Layers} tone="slate" onClick={() => navigate('/processes')} />
        <StatCard title="Operational Pods" value={kpis.total_pods} icon={GitBranch} tone="blue" onClick={() => navigate('/pods')} />
        <StatCard title="Working Today" value={kpis.employees_working_today} icon={CheckCircle2} tone="emerald" onClick={() => navigate('/rosters')} />
        <StatCard title="On Weekly Off" value={kpis.employees_on_weekly_off} icon={CalendarDays} tone="slate" />
        <StatCard title="On Leave Today" value={kpis.employees_on_leave} icon={UserMinus} tone="amber" onClick={() => navigate('/leaves')} />
        <StatCard title="Pending Leaves" value={kpis.pending_leave_requests} icon={Clock} tone="amber" onClick={() => navigate('/leaves')} />
        <StatCard title="Open Conflicts" value={kpis.total_scheduling_conflicts} icon={AlertTriangle} tone="red" onClick={() => navigate('/conflicts')} />
        <StatCard title="Brands w/ Gaps" value={kpis.brands_with_coverage_gaps} icon={AlertOctagon} tone="red" onClick={() => navigate('/conflicts')} />
      </div>

      {/* 6 Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-5">
        {/* Chart 1: Employee distribution by pod */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Employee Distribution by Pod</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.employee_by_pod}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#475569' }} />
                <YAxis tick={{ fontSize: 11, fill: '#475569' }} allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563eb" radius={[4, 4, 0, 0]} name="Employees" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Chart 2: Employee distribution by brand */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Employee Distribution by Brand</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.employee_by_brand}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#475569' }} />
                <YAxis tick={{ fontSize: 11, fill: '#475569' }} allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="employees" fill="#0d9488" radius={[4, 4, 0, 0]} name="Assigned Staff" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Chart 3: Leave distribution */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Leave & Comp-Off Distribution</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={charts.leave_distribution}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={45}
                  outerRadius={78}
                  paddingAngle={3}
                >
                  {charts.leave_distribution.map((_, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Chart 4: Daily staffing overview */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Daily Staffing Overview (14 Days)</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.daily_staffing_overview}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#475569' }} />
                <YAxis tick={{ fontSize: 11, fill: '#475569' }} allowDecimals={false} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="working" stackId="a" fill="#2563eb" name="Working" />
                <Bar dataKey="weekly_off" stackId="a" fill="#94a3b8" name="Weekly Off" />
                <Bar dataKey="leave" stackId="a" fill="#f59e0b" name="Leave/Comp-Off" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Chart 5: Brand coverage status */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Brand Coverage vs Open Gaps</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.brand_coverage_status}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="brand" tick={{ fontSize: 10, fill: '#475569' }} />
                <YAxis tick={{ fontSize: 11, fill: '#475569' }} allowDecimals={false} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="assigned_shifts" fill="#10b981" name="Covered Shifts" />
                <Bar dataKey="open_gaps" fill="#ef4444" name="Open Gaps" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Chart 6: Process-wise staffing */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Process-wise Staffing Pool</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.process_staffing}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="process" tick={{ fontSize: 11, fill: '#475569' }} />
                <YAxis tick={{ fontSize: 11, fill: '#475569' }} allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="staff" fill="#4f46e5" radius={[4, 4, 0, 0]} name="Eligible Staff" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Additional Sections */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Critical Scheduling Conflicts */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Critical Scheduling Conflicts</h3>
            <button
              type="button"
              onClick={() => navigate('/conflicts')}
              className="text-xs font-medium text-blue-600 hover:underline"
            >
              View all
            </button>
          </div>
          <div className="divide-y divide-slate-100">
            {data.critical_conflicts.length === 0 ? (
              <p className="text-xs text-slate-500 py-4">No open scheduling conflicts detected.</p>
            ) : (
              data.critical_conflicts.map((c) => (
                <div key={c.id} className="py-2.5 flex items-start justify-between gap-3 text-xs">
                  <div>
                    <div className="flex items-center gap-2 font-semibold text-slate-800">
                      <Badge value={c.severity} />
                      <span>{c.brand_name} ({c.process_code})</span>
                      <span className="text-slate-400">• {c.date}</span>
                    </div>
                    <p className="mt-1 text-slate-600">{c.explanation}</p>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Today's Roster Summary */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Today&apos;s Roster Snapshot</h3>
            <button
              type="button"
              onClick={() => navigate('/rosters')}
              className="text-xs font-medium text-blue-600 hover:underline"
            >
              Open full roster
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2">Employee</th>
                  <th className="py-2">Brand</th>
                  <th className="py-2">Process</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.today_roster_summary.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="py-4 text-slate-500">
                      Generate a roster to view daily assignments.
                    </td>
                  </tr>
                ) : (
                  data.today_roster_summary.map((r, i) => (
                    <tr key={i}>
                      <td className="py-2 font-medium text-slate-800">{r.employee_name}</td>
                      <td className="py-2 text-slate-600">{r.brand_name}</td>
                      <td className="py-2 text-slate-600">{r.process_code}</td>
                      <td className="py-2"><Badge value={r.status} /></td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Upcoming Leaves */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Upcoming Employee Leaves</h3>
            <button
              type="button"
              onClick={() => navigate('/leaves')}
              className="text-xs font-medium text-blue-600 hover:underline"
            >
              Manage leaves
            </button>
          </div>
          <div className="divide-y divide-slate-100">
            {data.upcoming_leaves.length === 0 ? (
              <p className="text-xs text-slate-500 py-4">No upcoming leaves scheduled.</p>
            ) : (
              data.upcoming_leaves.map((lv) => (
                <div key={lv.id} className="py-2.5 flex items-center justify-between text-xs">
                  <div>
                    <span className="font-semibold text-slate-800">{lv.employee_name}</span>
                    <span className="text-slate-500 ml-2">
                      {lv.leave_type.replace('_', ' ')} ({lv.start_date} → {lv.end_date})
                    </span>
                  </div>
                  <Badge value={lv.approval_status} />
                </div>
              ))
            )}
          </div>
        </div>

        {/* Recent Activities & Pending Approvals */}
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">
            Recent Activities & Pending Approvals
          </h3>
          {data.pending_approvals.length > 0 && (
            <div className="mb-3 p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
              <strong>{data.pending_approvals.length} pending pod review(s)</strong> awaiting sign-off.
            </div>
          )}
          <div className="divide-y divide-slate-100">
            {data.recent_activities.length === 0 ? (
              <p className="text-xs text-slate-500 py-4">No recent roster activity recorded.</p>
            ) : (
              data.recent_activities.map((act) => (
                <div key={act.id} className="py-2 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-800">{act.action.replace(/_/g, ' ')}</span>
                    <span className="text-slate-400">{act.actor}</span>
                  </div>
                  <p className="text-slate-600 mt-0.5">{act.description}</p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
