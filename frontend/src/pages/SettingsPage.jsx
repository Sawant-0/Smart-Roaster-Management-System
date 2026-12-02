import React, { useEffect, useState } from 'react';
import { Plus, ShieldCheck } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Badge from '../components/Badge';
import Modal from '../components/Modal';

export default function SettingsPage() {
  const { user, isAdmin } = useAuth();
  const { addToast } = useToast();

  const [users, setUsers] = useState([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    email: '',
    full_name: '',
    password: '',
    role: 'OPERATIONS_MANAGER',
  });

  const loadUsers = async () => {
    if (!isAdmin) return;
    const res = await api.get('/auth/users');
    setUsers(res.data || []);
  };

  useEffect(() => {
    loadUsers();
  }, [isAdmin]);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    try {
      await api.post('/auth/users', form);
      addToast('User created');
      setModalOpen(false);
      loadUsers();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to create user', 'error');
    }
  };

  const toggleActive = async (u) => {
    await api.patch(`/auth/users/${u.id}`, { is_active: !u.is_active });
    addToast(`Updated ${u.full_name}`);
    loadUsers();
  };

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 mb-3">
          <ShieldCheck className="w-4 h-4 text-blue-600" /> Current Session & Role Access
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div><span className="text-slate-500">Signed in as:</span> <strong className="block text-sm text-slate-900">{user?.full_name}</strong></div>
          <div><span className="text-slate-500">Email:</span> <strong className="block text-sm text-slate-900">{user?.email}</strong></div>
          <div><span className="text-slate-500">Role:</span> <strong className="block text-sm text-blue-700">{user?.role}</strong></div>
        </div>
      </div>

      {isAdmin && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">User & Role Management (Admin Only)</h2>
              <p className="text-xs text-slate-500">Manage Admin, Operations Manager, and Pod Lead accounts.</p>
            </div>
            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold"
            >
              <Plus className="w-3.5 h-3.5" /> Add User
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-3 py-2.5">Name</th>
                  <th className="px-3 py-2.5">Email</th>
                  <th className="px-3 py-2.5">Role</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="px-3 py-2.5">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-3 py-2.5 font-medium text-slate-900">{u.full_name}</td>
                    <td className="px-3 py-2.5 text-slate-600">{u.email}</td>
                    <td className="px-3 py-2.5"><Badge value="PRIMARY" label={u.role} /></td>
                    <td className="px-3 py-2.5"><Badge value={u.is_active ? 'ACTIVE' : 'INACTIVE'} /></td>
                    <td className="px-3 py-2.5">
                      <button
                        type="button"
                        onClick={() => toggleActive(u)}
                        className="text-blue-600 hover:underline font-medium"
                      >
                        {u.is_active ? 'Disable' : 'Enable'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal isOpen={modalOpen} onClose={() => setModalOpen(false)} title="Create System User">
        <form onSubmit={handleCreateUser} className="space-y-3.5 text-sm">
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
            <label className="block text-xs font-semibold text-slate-700 mb-1">Password *</label>
            <input
              type="password"
              required
              minLength={6}
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Role</label>
            <select
              value={form.role}
              onChange={(e) => setForm({ ...form, role: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="ADMIN">Admin</option>
              <option value="OPERATIONS_MANAGER">Operations Manager</option>
              <option value="POD_LEAD">Pod Lead</option>
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-lg border border-slate-300">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold">Create User</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
