import React, { useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';
import DataTable from '../components/DataTable';
import Modal from '../components/Modal';

export default function AssignmentsPage() {
  const { isOpsManager } = useAuth();
  const { addToast } = useToast();

  const [assignments, setAssignments] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [brands, setBrands] = useState([]);
  const [processes, setProcesses] = useState([]);
  const [brandFilter, setBrandFilter] = useState('');
  const [empFilter, setEmpFilter] = useState('');
  const [modalOpen, setModalOpen] = useState(false);

  const [form, setForm] = useState({
    employee_id: '',
    brand_id: '',
    process_id: '',
    assignment_role: 'PRIMARY',
    workload_percentage: 50,
    start_date: '2026-01-01',
    end_date: '',
  });

  const loadData = async () => {
    const [aRes, eRes, bRes, pRes] = await Promise.all([
      api.get('/assignments', {
        params: {
          brand_id: brandFilter || undefined,
          employee_id: empFilter || undefined,
        },
      }),
      api.get('/employees', { params: { page_size: 200 } }),
      api.get('/brands'),
      api.get('/processes'),
    ]);
    setAssignments(aRes.data || []);
    setEmployees(eRes.data.items || []);
    setBrands(bRes.data || []);
    setProcesses(pRes.data || []);
  };

  useEffect(() => {
    loadData();
  }, [brandFilter, empFilter]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post('/assignments', {
        ...form,
        employee_id: Number(form.employee_id),
        brand_id: Number(form.brand_id),
        process_id: Number(form.process_id),
        workload_percentage: Number(form.workload_percentage),
        end_date: form.end_date || null,
      });
      addToast('Allocation created');
      setModalOpen(false);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Invalid assignment', 'error');
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/assignments/${id}`);
      addToast('Allocation removed');
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to remove allocation', 'error');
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
          <span className="ml-2 font-mono text-xs text-slate-500">{r.employee_code}</span>
        </div>
      ),
    },
    { key: 'brand_name', label: 'Brand', sortable: true },
    {
      key: 'process_code',
      label: 'Process',
      sortable: true,
      render: (r) => (
        <span>
          <span className="font-mono font-semibold text-blue-700">{r.process_code}</span>{' '}
          <span className="text-xs text-slate-500">{r.process_name}</span>
        </span>
      ),
    },
    {
      key: 'assignment_role',
      label: 'Role',
      sortable: true,
      render: (r) => <Badge value={r.assignment_role} />,
    },
    {
      key: 'workload_percentage',
      label: 'Workload',
      sortable: true,
      render: (r) => <span className="font-medium">{r.workload_percentage}%</span>,
    },
    {
      key: 'start_date',
      label: 'Period',
      render: (r) => (
        <span className="text-xs font-mono text-slate-600">
          {r.start_date} → {r.end_date || 'Ongoing'}
        </span>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      render: (r) => <Badge value={r.status} />,
    },
    {
      key: 'actions',
      label: '',
      render: (r) =>
        isOpsManager ? (
          <button
            type="button"
            onClick={() => handleDelete(r.id)}
            title="Remove assignment"
            className="p-1.5 rounded text-slate-400 hover:text-red-600 hover:bg-red-50"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        ) : null,
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Dynamically allocate employees across single or multiple brands and processes without code changes.
        </p>
        {isOpsManager && (
          <button
            type="button"
            onClick={() => {
              setForm({
                employee_id: employees[0]?.id || '',
                brand_id: brands[0]?.id || '',
                process_id: processes[0]?.id || '',
                assignment_role: 'BACKUP',
                workload_percentage: 25,
                start_date: '2026-12-01',
                end_date: '',
              });
              setModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold"
          >
            <Plus className="w-4 h-4" /> New Allocation
          </button>
        )}
      </div>

      <div className="flex flex-wrap gap-3 bg-white p-3.5 rounded-xl border border-slate-200">
        <select
          value={brandFilter}
          onChange={(e) => setBrandFilter(e.target.value)}
          className="px-3 py-1.5 rounded-lg border border-slate-200 text-sm bg-white"
        >
          <option value="">All Brands</option>
          {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
        </select>
        <select
          value={empFilter}
          onChange={(e) => setEmpFilter(e.target.value)}
          className="px-3 py-1.5 rounded-lg border border-slate-200 text-sm bg-white"
        >
          <option value="">All Employees</option>
          {employees.map((e) => <option key={e.id} value={e.id}>{e.employee_code} — {e.full_name}</option>)}
        </select>
      </div>

      <DataTable caption="Employee Resource Allocations" columns={columns} data={assignments} />

      <Modal isOpen={modalOpen} onClose={() => setModalOpen(false)} title="Assign Employee to Brand & Process">
        <form onSubmit={handleCreate} className="space-y-3.5 text-sm">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Employee *</label>
            <select
              required
              value={form.employee_id}
              onChange={(e) => setForm({ ...form, employee_id: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              {employees.map((e) => (
                <option key={e.id} value={e.id}>{e.employee_code} — {e.full_name}</option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Brand *</label>
              <select
                required
                value={form.brand_id}
                onChange={(e) => setForm({ ...form, brand_id: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Process *</label>
              <select
                required
                value={form.process_id}
                onChange={(e) => setForm({ ...form, process_id: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                {processes.map((p) => <option key={p.id} value={p.id}>{p.process_code} — {p.name}</option>)}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Assignment Role</label>
              <select
                value={form.assignment_role}
                onChange={(e) => setForm({ ...form, assignment_role: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                <option value="PRIMARY">Primary</option>
                <option value="SECONDARY">Secondary</option>
                <option value="BACKUP">Backup</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Workload %</label>
              <input
                type="number"
                min={5}
                max={100}
                value={form.workload_percentage}
                onChange={(e) => setForm({ ...form, workload_percentage: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Start Date</label>
              <input
                type="date"
                required
                value={form.start_date}
                onChange={(e) => setForm({ ...form, start_date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">End Date (Optional)</label>
              <input
                type="date"
                value={form.end_date}
                onChange={(e) => setForm({ ...form, end_date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-lg border border-slate-300">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Save Allocation</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
