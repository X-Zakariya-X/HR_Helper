import React, { useEffect, useState } from 'react';
import {
  FileSpreadsheet,
  UserPlus,
  Users,
  RefreshCw,
  Bell,
  Download,
  Check,
  X,
  Calendar,
  ArrowLeft,
  Trash2,
} from 'lucide-react';
import { apiFetch, downloadWithAuth } from '../api';
import Layout from '../components/Layout';
import ProgressBar from '../components/ProgressBar';
import StatusBadge from '../components/StatusBadge';

export default function HRDashboard() {
  const [analytics, setAnalytics] = useState(null);
  const [employees, setEmployees] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);

  const [showExcelModal, setShowExcelModal] = useState(false);
  const [excelPreview, setExcelPreview] = useState(null);
  const [excelResult, setExcelResult] = useState(null);
  const [excelLoading, setExcelLoading] = useState(false);

  const [showManualModal, setShowManualModal] = useState(false);
  const [manualForm, setManualForm] = useState({
    name: '',
    personal_email: '',
    department: 'Engineering',
    designation: 'Backend Developer',
    joining_date: '2027-01-15',
    stipend_salary: '45,000 INR/month',
    reporting_manager: 'Vikram Mehta',
  });

  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  const loadAll = async () => {
    try {
      const [a, e] = await Promise.all([
        apiFetch('/hr/analytics'),
        apiFetch('/hr/employees'),
      ]);
      setAnalytics(a);
      setEmployees(e.employees || []);
    } catch (err) {
      setError(err.message);
    }
  };

  const loadDetail = async (id) => {
    try {
      const res = await apiFetch(`/hr/employees/${id}`);
      setDetail(res);
      setSelectedId(id);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleExcelFile = async (file) => {
    if (!file) return;
    setError('');
    setExcelResult(null);
    setExcelLoading(true);
    try {
      const form = new FormData();
      form.append('file', file);
      const preview = await apiFetch('/hr/excel/preview', {
        method: 'POST',
        body: form,
      });
      setExcelPreview(preview);
    } catch (err) {
      setError(err.message);
    } finally {
      setExcelLoading(false);
    }
  };

  const handleConfirmExcel = async () => {
    if (!excelPreview?.valid_shortlisted?.length) return;
    setError('');
    setExcelLoading(true);
    try {
      const res = await apiFetch('/hr/excel/confirm', {
        method: 'POST',
        body: JSON.stringify({ candidates: excelPreview.valid_shortlisted }),
      });
      setExcelResult(res);
      setExcelPreview(null);
      setNotice(`Initiated onboarding for ${res.created.length} shortlisted candidates.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setExcelLoading(false);
    }
  };

  const handleManualSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const res = await apiFetch('/hr/employees', {
        method: 'POST',
        body: JSON.stringify(manualForm),
      });
      setShowManualModal(false);
      setNotice(`Onboarding started for ${res.onboarding.name} (Temp password: ${res.onboarding.temp_password})`);
      setManualForm({
        name: '',
        personal_email: '',
        department: 'Engineering',
        designation: 'Backend Developer',
        joining_date: '2027-01-15',
        stipend_salary: '45,000 INR/month',
        reporting_manager: 'Vikram Mehta',
      });
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleReviewDoc = async (docId, status) => {
    setError('');
    try {
      await apiFetch(`/hr/documents/${docId}/review`, {
        method: 'POST',
        body: JSON.stringify({ status, hr_notes: `Reviewed by HR (${status})` }),
      });
      setNotice(`Document updated to ${status}.`);
      await Promise.all([loadDetail(selectedId), loadAll()]);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleProvisionAction = async (provId, action) => {
    setError('');
    try {
      await apiFetch(`/hr/provisioning/${provId}/action`, {
        method: 'POST',
        body: JSON.stringify({ action, notes: `HR ${action}d` }),
      });
      setNotice(`Provisioning request ${action}d via MCP.`);
      await Promise.all([loadDetail(selectedId), loadAll()]);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleScheduleInduction = async (id) => {
    setError('');
    try {
      await apiFetch(`/hr/workflows/${id}/schedule-induction`, { method: 'POST' });
      setNotice('Induction meeting scheduled via Google Calendar MCP.');
      await Promise.all([loadDetail(id), loadAll()]);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRemind = async (id) => {
    setError('');
    try {
      const res = await apiFetch(`/hr/workflows/${id}/remind`, { method: 'POST' });
      setNotice(res.mcp_result?.message || 'Reminder sent via Gmail MCP.');
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRetry = async (id) => {
    setError('');
    try {
      await apiFetch(`/hr/workflows/${id}/retry`, { method: 'POST' });
      setNotice('Workflow recalculated and synced.');
      await loadAll();
      if (selectedId === id) await loadDetail(id);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDeleteEmployee = async (id, name) => {
    if (!window.confirm(`Delete onboarding record and user account for ${name}? This will allow re-onboarding them.`)) {
      return;
    }
    setError('');
    try {
      await apiFetch(`/hr/employees/${id}`, { method: 'DELETE' });
      setNotice(`Deleted onboarding record for ${name}.`);
      if (selectedId === id) {
        setSelectedId(null);
        setDetail(null);
      }
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const navItems = [{ id: 'onboarding', label: 'Onboarding Management', icon: Users }];

  return (
    <Layout
      title="HR Operations Dashboard"
      subtitle="Manage bulk Excel onboarding, document verification, and provisioning approvals"
      navItems={navItems}
      activeTab="onboarding"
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

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
        {[
          { label: 'Total Employees', value: analytics?.total_employees ?? 0 },
          { label: 'Active Onboarding', value: analytics?.active_onboarding ?? 0 },
          { label: 'Pending Documents', value: analytics?.pending_documents ?? 0 },
          { label: 'Pending Approvals', value: analytics?.pending_approvals ?? 0 },
          { label: 'Completed Onboarding', value: analytics?.completed_onboarding ?? 0 },
        ].map((card) => (
          <div key={card.label} className="bg-white border border-slate-200 rounded-lg p-4">
            <div className="text-xs text-slate-500">{card.label}</div>
            <div className="text-2xl font-bold text-slate-900 mt-1">{card.value}</div>
          </div>
        ))}
      </div>

      {!selectedId ? (
        <>
          {/* Actions Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Employee Onboarding Pipeline</h2>
            <div className="flex flex-wrap items-center gap-2">
              <button
                onClick={() => downloadWithAuth('/hr/excel/template', 'sample_candidates.xlsx')}
                className="px-3 py-1.5 text-xs font-medium border border-slate-300 bg-white text-slate-700 rounded-md hover:bg-slate-50 inline-flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" />
                Sample Excel
              </button>
              <button
                onClick={() => {
                  setExcelPreview(null);
                  setExcelResult(null);
                  setShowExcelModal(true);
                }}
                className="px-3 py-1.5 text-xs font-medium bg-slate-900 text-white rounded-md hover:bg-slate-800 inline-flex items-center gap-1.5"
              >
                <FileSpreadsheet className="w-3.5 h-3.5" />
                Upload Excel
              </button>
              <button
                onClick={() => setShowManualModal(true)}
                className="px-3 py-1.5 text-xs font-medium border border-slate-900 text-slate-900 bg-white rounded-md hover:bg-slate-50 inline-flex items-center gap-1.5"
              >
                <UserPlus className="w-3.5 h-3.5" />
                Add Employee
              </button>
            </div>
          </div>

          {/* Onboarding Table */}
          <div className="bg-white border border-slate-200 rounded-lg overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Employee</th>
                  <th className="px-4 py-3">Role / Dept</th>
                  <th className="px-4 py-3">Joining</th>
                  <th className="px-4 py-3">Stage</th>
                  <th className="px-4 py-3 w-40">Progress</th>
                  <th className="px-4 py-3">Docs</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {employees.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                      No onboarding requests yet. Upload an Excel sheet or add an employee manually.
                    </td>
                  </tr>
                ) : (
                  employees.map((emp) => (
                    <tr key={emp.id} className="hover:bg-slate-50">
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900">{emp.name}</div>
                        <div className="text-xs text-slate-500">{emp.personal_email}</div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="text-slate-900">{emp.designation}</div>
                        <div className="text-xs text-slate-500">{emp.department}</div>
                      </td>
                      <td className="px-4 py-3 text-slate-700">{emp.joining_date}</td>
                      <td className="px-4 py-3">
                        <StatusBadge status={emp.stage} />
                      </td>
                      <td className="px-4 py-3">
                        <ProgressBar percent={emp.progress_percent} />
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-700">
                        {emp.summary?.docs_verified}/{emp.summary?.docs_required} verified
                        {emp.summary?.docs_flagged > 0 && (
                          <span className="ml-1 text-amber-700 font-medium">
                            ({emp.summary.docs_flagged} flagged)
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-right space-x-1.5 whitespace-nowrap">
                        <button
                          onClick={() => loadDetail(emp.id)}
                          className="px-2.5 py-1 text-xs font-medium bg-slate-900 text-white rounded hover:bg-slate-800"
                        >
                          Manage
                        </button>
                        <button
                          onClick={() => handleRemind(emp.id)}
                          title="Send automated reminder"
                          className="p-1.5 text-slate-600 border border-slate-200 rounded hover:bg-slate-100"
                        >
                          <Bell className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => handleRetry(emp.id)}
                          title="Recalculate / Retry workflow"
                          className="p-1.5 text-slate-600 border border-slate-200 rounded hover:bg-slate-100"
                        >
                          <RefreshCw className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => handleDeleteEmployee(emp.id, emp.name)}
                          title="Delete onboarding & user"
                          className="p-1.5 text-rose-600 border border-rose-200 rounded hover:bg-rose-50"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        /* Employee Detail Management View */
        detail && (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <button
                onClick={() => {
                  setSelectedId(null);
                  setDetail(null);
                }}
                className="inline-flex items-center gap-1.5 text-sm text-slate-700 hover:text-slate-900"
              >
                <ArrowLeft className="w-4 h-4" />
                Back to all employees
              </button>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleRemind(selectedId)}
                  className="px-3 py-1.5 text-xs border border-slate-300 bg-white rounded hover:bg-slate-50"
                >
                  Send Reminder (Gmail MCP)
                </button>
                <button
                  onClick={() => handleScheduleInduction(selectedId)}
                  className="px-3 py-1.5 text-xs bg-slate-900 text-white rounded hover:bg-slate-800 inline-flex items-center gap-1.5"
                >
                  <Calendar className="w-3.5 h-3.5" />
                  Schedule Induction (Calendar MCP)
                </button>
              </div>
            </div>

            {/* Header Card */}
            <div className="bg-white border border-slate-200 rounded-lg p-5 flex flex-wrap justify-between gap-4">
              <div>
                <h2 className="text-base font-semibold text-slate-900">{detail.onboarding.name}</h2>
                <p className="text-xs text-slate-500">
                  {detail.onboarding.designation} • {detail.onboarding.department} • Manager: {detail.onboarding.reporting_manager}
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  Personal Email: {detail.onboarding.personal_email} • Corporate Email: {detail.onboarding.corporate_email}
                </p>
                {detail.onboarding.demo_temp_password && (
                  <p className="text-xs text-sky-700 bg-sky-50 border border-sky-200 rounded px-2 py-1 mt-2 inline-block">
                    Demo Employee Login: {detail.onboarding.personal_email} / {detail.onboarding.demo_temp_password}
                  </p>
                )}
              </div>
              <div className="w-60 space-y-2">
                <StatusBadge status={detail.onboarding.stage} />
                <ProgressBar percent={detail.onboarding.progress_percent} />
              </div>
            </div>

            {/* Documents Review */}
            <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
              <div className="px-5 py-3 border-b border-slate-200 font-semibold text-sm text-slate-900">
                Document Verification & HR Review
              </div>
              <div className="divide-y divide-slate-200">
                {detail.documents.map((d) => (
                  <div key={d.id} className="p-4 flex flex-col md:flex-row md:items-center justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-sm text-slate-900">{d.label}</span>
                        <StatusBadge status={d.status} />
                      </div>
                      {d.filename && <div className="text-xs text-slate-500 mt-0.5">File: {d.filename}</div>}
                      {d.ai_summary && <div className="text-xs text-slate-600 mt-1">AI: {d.ai_summary}</div>}
                      {d.discrepancies?.length > 0 && (
                        <div className="text-xs text-amber-800 mt-1">
                          Flags: {d.discrepancies.join('; ')}
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {d.filename && (
                        <button
                          onClick={() => downloadWithAuth(`/hr/documents/${d.id}/download`, d.filename)}
                          className="px-2.5 py-1 text-xs border border-slate-300 rounded hover:bg-slate-50"
                        >
                          Download
                        </button>
                      )}
                      {d.filename && (
                        <>
                          <button
                            onClick={() => handleReviewDoc(d.id, 'Verified')}
                            className="px-2.5 py-1 text-xs bg-emerald-600 text-white rounded hover:bg-emerald-700 inline-flex items-center gap-1"
                          >
                            <Check className="w-3 h-3" /> Verify
                          </button>
                          <button
                            onClick={() => handleReviewDoc(d.id, 'Rejected')}
                            className="px-2.5 py-1 text-xs bg-rose-600 text-white rounded hover:bg-rose-700 inline-flex items-center gap-1"
                          >
                            <X className="w-3 h-3" /> Reject
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Provisioning Approvals */}
            <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
              <div className="px-5 py-3 border-b border-slate-200 font-semibold text-sm text-slate-900">
                Corporate Account & Access Provisioning
              </div>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-2.5">System</th>
                    <th className="px-4 py-2.5">Identifier</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-4 py-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {detail.provisioning_requests.map((p) => (
                    <tr key={p.id}>
                      <td className="px-4 py-2.5 font-medium text-slate-900">{p.system_name}</td>
                      <td className="px-4 py-2.5 text-slate-600">{p.target_identifier}</td>
                      <td className="px-4 py-2.5"><StatusBadge status={p.status} /></td>
                      <td className="px-4 py-2.5 text-right space-x-2">
                        {p.status === 'Pending Approval' && (
                          <>
                            <button
                              onClick={() => handleProvisionAction(p.id, 'approve')}
                              className="px-2.5 py-1 text-xs bg-slate-900 text-white rounded hover:bg-slate-800"
                            >
                              Approve & Provision
                            </button>
                            <button
                              onClick={() => handleProvisionAction(p.id, 'reject')}
                              className="px-2.5 py-1 text-xs border border-slate-300 text-slate-700 rounded hover:bg-slate-50"
                            >
                              Reject
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* MCP Action Logs */}
            <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
              <div className="px-5 py-3 border-b border-slate-200 font-semibold text-sm text-slate-900">
                MCP Integration Activity ({detail.mcp_logs.length})
              </div>
              <div className="divide-y divide-slate-200 max-h-64 overflow-y-auto">
                {detail.mcp_logs.map((log) => (
                  <div key={log.id} className="px-4 py-2.5 text-xs flex items-center justify-between gap-4">
                    <div>
                      <span className="font-semibold text-slate-800">{log.server}.{log.tool}</span>
                      <span className="text-slate-600 ml-2">{log.result?.message}</span>
                    </div>
                    <StatusBadge status={log.mode === 'demo' ? 'Simulated (Demo Mode)' : log.mode} />
                  </div>
                ))}
              </div>
            </div>
          </div>
        )
      )}

      {/* Excel Upload Modal */}
      {showExcelModal && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-lg border border-slate-200 max-w-3xl w-full max-h-[85vh] overflow-y-auto p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-slate-900">Bulk Excel Candidate Onboarding</h3>
              <button onClick={() => setShowExcelModal(false)} className="text-sm text-slate-500 hover:text-slate-900">
                Close
              </button>
            </div>

            <div className="p-4 border border-dashed border-slate-300 rounded-lg bg-slate-50 flex items-center justify-between">
              <div className="text-xs text-slate-600">
                Upload an `.xlsx` sheet with columns: Name, Personal Email, Department, Designation, Selection Status, Joining Date, Stipend / Salary, Reporting Manager.
              </div>
              <label className="px-3 py-1.5 text-xs font-medium bg-slate-900 text-white rounded cursor-pointer shrink-0 ml-4">
                {excelLoading ? 'Processing...' : 'Choose Excel File'}
                <input
                  type="file"
                  accept=".xlsx,.xls"
                  className="hidden"
                  onChange={(e) => handleExcelFile(e.target.files?.[0])}
                />
              </label>
            </div>

            {excelPreview && (
              <div className="space-y-4">
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-center">
                  <div className="p-3 bg-emerald-50 border border-emerald-200 rounded">
                    <div className="text-lg font-bold text-emerald-800">{excelPreview.valid_shortlisted.length}</div>
                    <div className="text-xs text-emerald-700">New Shortlisted</div>
                  </div>
                  <div className="p-3 bg-sky-50 border border-sky-200 rounded">
                    <div className="text-lg font-bold text-sky-800">{(excelPreview.already_onboarded || []).length}</div>
                    <div className="text-xs text-sky-700">Already Onboarded (Skipped)</div>
                  </div>
                  <div className="p-3 bg-slate-100 border border-slate-200 rounded">
                    <div className="text-lg font-bold text-slate-800">{excelPreview.not_shortlisted.length}</div>
                    <div className="text-xs text-slate-600">Not Shortlisted</div>
                  </div>
                  <div className="p-3 bg-rose-50 border border-rose-200 rounded">
                    <div className="text-lg font-bold text-rose-800">{excelPreview.invalid_or_duplicate.length}</div>
                    <div className="text-xs text-rose-700">Invalid / Duplicate in File</div>
                  </div>
                </div>

                {(excelPreview.already_onboarded || []).length > 0 && (
                  <div className="p-3 bg-sky-50 border border-sky-200 rounded text-xs text-sky-800">
                    <span className="font-semibold">Already onboarded (automatically skipped):</span>{' '}
                    {excelPreview.already_onboarded.map((r) => r.personal_email).join(', ')}. Remaining new shortlisted members can be onboarded below.
                  </div>
                )}

                {excelPreview.valid_shortlisted.length > 0 && (
                  <div>
                    <div className="text-xs font-semibold text-slate-700 mb-1">Eligible Shortlisted Candidates</div>
                    <div className="border border-slate-200 rounded overflow-x-auto">
                      <table className="w-full text-xs text-left">
                        <thead className="bg-slate-50 border-b border-slate-200">
                          <tr>
                            <th className="px-3 py-2">Name</th>
                            <th className="px-3 py-2">Email</th>
                            <th className="px-3 py-2">Role</th>
                            <th className="px-3 py-2">Status</th>
                            <th className="px-3 py-2">Joining</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-200">
                          {excelPreview.valid_shortlisted.map((r) => (
                            <tr key={r.row_number}>
                              <td className="px-3 py-2 font-medium">{r.name}</td>
                              <td className="px-3 py-2">{r.personal_email}</td>
                              <td className="px-3 py-2">{r.designation} ({r.department})</td>
                              <td className="px-3 py-2">{r.selection_status}</td>
                              <td className="px-3 py-2">{r.joining_date}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {excelPreview.invalid_or_duplicate.length > 0 && (
                  <div>
                    <div className="text-xs font-semibold text-rose-700 mb-1">Invalid / Duplicate Rows</div>
                    <ul className="text-xs space-y-1 bg-rose-50 border border-rose-200 rounded p-3">
                      {excelPreview.invalid_or_duplicate.map((r) => (
                        <li key={r.row_number}>
                          Row {r.row_number} ({r.personal_email || r.name}): {r.reasons.join(', ')}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="flex justify-end gap-2">
                  <button
                    onClick={() => setShowExcelModal(false)}
                    className="px-3 py-1.5 text-xs border border-slate-300 rounded"
                  >
                    Cancel
                  </button>
                  <button
                    disabled={excelLoading || excelPreview.valid_shortlisted.length === 0}
                    onClick={handleConfirmExcel}
                    className="px-4 py-1.5 text-xs font-medium bg-slate-900 text-white rounded hover:bg-slate-800 disabled:opacity-50"
                  >
                    {excelLoading ? 'Creating...' : `Confirm & Onboard (${excelPreview.valid_shortlisted.length})`}
                  </button>
                </div>
              </div>
            )}

            {excelResult && (
              <div className="space-y-3">
                <div className="p-3 bg-emerald-50 border border-emerald-200 rounded text-sm text-emerald-800">
                  Created {excelResult.created.length} onboarding requests and sent invitations via Gmail MCP.
                </div>
                <div className="border border-slate-200 rounded overflow-x-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-slate-50 border-b border-slate-200">
                      <tr>
                        <th className="px-3 py-2">Employee</th>
                        <th className="px-3 py-2">Login Email</th>
                        <th className="px-3 py-2">Temp Password (Demo)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200">
                      {excelResult.created.map((c) => (
                        <tr key={c.id}>
                          <td className="px-3 py-2 font-medium">{c.name}</td>
                          <td className="px-3 py-2">{c.personal_email}</td>
                          <td className="px-3 py-2 font-mono">{c.temp_password}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Manual Employee Modal */}
      {showManualModal && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-lg border border-slate-200 max-w-lg w-full p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-semibold text-slate-900">Add Employee Manually</h3>
              <button onClick={() => setShowManualModal(false)} className="text-sm text-slate-500">
                Close
              </button>
            </div>
            <form onSubmit={handleManualSubmit} className="space-y-3">
              {[
                { key: 'name', label: 'Employee Name', type: 'text' },
                { key: 'personal_email', label: 'Personal Email', type: 'email' },
                { key: 'department', label: 'Department', type: 'text' },
                { key: 'designation', label: 'Designation', type: 'text' },
                { key: 'joining_date', label: 'Joining Date', type: 'date' },
                { key: 'stipend_salary', label: 'Stipend / Salary', type: 'text' },
                { key: 'reporting_manager', label: 'Reporting Manager', type: 'text' },
              ].map((f) => (
                <div key={f.key}>
                  <label className="block text-xs font-medium text-slate-700 mb-1">{f.label}</label>
                  <input
                    type={f.type}
                    required
                    value={manualForm[f.key]}
                    onChange={(e) => setManualForm({ ...manualForm, [f.key]: e.target.value })}
                    className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded-md"
                  />
                </div>
              ))}
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowManualModal(false)}
                  className="px-3 py-1.5 text-xs border border-slate-300 rounded"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={busy}
                  className="px-4 py-1.5 text-xs font-medium bg-slate-900 text-white rounded hover:bg-slate-800"
                >
                  {busy ? 'Starting AI Workflow...' : 'Submit & Start Onboarding'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </Layout>
  );
}
