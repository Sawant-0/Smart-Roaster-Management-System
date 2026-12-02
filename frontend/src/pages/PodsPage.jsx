import React, { useEffect, useState } from 'react';
import { Edit2, Plus, UserPlus, Users } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';
import Modal from '../components/Modal';

export default function PodsPage() {
  const { isOpsManager } = useAuth();
  const { addToast } = useToast();

  const [pods, setPods] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [selectedPodDetail, setSelectedPodDetail] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({ pod_code: '', name: '', description: '', pod_lead_id: '', status: 'ACTIVE' });
  const [memberToAdd, setMemberToAdd] = useState('');

  const loadData = async () => {
    const [pRes, eRes] = await Promise.all([
      api.get('/pods'),
      api.get('/employees', { params: { page_size: 200 } }),
    ]);
    setPods(pRes.data || []);
    setEmployees(eRes.data.items || []);
  };

  useEffect(() => {
    loadData();
  }, []);

  const loadPodDetail = async (podId) => {
    const res = await api.get(`/pods/${podId}`);
    setSelectedPodDetail(res.data);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const payload = { ...form, pod_lead_id: form.pod_lead_id ? Number(form.pod_lead_id) : null };
    try {
      if (editing) {
        await api.put(`/pods/${editing.id}`, payload);
        addToast('Pod updated');
      } else {
        await api.post('/pods', payload);
        addToast('Pod created');
      }
      setModalOpen(false);
      loadData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to save pod', 'error');
    }
  };

  const addMember = async (podId) => {
    if (!memberToAdd) return;
    try {
      await api.post(`/pods/${podId}/members`, { employee_id: Number(memberToAdd) });
      addToast('Employee added to pod');
      setMemberToAdd('');
      loadData();
      loadPodDetail(podId);
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to add member', 'error');
    }
  };

  const removeMember = async (podId, empId) => {
    try {
      await api.delete(`/pods/${podId}/members/${empId}`);
      addToast('Member removed from pod');
      loadData();
      loadPodDetail(podId);
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to remove member', 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Organize employees into operational pods led by designated Pod Leads.
        </p>
        {isOpsManager && (
          <button
            type="button"
            onClick={() => {
              setEditing(null);
              setForm({ pod_code: '', name: '', description: '', pod_lead_id: '', status: 'ACTIVE' });
              setModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold"
          >
            <Plus className="w-4 h-4" /> Add Pod
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {pods.map((pod) => (
          <div key={pod.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-start justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-semibold text-blue-600">{pod.pod_code}</span>
                  <Badge value={pod.status} />
                </div>
                <h2 className="text-base font-semibold text-slate-900 mt-1">{pod.name}</h2>
                <p className="text-xs text-slate-500 mt-0.5">{pod.description}</p>
              </div>
              {isOpsManager && (
                <button
                  type="button"
                  onClick={() => {
                    setEditing(pod);
                    setForm({
                      pod_code: pod.pod_code,
                      name: pod.name,
                      description: pod.description || '',
                      pod_lead_id: pod.pod_lead_id || '',
                      status: pod.status,
                    });
                    setModalOpen(true);
                  }}
                  className="p-1.5 rounded-md text-slate-500 hover:text-blue-600 hover:bg-blue-50"
                >
                  <Edit2 className="w-4 h-4" />
                </button>
              )}
            </div>

            <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs">
              <div>
                <span className="text-slate-500">Pod Lead:</span>{' '}
                <strong className="text-slate-900">{pod.pod_lead_name || 'Unassigned'}</strong>
              </div>
              <button
                type="button"
                onClick={() => loadPodDetail(pod.id)}
                className="inline-flex items-center gap-1 text-blue-600 font-semibold hover:underline"
              >
                <Users className="w-3.5 h-3.5" /> {pod.member_count} Members
              </button>
            </div>
          </div>
        ))}
      </div>

      {selectedPodDetail && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                {selectedPodDetail.pod.name} — Roster & Members
              </h3>
              <p className="text-xs text-slate-500">
                Pod Lead: {selectedPodDetail.pod.pod_lead_name || 'Unassigned'}
              </p>
            </div>
            {isOpsManager && (
              <div className="flex items-center gap-2">
                <select
                  value={memberToAdd}
                  onChange={(e) => setMemberToAdd(e.target.value)}
                  className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs bg-white"
                >
                  <option value="">Select employee to add...</option>
                  {employees
                    .filter((e) => e.pod_id !== selectedPodDetail.pod.id)
                    .map((e) => (
                      <option key={e.id} value={e.id}>
                        {e.employee_code} — {e.full_name}
                      </option>
                    ))}
                </select>
                <button
                  type="button"
                  onClick={() => addMember(selectedPodDetail.pod.id)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold"
                >
                  <UserPlus className="w-3.5 h-3.5" /> Add
                </button>
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
            {selectedPodDetail.members.map((m) => (
              <div key={m.id} className="p-3 rounded-lg border border-slate-200 bg-slate-50 flex items-center justify-between">
                <div>
                  <div className="font-semibold text-slate-900">{m.full_name}</div>
                  <div className="text-slate-500">{m.employee_code} • {m.designation} • Off: {m.weekly_off_day}</div>
                </div>
                {isOpsManager && (
                  <button
                    type="button"
                    onClick={() => removeMember(selectedPodDetail.pod.id, m.id)}
                    className="text-red-600 hover:underline text-[11px]"
                  >
                    Remove
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <Modal isOpen={modalOpen} onClose={() => setModalOpen(false)} title={editing ? 'Edit Pod' : 'Create Pod'}>
        <form onSubmit={handleSubmit} className="space-y-3.5 text-sm">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Pod Code *</label>
              <input
                required
                disabled={!!editing}
                value={form.pod_code}
                onChange={(e) => setForm({ ...form, pod_code: e.target.value })}
                placeholder="POD-ECHO"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 disabled:bg-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Pod Name *</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Pod Lead</label>
            <select
              value={form.pod_lead_id}
              onChange={(e) => setForm({ ...form, pod_lead_id: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="">Unassigned</option>
              {employees.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.employee_code} — {e.full_name} ({e.designation})
                </option>
              ))}
            </select>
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
              {editing ? 'Save Pod' : 'Create Pod'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
