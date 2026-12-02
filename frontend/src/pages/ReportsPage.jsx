import React, { useEffect, useState } from 'react';
import { Download, FileSpreadsheet, FileText } from 'lucide-react';
import api from '../services/api';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';

export default function ReportsPage() {
  const { addToast } = useToast();
  const [rosters, setRosters] = useState([]);
  const [selectedRosterId, setSelectedRosterId] = useState('');

  useEffect(() => {
    api.get('/rosters').then((res) => {
      const list = res.data || [];
      setRosters(list);
      if (list.length > 0) setSelectedRosterId(String(list[0].id));
    });
  }, []);

  const downloadFile = async (endpoint, fallbackName) => {
    try {
      const res = await api.get(endpoint, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', fallbackName);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      addToast(`Downloaded ${fallbackName}`);
    } catch {
      addToast('Export failed', 'error');
    }
  };

  const activeRoster = rosters.find((r) => String(r.id) === String(selectedRosterId));

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Export Rosters & Conflict Reports</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Download production CSV or multi-sheet Excel (.xlsx) reports for stakeholders and payroll audits.
            </p>
          </div>
          <select
            value={selectedRosterId}
            onChange={(e) => setSelectedRosterId(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            {rosters.map((r) => (
              <option key={r.id} value={r.id}>{r.name}</option>
            ))}
          </select>
        </div>

        {activeRoster && (
          <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 flex flex-wrap items-center gap-4 text-xs">
            <Badge value={activeRoster.status} />
            <span>Coverage: <strong>{activeRoster.coverage_percentage}%</strong></span>
            <span>Filled Slots: <strong>{activeRoster.filled_slots} / {activeRoster.total_required_slots}</strong></span>
            <span>Mandatory Conflicts: <strong className="text-red-600">{activeRoster.mandatory_conflicts_count}</strong></span>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
          <button
            type="button"
            disabled={!selectedRosterId}
            onClick={() => downloadFile(`/reports/rosters/${selectedRosterId}/csv`, `monthly_roster_${selectedRosterId}.csv`)}
            className="p-4 rounded-xl border border-slate-200 hover:border-blue-300 hover:bg-blue-50/30 text-left transition-all"
          >
            <FileText className="w-5 h-5 text-blue-600 mb-2" />
            <div className="text-sm font-semibold text-slate-900">Monthly Roster (CSV)</div>
            <p className="text-xs text-slate-500 mt-1">Employee-by-date schedule with brands, processes, and statuses.</p>
            <div className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-blue-600">
              <Download className="w-3.5 h-3.5" /> Export CSV
            </div>
          </button>

          <button
            type="button"
            disabled={!selectedRosterId}
            onClick={() => downloadFile(`/reports/rosters/${selectedRosterId}/excel`, `smart_roster_${selectedRosterId}.xlsx`)}
            className="p-4 rounded-xl border border-slate-200 hover:border-emerald-300 hover:bg-emerald-50/30 text-left transition-all"
          >
            <FileSpreadsheet className="w-5 h-5 text-emerald-600 mb-2" />
            <div className="text-sm font-semibold text-slate-900">Full Operations Workbook (.xlsx)</div>
            <p className="text-xs text-slate-500 mt-1">Multi-sheet Excel export with Summary, Schedule, and Conflicts tabs.</p>
            <div className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-emerald-600">
              <Download className="w-3.5 h-3.5" /> Export Excel
            </div>
          </button>

          <button
            type="button"
            disabled={!selectedRosterId}
            onClick={() => downloadFile(`/reports/rosters/${selectedRosterId}/conflicts-csv`, `conflicts_report_${selectedRosterId}.csv`)}
            className="p-4 rounded-xl border border-slate-200 hover:border-red-300 hover:bg-red-50/30 text-left transition-all"
          >
            <FileText className="w-5 h-5 text-red-600 mb-2" />
            <div className="text-sm font-semibold text-slate-900">Conflict & Gap Report (CSV)</div>
            <p className="text-xs text-slate-500 mt-1">All detected constraint violations, explanations, and suggested replacements.</p>
            <div className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-red-600">
              <Download className="w-3.5 h-3.5" /> Export Conflicts
            </div>
          </button>
        </div>
      </div>
    </div>
  );
}
