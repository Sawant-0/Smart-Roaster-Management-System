import React, { useEffect, useState } from 'react';
import { Edit2, Plus, Trash2 } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';
import DataTable from '../components/DataTable';
import Modal from '../components/Modal';

export default function HolidaysPage() {
  const { isOpsManager } = useAuth();
  const { addToast } = useToast();

  const [holidays, setHolidays] = useState([]);
  const [brands, setBrands] = useState([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({
    name: '',
    holiday_date: '2026-12-26',
    description: '',
    scope: 'COMPANY_WIDE',
    brand_ids: [],
  });

  const loadData = async () => {
    const [hRes, bRes] = await Promise.all([api.get('/holidays'), api.get('/brands')]);
    setHolidays(hRes.data || []);
    setBrands(bRes.data || []);
  };

  useEffect(() => {
    loadData();
  }, []);

  const toggleBrand = (id) => {
    setForm((prev) => ({
      ...prev,
      brand_ids: prev.brand_ids.includes(id)
        ? prev.brand_ids.filter((b) => b !== id)
        : [...prev.brand_ids, id],
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      if (editing) {
        await api.put(`/holidays/${editing.id}`, form);
        addToast('Public holiday updated');
      } else {
        await api.post('/holidays', form);
        addToast('Public holiday added');
      }
      setModalOpen(false);
      setEditing(null);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to save holiday', 'error');
    }
  };

  const columns = [
    {
      key: 'holiday_date',
      label: 'Date',
      sortable: true,
      render: (r) => <span className="font-mono text-xs font-semibold text-slate-900">{r.holiday_date}</span>,
    },
    { key: 'name', label: 'Holiday Name', sortable: true },
    {
      key: 'scope',
      label: 'Scope',
      sortable: true,
      render: (r) => <Badge value={r.scope} />,
    },
    {
      key: 'brand_names',
      label: 'Applicable Brands',
      render: (r) =>
        r.scope === 'COMPANY_WIDE' ? (
          <span className="text-xs text-slate-600">All Brands</span>
        ) : (
          <span className="text-xs font-medium text-blue-700">{r.brand_names.join(', ')}</span>
        ),
    },
    { key: 'description', label: 'Description' },
    {
      key: 'actions',
      label: '',
      render: (r) =>
        isOpsManager ? (
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => {
                setEditing(r);
                setForm({
                  name: r.name,
                  holiday_date: r.holiday_date,
                  description: r.description || '',
                  scope: r.scope,
                  brand_ids: r.brand_ids || [],
                });
                setModalOpen(true);
              }}
              title="Edit holiday"
              className="p-1.5 rounded text-slate-400 hover:text-blue-600 hover:bg-blue-50"
            >
              <Edit2 className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={async () => {
                await api.delete(`/holidays/${r.id}`);
                addToast('Holiday removed');
                loadData();
              }}
              title="Delete holiday"
              className="p-1.5 rounded text-slate-400 hover:text-red-600 hover:bg-red-50"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        ) : null,
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Configure company-wide and brand-specific public holidays respected by working calendars.
        </p>
        {isOpsManager && (
          <button
            type="button"
            onClick={() => {
              setEditing(null);
              setForm({
                name: '',
                holiday_date: '2026-12-26',
                description: '',
                scope: 'COMPANY_WIDE',
                brand_ids: [],
              });
              setModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 text-white text-sm font-semibold"
          >
            <Plus className="w-4 h-4" /> Add Holiday
          </button>
        )}
      </div>

      <DataTable caption="Public Holidays" columns={columns} data={holidays} />

      <Modal isOpen={modalOpen} onClose={() => setModalOpen(false)} title={editing ? 'Edit Public Holiday' : 'Add Public Holiday'}>
        <form onSubmit={handleSubmit} className="space-y-3.5 text-sm">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Holiday Name *</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Date *</label>
              <input
                type="date"
                required
                value={form.holiday_date}
                onChange={(e) => setForm({ ...form, holiday_date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Scope</label>
            <select
              value={form.scope}
              onChange={(e) => setForm({ ...form, scope: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="COMPANY_WIDE">Company-Wide</option>
              <option value="BRAND_SPECIFIC">Brand-Specific</option>
            </select>
          </div>
          {form.scope === 'BRAND_SPECIFIC' && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Select Applicable Brands</label>
              <div className="grid grid-cols-2 gap-1.5 max-h-36 overflow-y-auto p-2 border border-slate-200 rounded-lg">
                {brands.map((b) => (
                  <label key={b.id} className="flex items-center gap-2 text-xs">
                    <input
                      type="checkbox"
                      checked={form.brand_ids.includes(b.id)}
                      onChange={() => toggleBrand(b.id)}
                    />
                    {b.name}
                  </label>
                ))}
              </div>
            </div>
          )}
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
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Save Holiday</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
