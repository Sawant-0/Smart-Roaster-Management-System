import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Edit3,
  GitCompare,
  History,
  Play,
  RefreshCw,
  Send,
  ShieldCheck,
  Table2,
  UploadCloud,
} from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';
import Modal from '../components/Modal';

const VIEWS = [
  { id: 'company', label: 'Company-wise' },
  { id: 'pod', label: 'Pod-wise' },
  { id: 'brand', label: 'Brand-wise' },
  { id: 'process', label: 'Process-wise' },
  { id: 'employee', label: 'Employee-wise' },
];

const STATUS_SHORT = {
  WORKING: { code: 'W', cls: 'bg-emerald-100 text-emerald-800 border-emerald-200' },
  WEEKLY_OFF: { code: 'WO', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
  LEAVE: { code: 'L', cls: 'bg-amber-100 text-amber-800 border-amber-200' },
  HOLIDAY: { code: 'H', cls: 'bg-indigo-100 text-indigo-800 border-indigo-200' },
  COMP_OFF: { code: 'CO', cls: 'bg-cyan-100 text-cyan-800 border-cyan-200' },
  UNASSIGNED: { code: 'UA', cls: 'bg-rose-100 text-rose-700 border-rose-200' },
};

export default function MonthlyRosterPage() {
  const { isOpsManager, isPodLead, user } = useAuth();
  const { addToast } = useToast();

  const [rosters, setRosters] = useState([]);
  const [selectedRosterId, setSelectedRosterId] = useState(null);
  const [rosterDetail, setRosterDetail] = useState(null);
  const [loading, setLoading] = useState(true);

  const [activeView, setActiveView] = useState('company');
  const [displayMode, setDisplayMode] = useState('matrix'); // matrix | table
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [dateFilter, setDateFilter] = useState('');
  const [selectedEmpId, setSelectedEmpId] = useState('');

  // Metadata lists
  const [employees, setEmployees] = useState([]);
  const [brands, setBrands] = useState([]);
  const [processes, setProcesses] = useState([]);
  const [pods, setPods] = useState([]);

  // Modals
  const [genModal, setGenModal] = useState(false);
  const [genForm, setGenForm] = useState({
    month: 12,
    year: 2026,
    plan_strategy: 'BALANCED',
    pod_id: '',
    brand_ids: [],
    name: '',
  });
  const [genPreview, setGenPreview] = useState(null);

  const [compareModal, setCompareModal] = useState(false);
  const [compareResult, setCompareResult] = useState(null);

  const [editModal, setEditModal] = useState(false);
  const [editForm, setEditForm] = useState({
    roster_date: '2026-12-10',
    employee_id: '',
    status: 'WORKING',
    brand_id: '',
    process_id: '',
    notes: '',
  });
  const [editPreview, setEditPreview] = useState(null);

  const [regenModal, setRegenModal] = useState(false);
  const [regenForm, setRegenForm] = useState({
    start_date: '2026-12-10',
    end_date: '2026-12-12',
    employee_id: '',
    brand_id: '',
    reason: 'Availability or rule update',
  });

  const [historyModal, setHistoryModal] = useState(false);
  const [historyRows, setHistoryRows] = useState([]);

  const [reviewModal, setReviewModal] = useState(false);
  const [reviewForm, setReviewForm] = useState({ pod_id: '', decision: 'APPROVED', feedback: '' });

  const loadMeta = async () => {
    const [rRes, eRes, bRes, pRes, podRes] = await Promise.all([
      api.get('/rosters'),
      api.get('/employees', { params: { page_size: 200 } }),
      api.get('/brands'),
      api.get('/processes'),
      api.get('/pods'),
    ]);
    const rList = rRes.data || [];
    setRosters(rList);
    setEmployees(eRes.data.items || []);
    setBrands(bRes.data || []);
    setProcesses(pRes.data || []);
    setPods(podRes.data || []);
    if (rList.length > 0 && !selectedRosterId) {
      setSelectedRosterId(rList[0].id);
    }
    if ((eRes.data.items || []).length > 0 && !selectedEmpId) {
      setSelectedEmpId(String(eRes.data.items[0].id));
    }
  };

  const loadDetail = async (id) => {
    if (!id) {
      setRosterDetail(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const res = await api.get(`/rosters/${id}`);
      setRosterDetail(res.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMeta();
  }, []);

  useEffect(() => {
    if (selectedRosterId) loadDetail(selectedRosterId);
  }, [selectedRosterId]);

  const handleGenerate = async (e, saveDraft = true) => {
    if (e) e.preventDefault();
    try {
      const res = await api.post('/rosters/generate', {
        month: Number(genForm.month),
        year: Number(genForm.year),
        plan_strategy: genForm.plan_strategy,
        pod_id: genForm.pod_id ? Number(genForm.pod_id) : null,
        brand_ids: genForm.brand_ids?.length ? genForm.brand_ids : null,
        name: genForm.name || null,
        save_draft: saveDraft,
      });
      if (!saveDraft) {
        setGenPreview(res.data.preview);
        return;
      }
      addToast('Monthly roster generated successfully');
      setGenModal(false);
      setGenPreview(null);
      await loadMeta();
      setSelectedRosterId(res.data.roster.id);
    } catch (err) {
      addToast(err.response?.data?.detail || 'Generation failed', 'error');
    }
  };

  const handleComparePlans = async () => {
    try {
      const res = await api.post('/rosters/compare-plans', {
        month: Number(genForm.month),
        year: Number(genForm.year),
      });
      setCompareResult(res.data);
      setCompareModal(true);
    } catch (err) {
      addToast(err.response?.data?.detail || 'Comparison failed', 'error');
    }
  };

  const handlePreviewOrSaveEdit = async (confirmSave) => {
    if (!selectedRosterId) return;
    try {
      const res = await api.post(`/rosters/${selectedRosterId}/manual-edit`, {
        roster_date: editForm.roster_date,
        employee_id: Number(editForm.employee_id),
        status: editForm.status,
        brand_id: editForm.status === 'WORKING' && editForm.brand_id ? Number(editForm.brand_id) : null,
        process_id: editForm.status === 'WORKING' && editForm.process_id ? Number(editForm.process_id) : null,
        notes: editForm.notes,
        confirm_save: confirmSave,
      });
      if (!confirmSave) {
        setEditPreview(res.data);
      } else {
        addToast('Manual roster edit saved and revalidated');
        setEditModal(false);
        setEditPreview(null);
        loadDetail(selectedRosterId);
      }
    } catch (err) {
      addToast(err.response?.data?.detail || 'Manual edit validation failed', 'error');
    }
  };

  const handlePartialRegen = async (e) => {
    e.preventDefault();
    try {
      const res = await api.post(`/rosters/${selectedRosterId}/partial-regenerate`, {
        start_date: regenForm.start_date,
        end_date: regenForm.end_date,
        employee_ids: regenForm.employee_id ? [Number(regenForm.employee_id)] : null,
        brand_ids: regenForm.brand_id ? [Number(regenForm.brand_id)] : null,
        reason: regenForm.reason,
      });
      addToast(
        `Regenerated ${res.data.entries_replaced} entries while preserving ${res.data.entries_preserved} unaffected entries.`
      );
      setRegenModal(false);
      loadDetail(selectedRosterId);
    } catch (err) {
      addToast(err.response?.data?.detail || 'Partial regeneration failed', 'error');
    }
  };

  const handleRevalidate = async () => {
    try {
      const res = await api.post(`/rosters/${selectedRosterId}/revalidate`);
      addToast(`Revalidated: ${res.data.coverage_percentage}% coverage, ${res.data.mandatory_conflicts_count} mandatory conflicts`);
      loadDetail(selectedRosterId);
    } catch (err) {
      addToast('Revalidation failed', 'error');
    }
  };

  const openHistory = async () => {
    const res = await api.get(`/rosters/${selectedRosterId}/history`);
    setHistoryRows(res.data || []);
    setHistoryModal(true);
  };

  const handleWorkflowAction = async (action) => {
    try {
      if (action === 'submit') {
        await api.post(`/rosters/${selectedRosterId}/submit-review`);
        addToast('Roster submitted for Pod Lead review');
      } else if (action === 'approve') {
        await api.post(`/rosters/${selectedRosterId}/approve`);
        addToast('Roster approved');
      } else if (action === 'publish') {
        await api.post(`/rosters/${selectedRosterId}/publish?force=true`);
        addToast('Roster published to operations');
      }
      loadDetail(selectedRosterId);
      loadMeta();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Workflow action failed', 'error');
    }
  };

  const handleSubmitPodReview = async (e) => {
    e.preventDefault();
    try {
      await api.post(`/approvals/rosters/${selectedRosterId}/review`, {
        pod_id: reviewForm.pod_id ? Number(reviewForm.pod_id) : null,
        decision: reviewForm.decision,
        feedback: reviewForm.feedback,
      });
      addToast('Pod review submitted');
      setReviewModal(false);
      loadDetail(selectedRosterId);
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to submit review', 'error');
    }
  };

  // Filtered assignments
  const filteredAssignments = useMemo(() => {
    if (!rosterDetail?.assignments) return [];
    const term = searchTerm.trim().toLowerCase();
    return rosterDetail.assignments.filter((a) => {
      if (statusFilter && a.status !== statusFilter) return false;
      if (dateFilter && a.roster_date !== dateFilter) return false;
      if (term) {
        const hay = `${a.employee_name} ${a.employee_code} ${a.brand_name || ''} ${a.process_code || ''} ${a.pod_name || ''}`.toLowerCase();
        if (!hay.includes(term)) return false;
      }
      return true;
    });
  }, [rosterDetail, searchTerm, statusFilter, dateFilter]);

  const monthDates = useMemo(() => {
    if (!rosterDetail?.assignments) return [];
    return [...new Set(rosterDetail.assignments.map((a) => a.roster_date))].sort();
  }, [rosterDetail]);

  // Matrix grouping by employee
  const employeeMatrix = useMemo(() => {
    const map = new Map();
    for (const a of filteredAssignments) {
      if (!map.has(a.employee_id)) {
        map.set(a.employee_id, {
          employee_id: a.employee_id,
          employee_code: a.employee_code,
          employee_name: a.employee_name,
          pod_name: a.pod_name || 'Unassigned',
          byDate: new Map(),
        });
      }
      const empRow = map.get(a.employee_id);
      if (!empRow.byDate.has(a.roster_date)) empRow.byDate.set(a.roster_date, []);
      empRow.byDate.get(a.roster_date).push(a);
    }
    return [...map.values()];
  }, [filteredAssignments]);

  // Pod-wise grouping
  const podGroups = useMemo(() => {
    const groups = new Map();
    for (const row of employeeMatrix) {
      if (!groups.has(row.pod_name)) groups.set(row.pod_name, []);
      groups.get(row.pod_name).push(row);
    }
    return [...groups.entries()];
  }, [employeeMatrix]);

  // Brand-wise grouping
  const brandGroups = useMemo(() => {
    const groups = new Map();
    for (const a of filteredAssignments) {
      if (!a.brand_name) continue;
      if (!groups.has(a.brand_name)) groups.set(a.brand_name, []);
      groups.get(a.brand_name).push(a);
    }
    return [...groups.entries()];
  }, [filteredAssignments]);

  // Process-wise grouping
  const processGroups = useMemo(() => {
    const groups = new Map();
    for (const a of filteredAssignments) {
      if (!a.process_code) continue;
      const key = `${a.process_code} — ${a.process_name}`;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(a);
    }
    return [...groups.entries()];
  }, [filteredAssignments]);

  const openCellEdit = (empId, d) => {
    if (!isOpsManager) return;
    setEditForm({
      roster_date: d,
      employee_id: String(empId),
      status: 'WORKING',
      brand_id: String(brands[0]?.id || ''),
      process_id: String(processes[0]?.id || ''),
      notes: '',
    });
    setEditPreview(null);
    setEditModal(true);
  };

  return (
    <div className="space-y-4">
      {/* Top Toolbar */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={selectedRosterId || ''}
              onChange={(e) => setSelectedRosterId(Number(e.target.value))}
              aria-label="Select roster"
              className="px-3 py-2 rounded-lg border border-slate-300 text-sm font-semibold bg-white"
            >
              {rosters.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name} ({r.coverage_percentage}%)
                </option>
              ))}
            </select>
            {rosterDetail && <Badge value={rosterDetail.status} />}
            {rosterDetail && (
              <span className="text-xs text-slate-600">
                Slots: <strong>{rosterDetail.filled_slots}/{rosterDetail.total_required_slots}</strong> •
                Mandatory Conflicts: <strong className="text-red-600">{rosterDetail.mandatory_conflicts_count}</strong> •
                Pref Alerts: <strong className="text-amber-600">{rosterDetail.preference_violations_count}</strong>
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleComparePlans}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700"
            >
              <GitCompare className="w-3.5 h-3.5" /> Compare Plans
            </button>
            {isOpsManager && (
              <button
                type="button"
                onClick={() => setGenModal(true)}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold"
              >
                <Play className="w-3.5 h-3.5" /> Generate Roster
              </button>
            )}
          </div>
        </div>

        {/* Action & Workflow Bar */}
        {rosterDetail && (
          <div className="pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              {isOpsManager && (
                <>
                  <button
                    type="button"
                    onClick={() => {
                      setEditForm({
                        roster_date: monthDates[0] || '2026-12-01',
                        employee_id: String(employees[0]?.id || ''),
                        status: 'WORKING',
                        brand_id: String(brands[0]?.id || ''),
                        process_id: String(processes[0]?.id || ''),
                        notes: '',
                      });
                      setEditPreview(null);
                      setEditModal(true);
                    }}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 text-xs font-medium"
                  >
                    <Edit3 className="w-3.5 h-3.5" /> Manual Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => setRegenModal(true)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 text-xs font-medium"
                  >
                    <RefreshCw className="w-3.5 h-3.5" /> Partial Regenerate
                  </button>
                </>
              )}
              <button
                type="button"
                onClick={handleRevalidate}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 text-xs font-medium"
              >
                <ShieldCheck className="w-3.5 h-3.5 text-blue-600" /> Revalidate
              </button>
              <button
                type="button"
                onClick={openHistory}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 text-xs font-medium"
              >
                <History className="w-3.5 h-3.5" /> History
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {(isPodLead || isOpsManager) && (
                <button
                  type="button"
                  onClick={() => {
                    setReviewForm({ pod_id: String(pods[0]?.id || ''), decision: 'APPROVED', feedback: '' });
                    setReviewModal(true);
                  }}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-700 text-xs font-semibold"
                >
                  Pod Review
                </button>
              )}
              {isOpsManager && (
                <>
                  <button
                    type="button"
                    onClick={() => handleWorkflowAction('submit')}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-amber-200 bg-amber-50 text-amber-800 text-xs font-semibold"
                  >
                    <Send className="w-3.5 h-3.5" /> Submit Review
                  </button>
                  <button
                    type="button"
                    onClick={() => handleWorkflowAction('approve')}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-emerald-200 bg-emerald-50 text-emerald-700 text-xs font-semibold"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => handleWorkflowAction('publish')}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold"
                  >
                    <UploadCloud className="w-3.5 h-3.5" /> Publish
                  </button>
                </>
              )}
            </div>
          </div>
        )}
      </div>

      {/* 5 Views Switcher & Filters */}
      <div className="rounded-xl border border-slate-200 bg-white p-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Roster Views">
          {VIEWS.map((v) => (
            <button
              key={v.id}
              type="button"
              role="tab"
              aria-selected={activeView === v.id}
              onClick={() => setActiveView(v.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                activeView === v.id
                  ? 'bg-blue-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              {v.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="search"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Filter name, brand, process..."
            className="px-3 py-1.5 rounded-lg border border-slate-200 text-xs w-44"
          />
          <input
            type="date"
            value={dateFilter}
            onChange={(e) => setDateFilter(e.target.value)}
            className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs bg-white"
          >
            <option value="">All Statuses</option>
            <option value="WORKING">Working</option>
            <option value="WEEKLY_OFF">Weekly Off</option>
            <option value="LEAVE">Leave</option>
            <option value="COMP_OFF">Comp Off</option>
            <option value="HOLIDAY">Holiday</option>
            <option value="UNASSIGNED">Unassigned</option>
          </select>
          <div className="inline-flex rounded-lg border border-slate-200 overflow-hidden">
            <button
              type="button"
              onClick={() => setDisplayMode('matrix')}
              className={`px-2.5 py-1.5 text-xs flex items-center gap-1 ${displayMode === 'matrix' ? 'bg-slate-900 text-white' : 'bg-white text-slate-600'}`}
            >
              <Calendar className="w-3.5 h-3.5" /> Matrix
            </button>
            <button
              type="button"
              onClick={() => setDisplayMode('table')}
              className={`px-2.5 py-1.5 text-xs flex items-center gap-1 ${displayMode === 'table' ? 'bg-slate-900 text-white' : 'bg-white text-slate-600'}`}
            >
              <Table2 className="w-3.5 h-3.5" /> Table
            </button>
          </div>
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-600 px-1">
        {Object.entries(STATUS_SHORT).map(([k, v]) => (
          <span key={k} className="inline-flex items-center gap-1.5">
            <span className={`px-1.5 py-0.5 rounded border font-semibold ${v.cls}`}>{v.code}</span>
            <span>{k.replace('_', ' ')}</span>
          </span>
        ))}
        {isOpsManager && <span className="text-slate-400 ml-auto">Tip: Click any cell in Matrix view to manually edit that date.</span>}
      </div>

      {/* Content Area */}
      {loading ? (
        <div className="h-72 rounded-xl bg-white border border-slate-200 animate-pulse" />
      ) : !rosterDetail ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No roster selected. Click <strong>Generate Roster</strong> to build a monthly schedule.
        </div>
      ) : displayMode === 'table' ? (
        <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto shadow-xs">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Employee</th>
                <th className="px-4 py-3">Pod</th>
                <th className="px-4 py-3">Brand</th>
                <th className="px-4 py-3">Process</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredAssignments.slice(0, 300).map((a) => (
                <tr key={a.id} className="hover:bg-slate-50">
                  <td className="px-4 py-2 font-mono">{a.roster_date}</td>
                  <td className="px-4 py-2 font-medium text-slate-900">{a.employee_name}</td>
                  <td className="px-4 py-2 text-slate-600">{a.pod_name || '-'}</td>
                  <td className="px-4 py-2">{a.brand_name || '-'}</td>
                  <td className="px-4 py-2 font-mono">{a.process_code || '-'}</td>
                  <td className="px-4 py-2"><Badge value={a.status} /></td>
                  <td className="px-4 py-2 text-slate-500">{a.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : activeView === 'company' ? (
        <MatrixTable rows={employeeMatrix} dates={monthDates} onCellClick={openCellEdit} />
      ) : activeView === 'pod' ? (
        <div className="space-y-4">
          {podGroups.map(([podName, rows]) => {
            const podObj = pods.find((p) => p.name === podName);
            return (
              <div key={podName} className="space-y-2">
                <div className="flex items-center justify-between px-1">
                  <h3 className="text-sm font-semibold text-slate-900">
                    {podName} ({rows.length} employees)
                    {podObj?.pod_lead_name && (
                      <span className="ml-2 text-xs font-normal text-slate-500">
                        • Pod Lead: <strong className="text-slate-700">{podObj.pod_lead_name}</strong>
                      </span>
                    )}
                  </h3>
                </div>
                <MatrixTable rows={rows} dates={monthDates} onCellClick={openCellEdit} />
              </div>
            );
          })}
        </div>
      ) : activeView === 'brand' ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {brandGroups.map(([brandName, items]) => {
            const uniqueStaff = new Set(items.map((x) => x.employee_name));
            const uniqueProcs = new Set(items.map((x) => x.process_code));
            return (
              <div key={brandName} className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                <div className="flex items-center justify-between mb-2">
                  <h3 className="text-sm font-semibold text-slate-900">{brandName}</h3>
                  <span className="text-xs text-slate-500">{uniqueStaff.size} staff • {[...uniqueProcs].join(', ')}</span>
                </div>
                <div className="max-h-56 overflow-y-auto divide-y divide-slate-100 text-xs">
                  {items.slice(0, 45).map((a) => (
                    <div key={a.id} className="py-1.5 flex items-center justify-between">
                      <span className="font-mono text-slate-500">{a.roster_date}</span>
                      <span className="font-medium text-slate-800">{a.employee_name}</span>
                      <span className="font-mono text-blue-700">{a.process_code}</span>
                      <Badge value={a.status} />
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      ) : activeView === 'process' ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {processGroups.map(([procLabel, items]) => (
            <div key={procLabel} className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <div className="flex items-center justify-between mb-2">
                <h3 className="text-sm font-semibold text-slate-900">{procLabel}</h3>
                <span className="text-xs text-slate-500">{items.length} scheduled shifts</span>
              </div>
              <div className="max-h-56 overflow-y-auto divide-y divide-slate-100 text-xs">
                {items.slice(0, 45).map((a) => (
                  <div key={a.id} className="py-1.5 flex items-center justify-between">
                    <span className="font-mono text-slate-500">{a.roster_date}</span>
                    <span className="font-medium text-slate-800">{a.employee_name}</span>
                    <span className="text-slate-600">{a.brand_name}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      ) : (
        /* Employee-wise Monthly Calendar View */
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-sm font-semibold text-slate-900">Employee Monthly Calendar</h3>
            <select
              value={selectedEmpId}
              onChange={(e) => setSelectedEmpId(e.target.value)}
              className="px-3 py-1.5 rounded-lg border border-slate-300 text-sm bg-white"
            >
              {employees.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.employee_code} — {e.full_name} ({e.pod_name})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2">
            {monthDates.map((d) => {
              const entries = rosterDetail.assignments.filter(
                (a) => String(a.employee_id) === String(selectedEmpId) && a.roster_date === d
              );
              const primaryStatus = entries[0]?.status || 'UNASSIGNED';
              const meta = STATUS_SHORT[primaryStatus] || STATUS_SHORT.UNASSIGNED;
              return (
                <button
                  key={d}
                  type="button"
                  onClick={() => openCellEdit(selectedEmpId, d)}
                  className={`text-left p-2.5 rounded-lg border transition-all hover:shadow-sm ${meta.cls}`}
                >
                  <div className="flex items-center justify-between text-[11px] font-semibold">
                    <span>{d.slice(8)} ({new Date(d + 'T00:00:00').toLocaleDateString('en-US', { weekday: 'short' })})</span>
                    <span>{meta.code}</span>
                  </div>
                  <div className="mt-1.5 space-y-0.5 text-[11px]">
                    {entries.length === 0 ? (
                      <span>No entry</span>
                    ) : (
                      entries.map((en) => (
                        <div key={en.id} className="truncate font-medium">
                          {en.brand_name ? `${en.brand_name.split(' ')[0]} (${en.process_code})` : en.notes || en.status}
                        </div>
                      ))
                    )}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Generate Roster Modal */}
      <Modal isOpen={genModal} onClose={() => setGenModal(false)} title="Generate Monthly Roster">
        <form onSubmit={handleGenerate} className="space-y-4 text-sm">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Roster Title (Optional)</label>
            <input
              value={genForm.name}
              onChange={(e) => setGenForm({ ...genForm, name: e.target.value })}
              placeholder="e.g. January 2027 Operations Roster"
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Month</label>
              <select
                value={genForm.month}
                onChange={(e) => setGenForm({ ...genForm, month: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                {Array.from({ length: 12 }).map((_, i) => (
                  <option key={i + 1} value={i + 1}>
                    {new Date(2026, i, 1).toLocaleString('en-US', { month: 'long' })}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Year</label>
              <input
                type="number"
                min={2025}
                max={2030}
                value={genForm.year}
                onChange={(e) => setGenForm({ ...genForm, year: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Scheduling Strategy</label>
            <select
              value={genForm.plan_strategy}
              onChange={(e) => setGenForm({ ...genForm, plan_strategy: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="BALANCED">Balanced Fairness (Equal Workload & Sunday Rotation)</option>
              <option value="PREFERENCE_FIRST">Preference-First (Primary Loyalty & Preferred Days)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Pod Scope (Optional)</label>
            <select
              value={genForm.pod_id}
              onChange={(e) => {
                setGenForm({ ...genForm, pod_id: e.target.value });
                setGenPreview(null);
              }}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="">Entire Company (All Pods)</option>
              {pods.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Applicable Brands (Optional — leave unchecked for all brands)
            </label>
            <div className="grid grid-cols-2 gap-1 max-h-28 overflow-y-auto p-2 border border-slate-200 rounded-lg text-xs">
              {brands.map((b) => (
                <label key={b.id} className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={genForm.brand_ids.includes(b.id)}
                    onChange={() => {
                      setGenForm((prev) => ({
                        ...prev,
                        brand_ids: prev.brand_ids.includes(b.id)
                          ? prev.brand_ids.filter((id) => id !== b.id)
                          : [...prev.brand_ids, b.id],
                      }));
                      setGenPreview(null);
                    }}
                  />
                  <span className="truncate">{b.name}</span>
                </label>
              ))}
            </div>
          </div>

          {genPreview && (
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1">
              <div className="font-semibold text-slate-900">
                Preview: {genPreview.coverage_percentage}% Coverage ({genPreview.filled_slots}/{genPreview.total_required_slots} slots)
              </div>
              <div className="text-slate-600">
                Mandatory Conflicts: <strong className="text-red-600">{genPreview.mandatory_conflicts_count}</strong> •
                Preference Alerts: <strong className="text-amber-600">{genPreview.preference_violations_count}</strong>
              </div>
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setGenModal(false)} className="px-4 py-2 rounded-lg border border-slate-300">Cancel</button>
            <button
              type="button"
              onClick={() => handleGenerate(null, false)}
              className="px-3.5 py-2 rounded-lg border border-blue-300 bg-blue-50 text-blue-700 font-semibold"
            >
              Preview Roster
            </button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Generate & Save Draft</button>
          </div>
        </form>
      </Modal>

      {/* Compare Plans Modal */}
      <Modal isOpen={compareModal} onClose={() => setCompareModal(false)} title="Compare Alternative Roster Plans" maxWidth="max-w-3xl">
        {compareResult && (
          <div className="space-y-4 text-sm">
            <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-xs text-blue-900">
              <strong>Recommendation:</strong> {compareResult.recommendation_reason}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {compareResult.plans.map((p) => (
                <div
                  key={p.plan_strategy}
                  className={`rounded-xl border p-4 ${
                    p.plan_strategy === compareResult.recommended_strategy
                      ? 'border-blue-400 bg-blue-50/30'
                      : 'border-slate-200 bg-white'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <h4 className="font-semibold text-slate-900">{p.label}</h4>
                    <Badge value={p.is_valid ? 'APPROVED' : 'CRITICAL'} label={p.is_valid ? 'Valid' : 'Has Gaps'} />
                  </div>
                  <dl className="space-y-1.5 text-xs">
                    <div className="flex justify-between"><dt className="text-slate-500">Coverage</dt><dd className="font-semibold">{p.coverage_percentage}%</dd></div>
                    <div className="flex justify-between"><dt className="text-slate-500">Unfilled Slots</dt><dd className="font-semibold text-red-600">{p.unfilled_slots}</dd></div>
                    <div className="flex justify-between"><dt className="text-slate-500">Mandatory Conflicts</dt><dd className="font-semibold text-red-600">{p.mandatory_conflicts_count}</dd></div>
                    <div className="flex justify-between"><dt className="text-slate-500">Preference Alerts</dt><dd className="font-semibold text-amber-600">{p.preference_violations_count}</dd></div>
                    <div className="flex justify-between"><dt className="text-slate-500">Workload Spread (Max-Min)</dt><dd className="font-semibold">{p.workload_spread} days</dd></div>
                    <div className="flex justify-between"><dt className="text-slate-500">Avg Work / Off Days</dt><dd className="font-semibold">{p.avg_work_days} / {p.avg_weekly_off_days}</dd></div>
                  </dl>
                </div>
              ))}
            </div>
          </div>
        )}
      </Modal>

      {/* Manual Edit Modal */}
      <Modal isOpen={editModal} onClose={() => setEditModal(false)} title="Manual Roster Edit & Impact Validation">
        <div className="space-y-3.5 text-sm">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Date</label>
              <input
                type="date"
                value={editForm.roster_date}
                onChange={(e) => {
                  setEditForm({ ...editForm, roster_date: e.target.value });
                  setEditPreview(null);
                }}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Employee</label>
              <select
                value={editForm.employee_id}
                onChange={(e) => {
                  setEditForm({ ...editForm, employee_id: e.target.value });
                  setEditPreview(null);
                }}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                {employees.map((e) => (
                  <option key={e.id} value={e.id}>{e.employee_code} — {e.full_name}</option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">New Status</label>
            <select
              value={editForm.status}
              onChange={(e) => {
                setEditForm({ ...editForm, status: e.target.value });
                setEditPreview(null);
              }}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="WORKING">Working</option>
              <option value="WEEKLY_OFF">Weekly Off</option>
              <option value="LEAVE">Leave</option>
              <option value="COMP_OFF">Comp Off</option>
              <option value="HOLIDAY">Holiday</option>
            </select>
          </div>
          {editForm.status === 'WORKING' && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Brand</label>
                <select
                  value={editForm.brand_id}
                  onChange={(e) => setEditForm({ ...editForm, brand_id: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
                >
                  {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Process</label>
                <select
                  value={editForm.process_id}
                  onChange={(e) => setEditForm({ ...editForm, process_id: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
                >
                  {processes.map((p) => <option key={p.id} value={p.id}>{p.process_code} — {p.name}</option>)}
                </select>
              </div>
            </div>
          )}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Change Reason / Notes</label>
            <input
              value={editForm.notes}
              onChange={(e) => setEditForm({ ...editForm, notes: e.target.value })}
              placeholder="e.g. Covering approved leave"
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>

          {editPreview && (
            <div className={`p-3 rounded-lg border text-xs ${editPreview.is_clean ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : 'bg-amber-50 border-amber-200 text-amber-900'}`}>
              <div className="font-semibold flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4" />
                {editPreview.is_clean ? 'Validation Passed — No immediate conflicts detected.' : `${editPreview.warnings.length} Impact Warning(s) Detected:`}
              </div>
              {editPreview.warnings.map((w, i) => (
                <p key={i} className="mt-1">• [{w.severity}] {w.message}</p>
              ))}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => handlePreviewOrSaveEdit(false)}
              className="px-3.5 py-2 rounded-lg border border-slate-300 text-slate-700 font-medium"
            >
              Validate Impact
            </button>
            <button
              type="button"
              onClick={() => handlePreviewOrSaveEdit(true)}
              className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold"
            >
              Confirm & Save Edit
            </button>
          </div>
        </div>
      </Modal>

      {/* Partial Regeneration Modal */}
      <Modal isOpen={regenModal} onClose={() => setRegenModal(false)} title="Partial Schedule Regeneration">
        <form onSubmit={handlePartialRegen} className="space-y-3.5 text-sm">
          <p className="text-xs text-slate-600">
            Regenerate only the selected dates/employees/brands while preserving all unaffected entries in the roster.
          </p>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Start Date</label>
              <input
                type="date"
                required
                value={regenForm.start_date}
                onChange={(e) => setRegenForm({ ...regenForm, start_date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">End Date</label>
              <input
                type="date"
                required
                value={regenForm.end_date}
                onChange={(e) => setRegenForm({ ...regenForm, end_date: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Employee (Optional)</label>
              <select
                value={regenForm.employee_id}
                onChange={(e) => setRegenForm({ ...regenForm, employee_id: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                <option value="">All Affected Employees</option>
                {employees.map((e) => <option key={e.id} value={e.id}>{e.employee_code} — {e.full_name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Brand (Optional)</label>
              <select
                value={regenForm.brand_id}
                onChange={(e) => setRegenForm({ ...regenForm, brand_id: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                <option value="">All Affected Brands</option>
                {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Reason</label>
            <input
              value={regenForm.reason}
              onChange={(e) => setRegenForm({ ...regenForm, reason: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setRegenModal(false)} className="px-4 py-2 rounded-lg border border-slate-300">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Regenerate Affected Slots</button>
          </div>
        </form>
      </Modal>

      {/* History Modal */}
      <Modal isOpen={historyModal} onClose={() => setHistoryModal(false)} title="Roster Change History" maxWidth="max-w-2xl">
        <div className="divide-y divide-slate-100 text-xs max-h-96 overflow-y-auto">
          {historyRows.length === 0 ? (
            <p className="text-slate-500 py-4">No history entries.</p>
          ) : (
            historyRows.map((h) => (
              <div key={h.id} className="py-2.5">
                <div className="flex items-center justify-between font-semibold text-slate-800">
                  <span>{h.action.replace(/_/g, ' ')}</span>
                  <span className="text-slate-400">{h.changed_by_name} • {new Date(h.created_at).toLocaleString()}</span>
                </div>
                <p className="text-slate-600 mt-0.5">{h.description}</p>
              </div>
            ))
          )}
        </div>
      </Modal>

      {/* Pod Review Modal */}
      <Modal isOpen={reviewModal} onClose={() => setReviewModal(false)} title="Submit Pod Lead Review">
        <form onSubmit={handleSubmitPodReview} className="space-y-3.5 text-sm">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Pod</label>
            <select
              value={reviewForm.pod_id}
              onChange={(e) => setReviewForm({ ...reviewForm, pod_id: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              {pods.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Decision</label>
            <select
              value={reviewForm.decision}
              onChange={(e) => setReviewForm({ ...reviewForm, decision: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="APPROVED">Approve Pod Roster</option>
              <option value="CHANGES_REQUESTED">Request Changes</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Feedback</label>
            <textarea
              rows={2}
              value={reviewForm.feedback}
              onChange={(e) => setReviewForm({ ...reviewForm, feedback: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setReviewModal(false)} className="px-4 py-2 rounded-lg border border-slate-300">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Submit Review</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

function MatrixTable({ rows, dates, onCellClick }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
      <div tabIndex={0} role="region" aria-label="Monthly roster matrix" className="overflow-x-auto">
        <table className="text-[11px] border-collapse">
          <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
            <tr>
              <th className="sticky left-0 z-10 bg-slate-50 px-3 py-2 text-left font-semibold min-w-44 border-r border-slate-200">
                Employee
              </th>
              {dates.map((d) => (
                <th key={d} className="px-1.5 py-2 text-center font-mono min-w-9 border-r border-slate-100">
                  {d.slice(8)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((emp) => (
              <tr key={emp.employee_id} className="hover:bg-slate-50/70">
                <th className="sticky left-0 z-10 bg-white px-3 py-2 text-left font-medium text-slate-900 border-r border-slate-200 whitespace-nowrap">
                  <div>{emp.employee_name}</div>
                  <div className="text-[10px] text-slate-400">{emp.employee_code} • {emp.pod_name}</div>
                </th>
                {dates.map((d) => {
                  const entries = emp.byDate.get(d) || [];
                  const primaryStatus = entries[0]?.status || 'UNASSIGNED';
                  const meta = STATUS_SHORT[primaryStatus] || STATUS_SHORT.UNASSIGNED;
                  const tooltip = entries
                    .map((e) => (e.brand_name ? `${e.brand_name} (${e.process_code})` : e.notes || e.status))
                    .join(' + ');
                  return (
                    <td key={d} className="p-1 text-center border-r border-slate-100">
                      <button
                        type="button"
                        onClick={() => onCellClick(emp.employee_id, d)}
                        title={`${d}: ${tooltip || primaryStatus}`}
                        className={`w-7 h-7 rounded border font-semibold inline-flex items-center justify-center transition-transform hover:scale-105 ${meta.cls}`}
                      >
                        {primaryStatus === 'WORKING' && entries.length > 1 ? `W${entries.length}` : meta.code}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
