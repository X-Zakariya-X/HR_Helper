import React, { useEffect, useState } from 'react';
import { Activity, Bot, Plug, Shield, Users } from 'lucide-react';
import { apiFetch } from '../api';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';

export default function AdminDashboard() {
  const [activeTab, setActiveTab] = useState('users');
  const [users, setUsers] = useState([]);
  const [integrations, setIntegrations] = useState(null);
  const [aiSettings, setAiSettings] = useState(null);
  const [auditLogs, setAuditLogs] = useState({ audit_logs: [], mcp_logs: [] });
  const [activity, setActivity] = useState(null);

  const [newUser, setNewUser] = useState({
    name: '',
    email: '',
    password: '',
    role: 'hr',
    department: 'Human Resources',
  });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadAll = async () => {
    try {
      const [u, integ, ai, logs, act] = await Promise.all([
        apiFetch('/admin/users'),
        apiFetch('/admin/integrations'),
        apiFetch('/admin/ai-settings'),
        apiFetch('/admin/audit-logs'),
        apiFetch('/admin/activity'),
      ]);
      setUsers(u.users || []);
      setIntegrations(integ);
      setAiSettings(ai.settings);
      setAuditLogs(logs);
      setActivity(act);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setError('');
    setNotice('');
    try {
      await apiFetch('/admin/users', {
        method: 'POST',
        body: JSON.stringify(newUser),
      });
      setNewUser({ name: '', email: '', password: '', role: 'hr', department: 'Human Resources' });
      setNotice('User account created.');
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleUpdateUser = async (userId, updates) => {
    setError('');
    try {
      await apiFetch(`/admin/users/${userId}`, {
        method: 'PATCH',
        body: JSON.stringify(updates),
      });
      setNotice('User updated.');
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDeleteUser = async (userId, email) => {
    if (!window.confirm(`Permanently delete user ${email}?`)) return;
    setError('');
    try {
      await apiFetch(`/admin/users/${userId}`, { method: 'DELETE' });
      setNotice(`Deleted user ${email}.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSaveIntegrations = async (updates) => {
    setError('');
    try {
      const res = await apiFetch('/admin/integrations', {
        method: 'PUT',
        body: JSON.stringify(updates),
      });
      setIntegrations((prev) => ({ ...prev, config: res.config }));
      setNotice('Integration settings saved.');
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSaveAI = async (updates) => {
    setError('');
    try {
      const res = await apiFetch('/admin/ai-settings', {
        method: 'PUT',
        body: JSON.stringify(updates),
      });
      setAiSettings(res.settings);
      setNotice('AI automation settings updated.');
    } catch (err) {
      setError(err.message);
    }
  };

  const navItems = [
    { id: 'users', label: 'Users & Roles', icon: Users },
    { id: 'integrations', label: 'MCP & Integrations', icon: Plug },
    { id: 'ai', label: 'AI Automation', icon: Bot },
    { id: 'activity', label: 'System Activity', icon: Activity },
    { id: 'audit', label: 'Audit Logs', icon: Shield },
  ];

  return (
    <Layout
      title="Admin Control Center"
      subtitle="System-wide RBAC, MCP connections, AI automation, and audit trail"
      navItems={navItems}
      activeTab={activeTab}
      onTabChange={setActiveTab}
    >
      {error && (
        <div className="mb-4 p-3 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded">
          {error}
        </div>
      )}
      {notice && (
        <div className="mb-4 p-3 text-sm text-emerald-700 bg-emerald-50 border border-emerald-200 rounded">
          {notice}
        </div>
      )}

      {activeTab === 'users' && (
        <div className="space-y-6">
          <form onSubmit={handleCreateUser} className="bg-white border border-slate-200 rounded-lg p-5">
            <h2 className="text-sm font-semibold text-slate-900 mb-3">Create User Account</h2>
            <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
              <input
                type="text"
                required
                placeholder="Full Name"
                value={newUser.name}
                onChange={(e) => setNewUser({ ...newUser, name: e.target.value })}
                className="px-3 py-1.5 text-sm border border-slate-300 rounded"
              />
              <input
                type="email"
                required
                placeholder="Email"
                value={newUser.email}
                onChange={(e) => setNewUser({ ...newUser, email: e.target.value })}
                className="px-3 py-1.5 text-sm border border-slate-300 rounded"
              />
              <input
                type="password"
                required
                placeholder="Password"
                value={newUser.password}
                onChange={(e) => setNewUser({ ...newUser, password: e.target.value })}
                className="px-3 py-1.5 text-sm border border-slate-300 rounded"
              />
              <select
                value={newUser.role}
                onChange={(e) => setNewUser({ ...newUser, role: e.target.value })}
                className="px-3 py-1.5 text-sm border border-slate-300 rounded"
              >
                <option value="employee">Employee</option>
                <option value="hr">Operations (HR)</option>
                <option value="admin">Admin</option>
              </select>
              <button
                type="submit"
                className="px-4 py-1.5 text-sm font-medium bg-slate-900 text-white rounded hover:bg-slate-800"
              >
                Create User
              </button>
            </div>
          </form>

          <div className="bg-white border border-slate-200 rounded-lg overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Department</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Manage</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{u.name}</div>
                      <div className="text-xs text-slate-500">{u.email}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{u.department}</td>
                    <td className="px-4 py-3">
                      <select
                        value={u.role}
                        onChange={(e) => handleUpdateUser(u.id, { role: e.target.value })}
                        className="px-2 py-1 text-xs border border-slate-300 rounded"
                      >
                        <option value="employee">employee</option>
                        <option value="hr">hr</option>
                        <option value="admin">admin</option>
                      </select>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={u.is_active ? 'Verified' : 'Rejected'} />
                    </td>
                    <td className="px-4 py-3 text-right space-x-2">
                      <button
                        onClick={() => handleUpdateUser(u.id, { is_active: !u.is_active })}
                        className="px-2.5 py-1 text-xs border border-slate-300 rounded hover:bg-slate-50"
                      >
                        {u.is_active ? 'Disable' : 'Enable'}
                      </button>
                      <button
                        onClick={() => handleDeleteUser(u.id, u.email)}
                        className="px-2.5 py-1 text-xs border border-rose-200 text-rose-700 rounded hover:bg-rose-50"
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {activeTab === 'integrations' && integrations && (
        <div className="space-y-4">
          <div className="bg-white border border-slate-200 rounded-lg p-5 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Demo Mode</h2>
              <p className="text-xs text-slate-500">
                When enabled, MCP servers simulate external Gmail/Sheets/Calendar/Provisioning calls safely without live credentials.
              </p>
            </div>
            <button
              onClick={() => handleSaveIntegrations({ demo_mode: !integrations.config.demo_mode })}
              className={`px-3 py-1.5 text-xs font-medium rounded ${
                integrations.config.demo_mode ? 'bg-sky-600 text-white' : 'bg-slate-200 text-slate-800'
              }`}
            >
              {integrations.config.demo_mode ? 'Demo Mode: ON' : 'Demo Mode: OFF'}
            </button>
          </div>

          <div className="bg-white border border-slate-200 rounded-lg divide-y divide-slate-200">
            {integrations.mcp_servers.map((srv) => {
              const key = `${srv.key}_enabled`;
              return (
                <div key={srv.key} className="p-4 flex items-center justify-between">
                  <div>
                    <div className="text-sm font-medium text-slate-900">{srv.name}</div>
                    <div className="text-xs text-slate-500">Transport: {srv.transport}</div>
                  </div>
                  <button
                    onClick={() => handleSaveIntegrations({ [key]: !srv.enabled })}
                    className={`px-3 py-1 text-xs font-medium rounded ${
                      srv.enabled ? 'bg-emerald-600 text-white' : 'bg-slate-200 text-slate-700'
                    }`}
                  >
                    {srv.enabled ? 'Enabled' : 'Disabled'}
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {activeTab === 'ai' && aiSettings && (
        <div className="bg-white border border-slate-200 rounded-lg divide-y divide-slate-200">
          {[
            { key: 'auto_generate_checklist', label: 'Auto-generate role-specific onboarding checklist' },
            { key: 'auto_verify_documents', label: 'AI-assisted document extraction & verification' },
            { key: 'auto_schedule_induction', label: 'Auto-schedule induction when documents are verified' },
            { key: 'auto_send_reminders', label: 'Enable automated pending task reminders' },
            { key: 'require_hr_approval_for_provisioning', label: 'Require human HR approval for account provisioning' },
          ].map((item) => (
            <div key={item.key} className="p-4 flex items-center justify-between">
              <span className="text-sm text-slate-900">{item.label}</span>
              <button
                onClick={() => handleSaveAI({ [item.key]: !aiSettings[item.key] })}
                className={`px-3 py-1 text-xs font-medium rounded ${
                  aiSettings[item.key] ? 'bg-slate-900 text-white' : 'bg-slate-200 text-slate-700'
                }`}
              >
                {aiSettings[item.key] ? 'Enabled' : 'Disabled'}
              </button>
            </div>
          ))}
        </div>
      )}

      {activeTab === 'activity' && activity && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            {[
              { label: 'Total Users', value: activity.stats.total_users },
              { label: 'Active Users', value: activity.stats.active_users },
              { label: 'Total Onboarding', value: activity.stats.total_onboarding },
              { label: 'Completed', value: activity.stats.completed_onboarding },
              { label: 'MCP Tool Calls', value: activity.stats.total_mcp_calls },
            ].map((s) => (
              <div key={s.label} className="bg-white border border-slate-200 rounded-lg p-4">
                <div className="text-xs text-slate-500">{s.label}</div>
                <div className="text-2xl font-bold text-slate-900 mt-1">{s.value}</div>
              </div>
            ))}
          </div>

          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <div className="px-5 py-3 border-b border-slate-200 font-semibold text-sm text-slate-900">
              Recent System-Wide Onboarding Activity
            </div>
            <div className="divide-y divide-slate-200">
              {activity.recent_onboarding.map((o) => (
                <div key={o.id} className="px-4 py-3 text-sm flex items-center justify-between">
                  <div>
                    <span className="font-medium text-slate-900">{o.name}</span>
                    <span className="text-xs text-slate-500 ml-2">
                      {o.designation} • {o.department}
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <StatusBadge status={o.stage} />
                    <span className="text-xs font-medium text-slate-700">{o.progress_percent}%</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'audit' && (
        <div className="space-y-6">
          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <div className="px-5 py-3 border-b border-slate-200 font-semibold text-sm text-slate-900">
              Security & RBAC Audit Logs
            </div>
            <div className="divide-y divide-slate-200 max-h-80 overflow-y-auto">
              {auditLogs.audit_logs.map((log) => (
                <div key={log.id} className="px-4 py-2.5 text-xs flex items-center justify-between gap-4">
                  <div>
                    <span className="font-semibold text-slate-900">{log.action}</span>
                    <span className="text-slate-600 ml-2">
                      by {log.actor_email} ({log.actor_role})
                    </span>
                  </div>
                  <span className="text-slate-400 shrink-0">{log.created_at}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <div className="px-5 py-3 border-b border-slate-200 font-semibold text-sm text-slate-900">
              MCP External Action Logs
            </div>
            <div className="divide-y divide-slate-200 max-h-80 overflow-y-auto">
              {auditLogs.mcp_logs.map((m) => (
                <div key={m.id} className="px-4 py-2.5 text-xs flex items-center justify-between gap-4">
                  <div>
                    <span className="font-semibold text-slate-900">{m.server}.{m.tool}</span>
                    <span className="text-slate-600 ml-2">{m.result?.message}</span>
                  </div>
                  <StatusBadge status={m.mode === 'demo' ? 'Simulated (Demo Mode)' : m.mode} />
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </Layout>
  );
}
