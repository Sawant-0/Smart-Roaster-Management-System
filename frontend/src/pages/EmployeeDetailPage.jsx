import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Save } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';

const WEEKDAYS = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY'];

export default function EmployeeDetailPage() {
  const { id } = useParams();
  const { isOpsManager } = useAuth();
  const { addToast } = useToast();

  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [prefForm, setPrefForm] = useState({
    preferred_weekly_off: 'SUNDAY',
    workload_preference: 'BALANCED',
    max_consecutive_work_days: 6,
    avoid_holiday_work: true,
    preferred_working_days: [],
  });

  const loadDetail = async () => {
    setLoading(true);
    try {
      const res = await api.get(`/employees/${id}`);
      setDetail(res.data);
      if (res.data.preferences) {
        setPrefForm({
          preferred_weekly_off: res.data.preferences.preferred_weekly_off || 'SUNDAY',
          workload_preference: res.data.preferences.workload_preference || 'BALANCED',
          max_consecutive_work_days: res.data.preferences.max_consecutive_work_days || 6,
          avoid_holiday_work: res.data.preferences.avoid_holiday_work ?? true,
          preferred_working_days: res.data.preferences.preferred_working_days || [],
        });
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDetail();
  }, [id]);

  const savePreferences = async (e) => {
    e.preventDefault();
    try {
      await api.put(`/employees/${id}/preferences`, prefForm);
      addToast('Employee preferences saved');
      loadDetail();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to save preferences', 'error');
    }
  };

  const toggleDay = (day) => {
    setPrefForm((prev) => {
      const exists = prev.preferred_working_days.includes(day);
      return {
        ...prev,
        preferred_working_days: exists
          ? prev.preferred_working_days.filter((d) => d !== day)
          : [...prev.preferred_working_days, day],
      };
    });
  };

  if (loading) {
    return <div className="h-64 rounded-xl bg-white border border-slate-200 animate-pulse" />;
  }
  if (!detail) {
    return <div className="p-6 text-sm text-red-600">Employee not found.</div>;
  }

  const { employee, assignments, leaves, monthly_roster, roster_info } = detail;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link to="/employees" className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900">
          <ArrowLeft className="w-4 h-4" /> Back to Employees
        </Link>
        <Badge value={employee.employment_status} />
      </div>

      {/* Header Card */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs grid grid-cols-1 md:grid-cols-3 gap-5">
        <div>
          <span className="font-mono text-xs font-semibold text-blue-600">{employee.employee_code}</span>
          <h2 className="text-xl font-bold text-slate-900 mt-0.5">{employee.full_name}</h2>
          <p className="text-sm text-slate-600">{employee.designation} • {employee.department}</p>
          <p className="text-xs text-slate-500 mt-2">{employee.email} • {employee.phone || 'N/A'}</p>
        </div>
        <div className="text-sm space-y-1.5">
          <div><span className="text-slate-500">Pod:</span> <strong>{employee.pod_name || 'Unassigned'}</strong></div>
          <div><span className="text-slate-500">Pod Lead:</span> <strong>{employee.pod_lead_name || 'N/A'}</strong></div>
          <div><span className="text-slate-500">Date of Joining:</span> <strong>{employee.date_of_joining}</strong></div>
        </div>
        <div className="text-sm space-y-1.5">
          <div><span className="text-slate-500">Weekly Off:</span> <strong>{employee.weekly_off_day}</strong></div>
          <div><span className="text-slate-500">Preferred Off:</span> <strong>{employee.preferred_weekly_off || '-'}</strong></div>
          <div><span className="text-slate-500">Max Brands/Day:</span> <strong>{employee.max_brands_per_day}</strong></div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Assigned Brands & Processes */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">
            Assigned Brands & Processes ({assignments.length})
          </h3>
          <div className="divide-y divide-slate-100 text-xs">
            {assignments.map((a) => (
              <div key={a.id} className="py-2.5 flex items-center justify-between">
                <div>
                  <span className="font-semibold text-slate-800">{a.brand_name}</span>
                  <span className="ml-2 px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 font-mono">{a.process_code}</span>
                  <span className="ml-2 text-slate-500">{a.workload_percentage}% workload</span>
                </div>
                <Badge value={a.assignment_role} />
              </div>
            ))}
          </div>
        </div>

        {/* Employee Preferences */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Scheduling Preferences</h3>
          <form onSubmit={savePreferences} className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Preferred Weekly Off</label>
                <select
                  value={prefForm.preferred_weekly_off}
                  onChange={(e) => setPrefForm({ ...prefForm, preferred_weekly_off: e.target.value })}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white"
                >
                  {WEEKDAYS.map((d) => <option key={d} value={d}>{d}</option>)}
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Workload Preference</label>
                <select
                  value={prefForm.workload_preference}
                  onChange={(e) => setPrefForm({ ...prefForm, workload_preference: e.target.value })}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white"
                >
                  <option value="BALANCED">Balanced</option>
                  <option value="LIGHT">Light</option>
                  <option value="HEAVY">Heavy</option>
                </select>
              </div>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Preferred Working Days</label>
              <div className="flex flex-wrap gap-1.5">
                {WEEKDAYS.map((d) => {
                  const active = prefForm.preferred_working_days.includes(d);
                  return (
                    <button
                      key={d}
                      type="button"
                      onClick={() => toggleDay(d)}
                      className={`px-2 py-1 rounded border text-[11px] font-medium ${
                        active ? 'bg-blue-600 text-white border-blue-600' : 'bg-slate-50 text-slate-700 border-slate-200'
                      }`}
                    >
                      {d.slice(0, 3)}
                    </button>
                  );
                })}
              </div>
            </div>
            <label className="flex items-center gap-2 text-slate-700">
              <input
                type="checkbox"
                checked={prefForm.avoid_holiday_work}
                onChange={(e) => setPrefForm({ ...prefForm, avoid_holiday_work: e.target.checked })}
              />
              Avoid scheduling on brand/public holidays when possible
            </label>
            {isOpsManager && (
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-semibold"
              >
                <Save className="w-3.5 h-3.5" /> Save Preferences
              </button>
            )}
          </form>
        </div>
      </div>

      {/* Leave History & Monthly Roster */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Leave History</h3>
          {leaves.length === 0 ? (
            <p className="text-xs text-slate-500">No leave requests recorded.</p>
          ) : (
            <div className="divide-y divide-slate-100 text-xs">
              {leaves.map((lv) => (
                <div key={lv.id} className="py-2.5 flex items-center justify-between">
                  <div>
                    <div className="font-semibold text-slate-800">{lv.leave_type.replace('_', ' ')}</div>
                    <div className="text-slate-500">{lv.start_date} → {lv.end_date} • {lv.reason}</div>
                  </div>
                  <Badge value={lv.approval_status} />
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">
            Monthly Roster {roster_info ? `(${roster_info.name})` : ''}
          </h3>
          <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 text-xs">
            {monthly_roster.length === 0 ? (
              <p className="text-slate-500">No roster entries generated yet.</p>
            ) : (
              monthly_roster.map((r) => (
                <div key={r.id} className="py-2 flex items-center justify-between gap-2">
                  <span className="font-mono text-slate-700">{r.roster_date}</span>
                  <span className="flex-1 text-slate-600 truncate">
                    {r.brand_name ? `${r.brand_name} (${r.process_code})` : r.notes || '-'}
                  </span>
                  <Badge value={r.status} />
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
