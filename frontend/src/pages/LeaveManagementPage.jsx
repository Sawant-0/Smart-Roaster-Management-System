import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Calendar, Check, Edit2, Plus, Table2, Trash2, X } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';
import DataTable from '../components/DataTable';
import Modal from '../components/Modal';

export default function LeaveManagementPage() {
  const { isOpsManager } = useAuth();
  const { addToast } = useToast();
  const [searchParams] = useSearchParams();

  const [leaves, setLeaves] = useState([]);
  const [avails, setAvails] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [empFilter, setEmpFilter] = useState('');
  const [viewMode, setViewMode] = useState('table'); // table | calendar

  const [leaveModal, setLeaveModal] = useState(searchParams.get('action') === 'add');
  const [editingLeave, setEditingLeave] = useState(null);
  const [availModal, setAvailModal] = useState(false);

  const [leaveForm, setLeaveForm] = useState({
    employee_id: '',
    leave_type: 'PLANNED_LEAVE',
    start_date: '2026-12-15',
    end_date: '2026-12-16',
    reason: '',
    treat_pending_as_unavailable: false,
  });

  const [availForm, setAvailForm] = useState({
    employee_id: '',
    date: '2026-12-15',
    availability_status: 'UNAVAILABLE',
    reason: '',
  });

  const loadData = async () => {
    const [lRes, aRes, eRes] = await Promise.all([
      api.get('/leaves', {
        params: {
          approval_status: statusFilter || undefined,
          employee_id: empFilter || undefined,
        },
      }),
      api.get('/availability'),
      api.get('/employees', { params: { page_size: 200 } }),
    ]);
    setLeaves(lRes.data || []);
    setAvails(aRes.data || []);
    const emps = eRes.data.items || [];
    setEmployees(emps);
    if (!leaveForm.employee_id && emps.length > 0) {
      setLeaveForm((f) => ({ ...f, employee_id: emps[0].id }));
      setAvailForm((f) => ({ ...f, employee_id: emps[0].id }));
    }
  };

  useEffect(() => {
    loadData();
  }, [statusFilter, empFilter]);

  const handleSubmitLeave = async (e) => {
    e.preventDefault();
    try {
      if (editingLeave) {
        await api.put(`/leaves/${editingLeave.id}`, {
          leave_type: leaveForm.leave_type,
          start_date: leaveForm.start_date,
          end_date: leaveForm.end_date,
          reason: leaveForm.reason,
          treat_pending_as_unavailable: leaveForm.treat_pending_as_unavailable,
        });
        addToast('Leave request updated');
      } else {
        await api.post('/leaves', { ...leaveForm, employee_id: Number(leaveForm.employee_id) });
        addToast('Leave request submitted');
      }
      setLeaveModal(false);
      setEditingLeave(null);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to save leave', 'error');
    }
  };

  const handleDecision = async (id, decision) => {
    try {
      await api.post(`/leaves/${id}/decision`, { decision });
      addToast(`Leave ${decision.toLowerCase()}. Revalidate affected rosters if already generated.`);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Decision failed', 'error');
    }
  };

  const handleSaveAvail = async (e) => {
    e.preventDefault();
    try {
      await api.post('/availability', { ...availForm, employee_id: Number(availForm.employee_id) });
      addToast('Availability override saved');
      setAvailModal(false);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to save availability', 'error');
    }
  };

  const columns = [
    {
      key: 'employee_name',
      label: 'Employee',
      sortable: true,
      render: (r) => (
        <div>
          <span className="font-semibold text-slate-900">{r.employee_name}</span>
          <div className="text-xs text-slate-500">{r.employee_code} • {r.pod_name}</div>
        </div>
      ),
    },
    {
      key: 'leave_type',
      label: 'Type',
      sortable: true,
      render: (r) => <Badge value={r.leave_type === 'COMP_OFF' ? 'COMP_OFF' : 'LEAVE'} label={r.leave_type.replace('_', ' ')} />,
    },
    {
      key: 'start_date',
      label: 'Dates',
      sortable: true,
      render: (r) => (
        <span className="font-mono text-xs">{r.start_date} → {r.end_date}</span>
      ),
    },
    { key: 'reason', label: 'Reason' },
    {
      key: 'approval_status',
      label: 'Status',
      sortable: true,
      render: (r) => <Badge value={r.approval_status} />,
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (r) => (
        <div className="flex items-center gap-1.5">
          {isOpsManager && (
            <button
              type="button"
              onClick={() => {
                setEditingLeave(r);
                setLeaveForm({
                  employee_id: r.employee_id,
                  leave_type: r.leave_type,
                  start_date: r.start_date,
                  end_date: r.end_date,
                  reason: r.reason || '',
                  treat_pending_as_unavailable: r.treat_pending_as_unavailable,
                });
                setLeaveModal(true);
              }}
              title="Edit leave"
              className="p-1.5 rounded text-slate-500 hover:text-blue-600 hover:bg-blue-50"
            >
              <Edit2 className="w-3.5 h-3.5" />
            </button>
          )}
          {isOpsManager && r.approval_status === 'PENDING' && (
            <>
              <button
                type="button"
                onClick={() => handleDecision(r.id, 'APPROVED')}
                title="Approve leave"
                className="p-1.5 rounded bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
              >
                <Check className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => handleDecision(r.id, 'REJECTED')}
                title="Reject leave"
                className="p-1.5 rounded bg-red-50 text-red-700 hover:bg-red-100"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Manage planned leaves, comp-offs, and date-specific unavailability overrides. Approved leaves block roster assignment.
        </p>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setAvailModal(true)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm font-medium text-slate-700"
          >
            <Plus className="w-4 h-4" /> Availability Override
          </button>
          <button
            type="button"
            onClick={() => {
              setEditingLeave(null);
              setLeaveModal(true);
            }}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 text-white text-sm font-semibold"
          >
            <Plus className="w-4 h-4" /> Apply Leave / Comp-Off
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-3.5 rounded-xl border border-slate-200">
        <div className="flex flex-wrap gap-3">
          <select
            value={empFilter}
            onChange={(e) => setEmpFilter(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-200 text-sm bg-white"
          >
            <option value="">All Employees</option>
            {employees.map((e) => <option key={e.id} value={e.id}>{e.employee_code} — {e.full_name}</option>)}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-200 text-sm bg-white"
          >
            <option value="">All Approval Statuses</option>
            <option value="PENDING">Pending</option>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
          </select>
        </div>
        <div className="inline-flex rounded-lg border border-slate-200 overflow-hidden">
          <button
            type="button"
            onClick={() => setViewMode('table')}
            className={`px-2.5 py-1.5 text-xs flex items-center gap-1 ${viewMode === 'table' ? 'bg-slate-900 text-white' : 'bg-white text-slate-600'}`}
          >
            <Table2 className="w-3.5 h-3.5" /> Table
          </button>
          <button
            type="button"
            onClick={() => setViewMode('calendar')}
            className={`px-2.5 py-1.5 text-xs flex items-center gap-1 ${viewMode === 'calendar' ? 'bg-slate-900 text-white' : 'bg-white text-slate-600'}`}
          >
            <Calendar className="w-3.5 h-3.5" /> Leave Calendar
          </button>
        </div>
      </div>

      {viewMode === 'table' ? (
        <DataTable caption="Leave and Comp-Off Requests" columns={columns} data={leaves} />
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">December 2026 Leave Calendar</h2>
          <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2 text-xs">
            {Array.from({ length: 31 }).map((_, idx) => {
              const dayStr = `2026-12-${String(idx + 1).padStart(2, '0')}`;
              const dayLeaves = leaves.filter((lv) => lv.start_date <= dayStr && lv.end_date >= dayStr);
              return (
                <div key={dayStr} className="min-h-20 p-2 rounded-lg border border-slate-200 bg-slate-50/50">
                  <div className="font-mono font-semibold text-slate-700 mb-1">{dayStr.slice(8)}</div>
                  <div className="space-y-1">
                    {dayLeaves.map((dl) => (
                      <div
                        key={dl.id}
                        className={`px-1.5 py-0.5 rounded text-[10px] font-medium truncate ${
                          dl.approval_status === 'APPROVED'
                            ? 'bg-amber-100 text-amber-900'
                            : dl.approval_status === 'PENDING'
                            ? 'bg-blue-100 text-blue-900'
                            : 'bg-slate-200 text-slate-600 line-through'
                        }`}
                        title={`${dl.employee_name}: ${dl.leave_type} (${dl.approval_status})`}
                      >
                        {dl.employee_name?.split(' ')[0]} • {dl.leave_type === 'COMP_OFF' ? 'CO' : 'L'}
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">Single-Day Availability Overrides</h2>
        {avails.length === 0 ? (
          <p className="text-xs text-slate-500">No date availability overrides set.</p>
        ) : (
          <div className="divide-y divide-slate-100 text-xs">
            {avails.map((av) => (
              <div key={av.id} className="py-2.5 flex items-center justify-between">
                <div>
                  <span className="font-semibold text-slate-900">{av.employee_name}</span>
                  <span className="ml-2 font-mono text-slate-600">{av.date}</span>
                  <span className="ml-2 text-slate-500">• {av.reason}</span>
                </div>
                <div className="flex items-center gap-2">
                  <Badge value={av.availability_status} />
                  {isOpsManager && (
                    <button
                      type="button"
                      onClick={async () => {
                        await api.delete(`/availability/${av.id}`);
                        loadData();
                      }}
                      className="text-slate-400 hover:text-red-600"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <Modal isOpen={leaveModal} onClose={() => setLeaveModal(false)} title="Submit Leave or Comp-Off Request">
        <form onSubmit={handleSubmitLeave} className="space-y-3.5 text-sm">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Employee</label>
            <select
              value={leaveForm.employee_id}
              onChange={(e) => setLeaveForm({ ...leaveForm, employee_id: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              {employees.map((e) => <option key={e.id} value={e.id}>{e.employee_code} — {e.full_name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Leave Type</label>
            <select
              value={leaveForm.leave_type}
              onChange={(e) => setLeaveForm({ ...leaveForm, leave_type: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="PLANNED_LEAVE">Planned Leave</option>
              <option value="CASUAL_LEAVE">Casual Leave</option>
              <option value="SICK_LEAVE">Sick Leave</option>
              <option value="COMP_OFF">Compensatory Off (Comp-Off)</option>
              <option value="UNPLANNED_LEAVE">Unplanned Leave</option>
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Start Date</label>
              <input
                type="date"
                required
                value={leaveForm.start_date}
                onChange={(e) => setLeaveForm({ ...leaveForm, start_date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">End Date</label>
              <input
                type="date"
                required
                value={leaveForm.end_date}
                onChange={(e) => setLeaveForm({ ...leaveForm, end_date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Reason</label>
            <textarea
              rows={2}
              value={leaveForm.reason}
              onChange={(e) => setLeaveForm({ ...leaveForm, reason: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={leaveForm.treat_pending_as_unavailable}
              onChange={(e) => setLeaveForm({ ...leaveForm, treat_pending_as_unavailable: e.target.checked })}
            />
            Block scheduling while still pending approval
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setLeaveModal(false)} className="px-4 py-2 rounded-lg border border-slate-300">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Submit Request</button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={availModal} onClose={() => setAvailModal(false)} title="Set Date Availability Override">
        <form onSubmit={handleSaveAvail} className="space-y-3.5 text-sm">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Employee</label>
            <select
              value={availForm.employee_id}
              onChange={(e) => setAvailForm({ ...availForm, employee_id: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              {employees.map((e) => <option key={e.id} value={e.id}>{e.employee_code} — {e.full_name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Date</label>
              <input
                type="date"
                required
                value={availForm.date}
                onChange={(e) => setAvailForm({ ...availForm, date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Status</label>
              <select
                value={availForm.availability_status}
                onChange={(e) => setAvailForm({ ...availForm, availability_status: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                <option value="UNAVAILABLE">Unavailable</option>
                <option value="AVAILABLE">Available (Override Off)</option>
                <option value="WEEKLY_OFF_OVERRIDE">Weekly Off Override</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Reason</label>
            <input
              value={availForm.reason}
              onChange={(e) => setAvailForm({ ...availForm, reason: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAvailModal(false)} className="px-4 py-2 rounded-lg border border-slate-300">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Save Override</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
