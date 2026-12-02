import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Edit2, Eye, Plus, Search, UserX } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';
import DataTable from '../components/DataTable';
import Modal from '../components/Modal';
import ConfirmDialog from '../components/ConfirmDialog';

const WEEKDAYS = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY'];

const EMPTY_FORM = {
  employee_code: '',
  full_name: '',
  email: '',
  phone: '',
  department: 'CX Operations',
  designation: 'CX Specialist',
  pod_id: '',
  date_of_joining: new Date().toISOString().slice(0, 10),
  employment_status: 'ACTIVE',
  weekly_off_day: 'SUNDAY',
  preferred_weekly_off: 'SUNDAY',
  max_brands_per_day: 3,
  notes: '',
};

export default function EmployeesPage() {
  const { isOpsManager } = useAuth();
  const { addToast } = useToast();
  const [searchParams] = useSearchParams();

  const [employees, setEmployees] = useState([]);
  const [total, setTotal] = useState(0);
  const [pods, setPods] = useState([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState(searchParams.get('search') || '');
  const [podFilter, setPodFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [designationFilter, setDesignationFilter] = useState('');
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const [modalOpen, setModalOpen] = useState(searchParams.get('action') === 'add');
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [confirmDeactivate, setConfirmDeactivate] = useState(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [empRes, podRes] = await Promise.all([
        api.get('/employees', {
          params: {
            search: search || undefined,
            pod_id: podFilter || undefined,
            employment_status: statusFilter || undefined,
            designation: designationFilter || undefined,
            page,
            page_size: pageSize,
          },
        }),
        api.get('/pods'),
      ]);
      setEmployees(empRes.data.items || []);
      setTotal(empRes.data.total || 0);
      setPods(podRes.data || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [search, podFilter, statusFilter, designationFilter, page]);

  const openCreate = () => {
    setEditing(null);
    setForm({ ...EMPTY_FORM, pod_id: pods[0]?.id || '' });
    setModalOpen(true);
  };

  const openEdit = (emp) => {
    setEditing(emp);
    setForm({
      employee_code: emp.employee_code,
      full_name: emp.full_name,
      email: emp.email,
      phone: emp.phone || '',
      department: emp.department,
      designation: emp.designation,
      pod_id: emp.pod_id || '',
      date_of_joining: emp.date_of_joining,
      employment_status: emp.employment_status,
      weekly_off_day: emp.weekly_off_day,
      preferred_weekly_off: emp.preferred_weekly_off || emp.weekly_off_day,
      max_brands_per_day: emp.max_brands_per_day,
      notes: emp.notes || '',
    });
    setModalOpen(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const payload = {
      ...form,
      pod_id: form.pod_id ? Number(form.pod_id) : null,
      max_brands_per_day: Number(form.max_brands_per_day),
    };
    try {
      if (editing) {
        await api.put(`/employees/${editing.id}`, payload);
        addToast('Employee updated successfully');
      } else {
        await api.post('/employees', payload);
        addToast('Employee created successfully');
      }
      setModalOpen(false);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to save employee', 'error');
    }
  };

  const handleDeactivate = async (emp) => {
    try {
      await api.delete(`/employees/${emp.id}`);
      addToast(`${emp.full_name} deactivated`);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Action failed', 'error');
    }
  };

  const designations = [...new Set(employees.map((e) => e.designation).filter(Boolean))];
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const columns = [
    {
      key: 'employee_code',
      label: 'Emp ID',
      sortable: true,
      render: (r) => <span className="font-mono text-xs font-semibold text-slate-800">{r.employee_code}</span>,
    },
    {
      key: 'full_name',
      label: 'Employee',
      sortable: true,
      render: (r) => (
        <div>
          <Link to={`/employees/${r.id}`} className="font-semibold text-blue-600 hover:underline">
            {r.full_name}
          </Link>
          <div className="text-xs text-slate-500">{r.email}</div>
        </div>
      ),
    },
    { key: 'designation', label: 'Designation', sortable: true },
    {
      key: 'pod_name',
      label: 'Pod / Lead',
      sortable: true,
      render: (r) => (
        <div>
          <div className="text-xs font-medium text-slate-800">{r.pod_name || 'Unassigned'}</div>
          {r.pod_lead_name && <div className="text-[11px] text-slate-500">Lead: {r.pod_lead_name}</div>}
        </div>
      ),
    },
    {
      key: 'weekly_off_day',
      label: 'Weekly Off',
      sortable: true,
      render: (r) => <span className="text-xs font-medium">{r.weekly_off_day}</span>,
    },
    {
      key: 'assigned_brands_count',
      label: 'Allocation',
      sortable: true,
      render: (r) => (
        <span className="text-xs text-slate-600">
          {r.assigned_brands_count} brands / {r.assigned_processes_count} proc
        </span>
      ),
    },
    {
      key: 'employment_status',
      label: 'Status',
      sortable: true,
      render: (r) => <Badge value={r.employment_status} />,
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <Link
            to={`/employees/${r.id}`}
            title="View employee details"
            className="p-1.5 rounded-md text-slate-500 hover:text-blue-600 hover:bg-blue-50"
          >
            <Eye className="w-4 h-4" />
          </Link>
          {isOpsManager && (
            <>
              <button
                type="button"
                onClick={() => openEdit(r)}
                title="Edit employee"
                className="p-1.5 rounded-md text-slate-500 hover:text-blue-600 hover:bg-blue-50"
              >
                <Edit2 className="w-4 h-4" />
              </button>
              {r.employment_status === 'ACTIVE' && (
                <button
                  type="button"
                  onClick={() => setConfirmDeactivate(r)}
                  title="Deactivate employee"
                  className="p-1.5 rounded-md text-slate-500 hover:text-red-600 hover:bg-red-50"
                >
                  <UserX className="w-4 h-4" />
                </button>
              )}
            </>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm text-slate-600">
            Manage {total} operational employees, pod assignments, and weekly-off patterns.
          </p>
        </div>
        {isOpsManager && (
          <button
            type="button"
            onClick={openCreate}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold"
          >
            <Plus className="w-4 h-4" /> Add Employee
          </button>
        )}
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 bg-white p-3.5 rounded-xl border border-slate-200">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search name, ID, email..."
            className="w-full pl-9 pr-3 py-1.5 rounded-lg border border-slate-200 text-sm focus:outline-none focus:border-blue-500"
          />
        </div>
        <select
          value={podFilter}
          onChange={(e) => {
            setPodFilter(e.target.value);
            setPage(1);
          }}
          aria-label="Filter by pod"
          className="px-3 py-1.5 rounded-lg border border-slate-200 text-sm bg-white"
        >
          <option value="">All Pods</option>
          {pods.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <select
          value={designationFilter}
          onChange={(e) => {
            setDesignationFilter(e.target.value);
            setPage(1);
          }}
          aria-label="Filter by designation"
          className="px-3 py-1.5 rounded-lg border border-slate-200 text-sm bg-white"
        >
          <option value="">All Designations</option>
          {designations.map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          aria-label="Filter by status"
          className="px-3 py-1.5 rounded-lg border border-slate-200 text-sm bg-white"
        >
          <option value="">All Statuses</option>
          <option value="ACTIVE">Active</option>
          <option value="ON_NOTICE">On Notice</option>
          <option value="INACTIVE">Inactive</option>
        </select>
      </div>

      {loading ? (
        <div className="h-64 rounded-xl bg-white border border-slate-200 animate-pulse" />
      ) : (
        <DataTable caption="Employee Directory" columns={columns} data={employees} />
      )}

      {/* Pagination */}
      <div className="flex items-center justify-between text-xs text-slate-600">
        <span>
          Showing page {page} of {totalPages} ({total} total employees)
        </span>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white disabled:opacity-50"
          >
            Previous
          </button>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white disabled:opacity-50"
          >
            Next
          </button>
        </div>
      </div>

      {/* Add/Edit Modal */}
      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Edit ${editing.full_name}` : 'Add New Employee'}
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleSubmit} className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Employee ID *</label>
            <input
              required
              disabled={!!editing}
              value={form.employee_code}
              onChange={(e) => setForm({ ...form, employee_code: e.target.value })}
              placeholder="EMP-035"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 disabled:bg-slate-100"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name *</label>
            <input
              required
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Email *</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Phone</label>
            <input
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Department *</label>
            <input
              required
              value={form.department}
              onChange={(e) => setForm({ ...form, department: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Designation *</label>
            <input
              required
              value={form.designation}
              onChange={(e) => setForm({ ...form, designation: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Operational Pod</label>
            <select
              value={form.pod_id}
              onChange={(e) => setForm({ ...form, pod_id: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="">Unassigned</option>
              {pods.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Date of Joining *</label>
            <input
              type="date"
              required
              value={form.date_of_joining}
              onChange={(e) => setForm({ ...form, date_of_joining: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Weekly Off Day *</label>
            <select
              value={form.weekly_off_day}
              onChange={(e) => setForm({ ...form, weekly_off_day: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              {WEEKDAYS.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Preferred Weekly Off</label>
            <select
              value={form.preferred_weekly_off}
              onChange={(e) => setForm({ ...form, preferred_weekly_off: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              {WEEKDAYS.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Max Brands/Day</label>
            <input
              type="number"
              min={1}
              max={10}
              value={form.max_brands_per_day}
              onChange={(e) => setForm({ ...form, max_brands_per_day: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Employment Status</label>
            <select
              value={form.employment_status}
              onChange={(e) => setForm({ ...form, employment_status: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="ACTIVE">Active</option>
              <option value="ON_NOTICE">On Notice</option>
              <option value="INACTIVE">Inactive</option>
            </select>
          </div>

          <div className="sm:col-span-2 flex justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="px-4 py-2 rounded-lg border border-slate-300 text-slate-700 font-medium"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-semibold"
            >
              {editing ? 'Save Changes' : 'Create Employee'}
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        isOpen={!!confirmDeactivate}
        onClose={() => setConfirmDeactivate(null)}
        onConfirm={() => handleDeactivate(confirmDeactivate)}
        title="Deactivate Employee"
        message={`Are you sure you want to deactivate ${confirmDeactivate?.full_name}? They will no longer be scheduled in new rosters.`}
        confirmLabel="Deactivate"
      />
    </div>
  );
}
