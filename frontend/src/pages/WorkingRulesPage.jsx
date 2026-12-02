import React, { useEffect, useState } from 'react';
import { Edit2, Plus, Trash2 } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';
import DataTable from '../components/DataTable';
import Modal from '../components/Modal';

export default function WorkingRulesPage() {
  const { isOpsManager } = useAuth();
  const { addToast } = useToast();

  const [rules, setRules] = useState([]);
  const [specialDays, setSpecialDays] = useState([]);
  const [brands, setBrands] = useState([]);
  const [processes, setProcesses] = useState([]);

  const [ruleModal, setRuleModal] = useState(false);
  const [editingRule, setEditingRule] = useState(null);
  const [ruleForm, setRuleForm] = useState({
    rule_name: '',
    brand_id: '',
    process_id: '',
    calendar_type: '365_DAYS',
    min_staff_default: 1,
    sunday_override: '',
  });

  const [specialModal, setSpecialModal] = useState(false);
  const [specialForm, setSpecialForm] = useState({
    brand_id: '',
    process_id: '',
    override_date: '2026-12-20',
    is_operating: true,
    min_staff: 2,
    reason: '',
  });

  const loadData = async () => {
    const [rRes, sRes, bRes, pRes] = await Promise.all([
      api.get('/working-rules'),
      api.get('/working-rules/special-days'),
      api.get('/brands'),
      api.get('/processes'),
    ]);
    setRules(rRes.data || []);
    setSpecialDays(sRes.data || []);
    setBrands(bRes.data || []);
    setProcesses(pRes.data || []);
  };

  useEffect(() => {
    loadData();
  }, []);

  const openEditRule = (r) => {
    setEditingRule(r);
    setRuleForm({
      rule_name: r.rule_name,
      brand_id: r.brand_id,
      process_id: r.process_id || '',
      calendar_type: r.calendar_type,
      min_staff_default: r.min_staff_default,
      sunday_override: r.day_min_staff_overrides?.SUNDAY ?? '',
    });
    setRuleModal(true);
  };

  const handleSaveRule = async (e) => {
    e.preventDefault();
    const overrides = ruleForm.sunday_override !== '' ? { SUNDAY: Number(ruleForm.sunday_override) } : null;
    const payload = {
      rule_name: ruleForm.rule_name,
      brand_id: Number(ruleForm.brand_id),
      process_id: ruleForm.process_id ? Number(ruleForm.process_id) : null,
      calendar_type: ruleForm.calendar_type,
      min_staff_default: Number(ruleForm.min_staff_default),
      day_min_staff_overrides: overrides,
    };
    try {
      if (editingRule) {
        await api.put(`/working-rules/${editingRule.id}`, payload);
        addToast('Working rule updated (revalidate affected rosters to see impact)');
      } else {
        await api.post('/working-rules', payload);
        addToast('Working rule created');
      }
      setRuleModal(false);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to save working rule', 'error');
    }
  };

  const handleCreateSpecial = async (e) => {
    e.preventDefault();
    try {
      await api.post('/working-rules/special-days', {
        brand_id: Number(specialForm.brand_id),
        process_id: specialForm.process_id ? Number(specialForm.process_id) : null,
        override_date: specialForm.override_date,
        is_operating: specialForm.is_operating,
        min_staff: Number(specialForm.min_staff),
        reason: specialForm.reason,
      });
      addToast('Special operating day saved');
      setSpecialModal(false);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to save special day', 'error');
    }
  };

  const ruleColumns = [
    { key: 'brand_name', label: 'Brand', sortable: true },
    {
      key: 'process_name',
      label: 'Process',
      sortable: true,
      render: (r) => r.process_name || 'All Brand Processes',
    },
    {
      key: 'calendar_type',
      label: 'Operating Calendar',
      sortable: true,
      render: (r) => <Badge value={r.calendar_type} />,
    },
    {
      key: 'min_staff_default',
      label: 'Min Staff',
      sortable: true,
      render: (r) => (
        <span className="text-xs">
          <strong>{r.min_staff_default}</strong>/day
          {r.day_min_staff_overrides?.SUNDAY !== undefined && (
            <span className="ml-1.5 text-slate-500">(Sun: {r.day_min_staff_overrides.SUNDAY})</span>
          )}
        </span>
      ),
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (r) =>
        isOpsManager ? (
          <button
            type="button"
            onClick={() => openEditRule(r)}
            className="p-1.5 rounded text-slate-500 hover:text-blue-600 hover:bg-blue-50"
          >
            <Edit2 className="w-4 h-4" />
          </button>
        ) : null,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Brand & process operating calendars are decoupled from individual employee weekly offs.
        </p>
        {isOpsManager && (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => {
                setSpecialForm({
                  brand_id: brands[0]?.id || '',
                  process_id: '',
                  override_date: '2026-12-20',
                  is_operating: true,
                  min_staff: 2,
                  reason: 'Peak Campaign',
                });
                setSpecialModal(true);
              }}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm font-medium text-slate-700"
            >
              <Plus className="w-4 h-4" /> Special Operating Day
            </button>
            <button
              type="button"
              onClick={() => {
                setEditingRule(null);
                setRuleForm({
                  rule_name: '',
                  brand_id: brands[0]?.id || '',
                  process_id: processes[0]?.id || '',
                  calendar_type: '365_DAYS',
                  min_staff_default: 1,
                  sunday_override: '',
                });
                setRuleModal(true);
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 text-white text-sm font-semibold"
            >
              <Plus className="w-4 h-4" /> Add Rule
            </button>
          </div>
        )}
      </div>

      <DataTable caption="Brand and Process Working Rules" columns={ruleColumns} data={rules} />

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">Special Operating Day Overrides</h2>
        {specialDays.length === 0 ? (
          <p className="text-xs text-slate-500">No special operating days configured.</p>
        ) : (
          <div className="divide-y divide-slate-100 text-xs">
            {specialDays.map((s) => (
              <div key={s.id} className="py-2.5 flex items-center justify-between">
                <div>
                  <span className="font-mono font-semibold text-slate-800">{s.override_date}</span>
                  <span className="ml-2 font-semibold">{s.brand_name}</span>
                  {s.process_name && <span className="ml-1.5 text-slate-500">({s.process_name})</span>}
                  <span className="ml-2 text-slate-600">• Min Staff: {s.min_staff} • {s.reason}</span>
                </div>
                {isOpsManager && (
                  <button
                    type="button"
                    onClick={async () => {
                      await api.delete(`/working-rules/special-days/${s.id}`);
                      loadData();
                    }}
                    className="text-red-600 hover:underline"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <Modal isOpen={ruleModal} onClose={() => setRuleModal(false)} title={editingRule ? 'Edit Working Rule' : 'Add Working Rule'}>
        <form onSubmit={handleSaveRule} className="space-y-3.5 text-sm">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Rule Name *</label>
            <input
              required
              value={ruleForm.rule_name}
              onChange={(e) => setRuleForm({ ...ruleForm, rule_name: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Brand</label>
              <select
                disabled={!!editingRule}
                value={ruleForm.brand_id}
                onChange={(e) => setRuleForm({ ...ruleForm, brand_id: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white disabled:bg-slate-100"
              >
                {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Process</label>
              <select
                disabled={!!editingRule}
                value={ruleForm.process_id}
                onChange={(e) => setRuleForm({ ...ruleForm, process_id: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white disabled:bg-slate-100"
              >
                <option value="">Brand-wide Default</option>
                {processes.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Calendar Type</label>
            <select
              value={ruleForm.calendar_type}
              onChange={(e) => setRuleForm({ ...ruleForm, calendar_type: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="365_DAYS">365-Day Operations</option>
              <option value="DAILY_EXCEPT_HOLIDAYS">Daily Except Public Holidays</option>
              <option value="SUNDAYS_AND_HOLIDAYS_OFF">Sundays & Public Holidays Off</option>
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Default Min Staff</label>
              <input
                type="number"
                min={0}
                max={20}
                value={ruleForm.min_staff_default}
                onChange={(e) => setRuleForm({ ...ruleForm, min_staff_default: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Sunday Override (Optional)</label>
              <input
                type="number"
                min={0}
                max={20}
                placeholder="Same as default"
                value={ruleForm.sunday_override}
                onChange={(e) => setRuleForm({ ...ruleForm, sunday_override: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setRuleModal(false)} className="px-4 py-2 rounded-lg border border-slate-300">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Save Rule</button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={specialModal} onClose={() => setSpecialModal(false)} title="Configure Special Operating Day">
        <form onSubmit={handleCreateSpecial} className="space-y-3.5 text-sm">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Brand</label>
              <select
                value={specialForm.brand_id}
                onChange={(e) => setSpecialForm({ ...specialForm, brand_id: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Date</label>
              <input
                type="date"
                required
                value={specialForm.override_date}
                onChange={(e) => setSpecialForm({ ...specialForm, override_date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Min Staff Required</label>
              <input
                type="number"
                min={0}
                max={20}
                value={specialForm.min_staff}
                onChange={(e) => setSpecialForm({ ...specialForm, min_staff: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
            <label className="flex items-center gap-2 pt-6 text-xs font-medium">
              <input
                type="checkbox"
                checked={specialForm.is_operating}
                onChange={(e) => setSpecialForm({ ...specialForm, is_operating: e.target.checked })}
              />
              Operating on this date
            </label>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Reason</label>
            <input
              value={specialForm.reason}
              onChange={(e) => setSpecialForm({ ...specialForm, reason: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setSpecialModal(false)} className="px-4 py-2 rounded-lg border border-slate-300">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Save Override</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
