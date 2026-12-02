import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Edit2, Plus } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';
import Modal from '../components/Modal';

export default function ProcessesPage() {
  const { isOpsManager } = useAuth();
  const { addToast } = useToast();
  const [searchParams] = useSearchParams();

  const [processes, setProcesses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(searchParams.get('action') === 'add');
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({ process_code: '', name: '', description: '' });

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await api.get('/processes');
      setProcesses(res.data || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      if (editing) {
        await api.put(`/processes/${editing.id}`, form);
        addToast('Process updated');
      } else {
        await api.post('/processes', form);
        addToast('Process created');
      }
      setModalOpen(false);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to save process', 'error');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Manage CS, ACC, Retention, NDR, and custom brand-specific operational processes.
        </p>
        {isOpsManager && (
          <button
            type="button"
            onClick={() => {
              setEditing(null);
              setForm({ process_code: '', name: '', description: '' });
              setModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold"
          >
            <Plus className="w-4 h-4" /> Add Process
          </button>
        )}
      </div>

      {loading ? (
        <div className="h-48 rounded-xl bg-white border border-slate-200 animate-pulse" />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {processes.map((p) => (
            <div key={p.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-start justify-between">
                <div>
                  <span className="px-2 py-0.5 rounded bg-blue-50 text-blue-700 font-mono text-xs font-semibold">
                    {p.process_code}
                  </span>
                  <h2 className="text-base font-semibold text-slate-900 mt-1.5">{p.name}</h2>
                  <p className="text-xs text-slate-500 mt-1">{p.description}</p>
                </div>
                {isOpsManager && (
                  <button
                    type="button"
                    onClick={() => {
                      setEditing(p);
                      setForm({ process_code: p.process_code, name: p.name, description: p.description || '' });
                      setModalOpen(true);
                    }}
                    className="p-1.5 rounded-md text-slate-500 hover:text-blue-600 hover:bg-blue-50"
                  >
                    <Edit2 className="w-4 h-4" />
                  </button>
                )}
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                <span><strong>{p.brands_count}</strong> Brands</span>
                <span><strong>{p.employees_count}</strong> Assigned Staff</span>
              </div>

              {p.brand_links?.length > 0 && (
                <div className="mt-3 space-y-1 max-h-36 overflow-y-auto">
                  {p.brand_links.map((bl) => (
                    <div key={bl.brand_id} className="flex items-center justify-between text-[11px] bg-slate-50 px-2 py-1 rounded">
                      <span className="truncate font-medium text-slate-700">{bl.brand_name}</span>
                      <Badge value={bl.calendar_type} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      <Modal isOpen={modalOpen} onClose={() => setModalOpen(false)} title={editing ? 'Edit Process' : 'Create Process'}>
        <form onSubmit={handleSubmit} className="space-y-3.5 text-sm">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Process Code *</label>
            <input
              required
              disabled={!!editing}
              value={form.process_code}
              onChange={(e) => setForm({ ...form, process_code: e.target.value })}
              placeholder="VIP_CS"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 disabled:bg-slate-100"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Process Name *</label>
            <input
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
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
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-lg border border-slate-300">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">
              {editing ? 'Save Changes' : 'Create Process'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
