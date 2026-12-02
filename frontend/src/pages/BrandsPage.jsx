import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Edit2, Eye, Plus, Settings2, Trash2 } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';
import Modal from '../components/Modal';

const CALENDARS = [
  { value: '365_DAYS', label: '365-Day Operations (incl. Sundays & Holidays)' },
  { value: 'DAILY_EXCEPT_HOLIDAYS', label: 'Daily Except Public Holidays' },
  { value: 'SUNDAYS_AND_HOLIDAYS_OFF', label: 'Sundays & Public Holidays Off' },
];

export default function BrandsPage() {
  const { isOpsManager } = useAuth();
  const { addToast } = useToast();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [brands, setBrands] = useState([]);
  const [processes, setProcesses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [brandDetailModal, setBrandDetailModal] = useState(null);

  const [modalOpen, setModalOpen] = useState(searchParams.get('action') === 'add');
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({
    brand_code: '',
    name: '',
    description: '',
    default_calendar_type: 'SUNDAYS_AND_HOLIDAYS_OFF',
    min_daily_coverage: 1,
    status: 'ACTIVE',
  });

  const [procModalBrand, setProcModalBrand] = useState(null);
  const [procForm, setProcForm] = useState({
    process_id: '',
    calendar_type: '365_DAYS',
    min_staff_required: 1,
  });

  const loadData = async () => {
    setLoading(true);
    try {
      const [bRes, pRes] = await Promise.all([api.get('/brands'), api.get('/processes')]);
      setBrands(bRes.data || []);
      setProcesses(pRes.data || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({
      brand_code: '',
      name: '',
      description: '',
      default_calendar_type: 'SUNDAYS_AND_HOLIDAYS_OFF',
      min_daily_coverage: 1,
      status: 'ACTIVE',
    });
    setModalOpen(true);
  };

  const openEdit = (b) => {
    setEditing(b);
    setForm({
      brand_code: b.brand_code,
      name: b.name,
      description: b.description || '',
      default_calendar_type: b.default_calendar_type,
      min_daily_coverage: b.min_daily_coverage,
      status: b.status,
    });
    setModalOpen(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      if (editing) {
        await api.put(`/brands/${editing.id}`, form);
        addToast('Brand updated');
      } else {
        await api.post('/brands', { ...form, min_daily_coverage: Number(form.min_daily_coverage) });
        addToast('Brand created');
      }
      setModalOpen(false);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to save brand', 'error');
    }
  };

  const handleAttachProcess = async (e) => {
    e.preventDefault();
    try {
      await api.post(`/brands/${procModalBrand.id}/processes`, {
        process_id: Number(procForm.process_id),
        calendar_type: procForm.calendar_type,
        min_staff_required: Number(procForm.min_staff_required),
        is_active: true,
      });
      addToast('Process rule configured on brand');
      setProcModalBrand(null);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to attach process', 'error');
    }
  };

  const detachProcess = async (brandId, procId) => {
    try {
      await api.delete(`/brands/${brandId}/processes/${procId}`);
      addToast('Process detached');
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to remove process', 'error');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Configure D2C brands, single/multi-resource models, and process-specific operating calendars.
        </p>
        {isOpsManager && (
          <button
            type="button"
            onClick={openCreate}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold"
          >
            <Plus className="w-4 h-4" /> Add Brand
          </button>
        )}
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-44 rounded-xl bg-white border border-slate-200 animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {brands.map((b) => {
            const isMulti = (b.primary_employees_count ?? b.assigned_employees_count) > 1;
            const openBrandDetail = async () => {
              const res = await api.get(`/brands/${b.id}`);
              setBrandDetailModal(res.data);
            };
            return (
              <div key={b.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs flex flex-col justify-between">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs font-semibold text-blue-600">{b.brand_code}</span>
                        <Badge value={b.status} />
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-[11px] font-medium">
                          {isMulti
                            ? `Multi-Resource (${b.primary_employees_count} primary)`
                            : `Single-Resource (${b.primary_employees_count} primary${b.backup_employees_count ? `, ${b.backup_employees_count} backup` : ''})`}
                        </span>
                      </div>
                      <h2 className="text-base font-semibold text-slate-900 mt-1">{b.name}</h2>
                      <p className="text-xs text-slate-500 mt-0.5">{b.description || 'No description'}</p>
                    </div>
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={openBrandDetail}
                        title="View assigned team & roster"
                        className="p-1.5 rounded-md text-slate-500 hover:text-blue-600 hover:bg-blue-50"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                      {isOpsManager && (
                        <>
                          <button
                            type="button"
                            onClick={() => {
                              setProcModalBrand(b);
                              setProcForm({
                                process_id: processes[0]?.id || '',
                                calendar_type: b.default_calendar_type,
                                min_staff_required: 1,
                              });
                            }}
                            title="Configure process rule"
                            className="p-1.5 rounded-md text-slate-500 hover:text-blue-600 hover:bg-blue-50"
                          >
                            <Settings2 className="w-4 h-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() => openEdit(b)}
                            title="Edit brand"
                            className="p-1.5 rounded-md text-slate-500 hover:text-blue-600 hover:bg-blue-50"
                          >
                            <Edit2 className="w-4 h-4" />
                          </button>
                        </>
                      )}
                    </div>
                  </div>

                  <div className="mt-4 pt-3 border-t border-slate-100">
                    <div className="text-xs font-semibold text-slate-700 mb-2">
                      Configured Processes & Operating Calendars
                    </div>
                    <div className="space-y-1.5">
                      {b.brand_processes.length === 0 ? (
                        <p className="text-xs text-slate-400">No processes attached yet.</p>
                      ) : (
                        b.brand_processes.map((bp) => (
                          <div
                            key={bp.id}
                            className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-slate-50 border border-slate-100 text-xs"
                          >
                            <div className="flex items-center gap-2">
                              <span className="font-mono font-semibold text-slate-800">{bp.process_code}</span>
                              <span className="text-slate-600">{bp.process_name}</span>
                            </div>
                            <div className="flex items-center gap-2">
                              <span className="text-[11px] text-slate-500">Min: {bp.min_staff_required}</span>
                              <Badge value={bp.calendar_type} />
                              {isOpsManager && (
                                <button
                                  type="button"
                                  onClick={() => detachProcess(b.id, bp.process_id)}
                                  aria-label={`Remove ${bp.process_code}`}
                                  className="text-slate-400 hover:text-red-600"
                                >
                                  <Trash2 className="w-3.5 h-3.5" />
                                </button>
                              )}
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Brand Create/Edit Modal */}
      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Edit ${editing.name}` : 'Create Brand'}
      >
        <form onSubmit={handleSubmit} className="space-y-3.5 text-sm">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Brand Code *</label>
              <input
                required
                disabled={!!editing}
                value={form.brand_code}
                onChange={(e) => setForm({ ...form, brand_code: e.target.value })}
                placeholder="BRAND-NEW"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 disabled:bg-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Brand Name *</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Description</label>
            <textarea
              rows={2}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Default Operating Calendar</label>
              <select
                value={form.default_calendar_type}
                onChange={(e) => setForm({ ...form, default_calendar_type: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                {CALENDARS.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Min Daily Coverage</label>
              <input
                type="number"
                min={1}
                max={20}
                value={form.min_daily_coverage}
                onChange={(e) => setForm({ ...form, min_daily_coverage: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-lg border border-slate-300 text-slate-700">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">
              {editing ? 'Update Brand' : 'Create Brand'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Attach Process Modal */}
      <Modal
        isOpen={!!procModalBrand}
        onClose={() => setProcModalBrand(null)}
        title={`Configure Process for ${procModalBrand?.name || ''}`}
      >
        <form onSubmit={handleAttachProcess} className="space-y-4 text-sm">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Process</label>
            <select
              required
              value={procForm.process_id}
              onChange={(e) => setProcForm({ ...procForm, process_id: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              {processes.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.process_code} — {p.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Process Operating Calendar</label>
            <select
              value={procForm.calendar_type}
              onChange={(e) => setProcForm({ ...procForm, calendar_type: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              {CALENDARS.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Minimum Staff Required</label>
            <input
              type="number"
              min={1}
              max={20}
              value={procForm.min_staff_required}
              onChange={(e) => setProcForm({ ...procForm, min_staff_required: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setProcModalBrand(null)} className="px-4 py-2 rounded-lg border border-slate-300">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">
              Save Process Rule
            </button>
          </div>
        </form>
      </Modal>

      {/* Brand Team & Coverage Modal */}
      <Modal
        isOpen={!!brandDetailModal}
        onClose={() => setBrandDetailModal(null)}
        title={`${brandDetailModal?.brand?.name || ''} — Assigned Employees & Coverage`}
        maxWidth="max-w-2xl"
      >
        {brandDetailModal && (
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between bg-slate-50 p-3 rounded-lg border border-slate-200">
              <span>
                Default Calendar: <Badge value={brandDetailModal.brand.default_calendar_type} />
              </span>
              <button
                type="button"
                onClick={() => {
                  setBrandDetailModal(null);
                  navigate('/rosters');
                }}
                className="text-blue-600 font-semibold hover:underline"
              >
                Open Brand-wise Roster →
              </button>
            </div>
            <div className="divide-y divide-slate-100 max-h-80 overflow-y-auto">
              {brandDetailModal.assignments.length === 0 ? (
                <p className="py-4 text-slate-500">No employees assigned yet.</p>
              ) : (
                brandDetailModal.assignments.map((a) => (
                  <div key={a.id} className="py-2 flex items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold text-slate-900">{a.employee_name}</span>
                      <span className="ml-2 font-mono text-slate-500">{a.employee_code}</span>
                      <span className="ml-2 text-slate-500">• Off: {a.weekly_off_day}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-semibold text-blue-700">{a.process_code}</span>
                      <Badge value={a.assignment_role} />
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
