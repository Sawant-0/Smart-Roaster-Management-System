import React, { useEffect, useState } from 'react';
import { CheckCircle2, RefreshCw, Search, ShieldAlert, UserCheck } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';
import Modal from '../components/Modal';

export default function ConflictsPage() {
  const { isOpsManager, isPodLead } = useAuth();
  const { addToast } = useToast();

  const [rosters, setRosters] = useState([]);
  const [selectedRosterId, setSelectedRosterId] = useState('');
  const [conflicts, setConflicts] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(true);

  const [severityFilter, setSeverityFilter] = useState('');
  const [mandatoryFilter, setMandatoryFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('OPEN');
  const [search, setSearch] = useState('');

  const [resolveModal, setResolveModal] = useState(null);
  const [resolveForm, setResolveForm] = useState({
    resolution_status: 'RESOLVED',
    replacement_employee_id: '',
    apply_replacement: true,
    resolution_notes: '',
  });

  const loadRosters = async () => {
    const [rRes, eRes] = await Promise.all([
      api.get('/rosters'),
      api.get('/employees', { params: { page_size: 200 } }),
    ]);
    const rList = rRes.data || [];
    setRosters(rList);
    setEmployees(eRes.data.items || []);
    if (rList.length > 0 && !selectedRosterId) {
      setSelectedRosterId(String(rList[0].id));
    }
  };

  const loadConflicts = async () => {
    setLoading(true);
    try {
      const res = await api.get('/conflicts', {
        params: {
          roster_id: selectedRosterId || undefined,
          severity: severityFilter || undefined,
          resolution_status: statusFilter || undefined,
          is_mandatory: mandatoryFilter === '' ? undefined : mandatoryFilter === 'true',
          search: search || undefined,
        },
      });
      setConflicts(res.data || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRosters();
  }, []);

  useEffect(() => {
    loadConflicts();
  }, [selectedRosterId, severityFilter, mandatoryFilter, statusFilter, search]);

  const handleQuickApplySuggestion = async (c) => {
    try {
      await api.post(`/conflicts/${c.id}/resolve`, {
        resolution_status: 'RESOLVED',
        replacement_employee_id: c.suggested_replacement_employee_id,
        apply_replacement: true,
        resolution_notes: `Applied suggested replacement ${c.suggested_replacement_name}`,
      });
      addToast('Replacement assigned and roster revalidated');
      loadConflicts();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Resolution failed', 'error');
    }
  };

  const handleCustomResolve = async (e) => {
    e.preventDefault();
    try {
      await api.post(`/conflicts/${resolveModal.id}/resolve`, {
        resolution_status: resolveForm.resolution_status,
        replacement_employee_id: resolveForm.replacement_employee_id ? Number(resolveForm.replacement_employee_id) : null,
        apply_replacement: resolveForm.apply_replacement && !!resolveForm.replacement_employee_id,
        resolution_notes: resolveForm.resolution_notes,
      });
      addToast('Conflict updated and roster revalidated');
      setResolveModal(null);
      loadConflicts();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Resolution failed', 'error');
    }
  };

  const handleRevalidate = async () => {
    if (!selectedRosterId) return;
    await api.post(`/rosters/${selectedRosterId}/revalidate`);
    addToast('Roster revalidated');
    loadConflicts();
  };

  const mandatoryCount = conflicts.filter((c) => c.is_mandatory).length;
  const prefCount = conflicts.filter((c) => !c.is_mandatory).length;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3 text-xs">
          <span className="px-2.5 py-1 rounded-lg bg-red-50 border border-red-200 text-red-800 font-semibold">
            Mandatory Violations: {mandatoryCount}
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 font-semibold">
            Soft Preference Alerts: {prefCount}
          </span>
        </div>
        {selectedRosterId && (
          <button
            type="button"
            onClick={handleRevalidate}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Revalidate Selected Roster
          </button>
        )}
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 bg-white p-3.5 rounded-xl border border-slate-200 text-xs">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search explanation..."
            className="w-full pl-8 pr-2.5 py-1.5 rounded-lg border border-slate-200"
          />
        </div>
        <select
          value={selectedRosterId}
          onChange={(e) => setSelectedRosterId(e.target.value)}
          className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white"
        >
          <option value="">All Rosters</option>
          {rosters.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select>
        <select
          value={mandatoryFilter}
          onChange={(e) => setMandatoryFilter(e.target.value)}
          className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white"
        >
          <option value="">Mandatory & Preferences</option>
          <option value="true">Mandatory Constraints Only</option>
          <option value="false">Preference Alerts Only</option>
        </select>
        <select
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white"
        >
          <option value="">All Severities</option>
          <option value="CRITICAL">Critical</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white"
        >
          <option value="">All Statuses</option>
          <option value="OPEN">Open</option>
          <option value="RESOLVED">Resolved</option>
          <option value="ACKNOWLEDGED">Acknowledged</option>
        </select>
      </div>

      {/* Conflict List */}
      {loading ? (
        <div className="h-56 rounded-xl bg-white border border-slate-200 animate-pulse" />
      ) : conflicts.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No conflicts match the current filters.
        </div>
      ) : (
        <div className="space-y-2.5">
          {conflicts.map((c) => (
            <div
              key={c.id}
              className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-mono text-slate-400">#{c.id}</span>
                  <Badge value={c.severity} />
                  <span
                    className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                      c.is_mandatory ? 'bg-red-50 text-red-700' : 'bg-amber-50 text-amber-800'
                    }`}
                  >
                    {c.is_mandatory ? 'Mandatory Constraint' : 'Preference Alert'}
                  </span>
                  <span className="font-mono font-semibold text-slate-800">{c.conflict_date}</span>
                  {c.brand_name && (
                    <span className="font-semibold text-slate-900">
                      {c.brand_name} ({c.process_code})
                    </span>
                  )}
                  <Badge value={c.resolution_status} />
                </div>
                <p className="text-sm text-slate-800">{c.explanation}</p>
                {c.suggested_resolution && (
                  <p className="text-xs text-blue-700 flex items-center gap-1">
                    <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
                    Suggested: {c.suggested_resolution}
                  </p>
                )}
              </div>

              {(isOpsManager || isPodLead) && c.resolution_status === 'OPEN' && (
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {c.suggested_replacement_employee_id && (
                    <button
                      type="button"
                      onClick={() => handleQuickApplySuggestion(c)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                    >
                      <UserCheck className="w-3.5 h-3.5" /> Assign {c.suggested_replacement_name}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setResolveModal(c);
                      setResolveForm({
                        resolution_status: 'RESOLVED',
                        replacement_employee_id: String(c.suggested_replacement_employee_id || ''),
                        apply_replacement: true,
                        resolution_notes: '',
                      });
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Resolve
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      <Modal isOpen={!!resolveModal} onClose={() => setResolveModal(null)} title={`Resolve Conflict #${resolveModal?.id || ''}`}>
        <form onSubmit={handleCustomResolve} className="space-y-3.5 text-sm">
          <p className="text-xs text-slate-600 bg-slate-50 p-3 rounded-lg border border-slate-200">
            {resolveModal?.explanation}
          </p>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Resolution Action</label>
            <select
              value={resolveForm.resolution_status}
              onChange={(e) => setResolveForm({ ...resolveForm, resolution_status: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="RESOLVED">Resolve (and optionally assign replacement)</option>
              <option value="ACKNOWLEDGED">Acknowledge Unresolved Gap</option>
              <option value="IGNORED">Ignore Preference Alert</option>
            </select>
          </div>
          {resolveForm.resolution_status === 'RESOLVED' && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Assign Replacement Employee (Optional)</label>
              <select
                value={resolveForm.replacement_employee_id}
                onChange={(e) => setResolveForm({ ...resolveForm, replacement_employee_id: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                <option value="">No replacement — manual note only</option>
                {employees.map((e) => (
                  <option key={e.id} value={e.id}>{e.employee_code} — {e.full_name}</option>
                ))}
              </select>
            </div>
          )}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Resolution Notes</label>
            <textarea
              rows={2}
              value={resolveForm.resolution_notes}
              onChange={(e) => setResolveForm({ ...resolveForm, resolution_notes: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setResolveModal(null)} className="px-4 py-2 rounded-lg border border-slate-300">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Apply & Revalidate</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
