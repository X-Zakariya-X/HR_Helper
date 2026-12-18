import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  ClipboardList,
  FileUp,
  Home,
  KeyRound,
  Calendar,
  Download,
} from 'lucide-react';
import { apiFetch, downloadWithAuth } from '../api';
import Layout from '../components/Layout';
import OnboardingAssistant from '../components/OnboardingAssistant';
import ProgressBar from '../components/ProgressBar';
import StatusBadge from '../components/StatusBadge';

export default function EmployeeDashboard() {
  const [data, setData] = useState(null);
  const [activeTab, setActiveTab] = useState('overview');
  const [loading, setLoading] = useState(true);
  const [uploadingDoc, setUploadingDoc] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [assistantRefreshKey, setAssistantRefreshKey] = useState(0);

  const loadDashboard = async () => {
    try {
      const res = await apiFetch('/employee/dashboard');
      setData(res);
      setAssistantRefreshKey((k) => k + 1);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleCompleteTask = async (taskId) => {
    setError('');
    setNotice('');
    try {
      await apiFetch(`/employee/tasks/${taskId}/complete`, { method: 'POST' });
      setNotice('Task marked as completed.');
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleUpload = async (docType, file) => {
    if (!file) return;
    setError('');
    setNotice('');
    setUploadingDoc(docType);
    try {
      const form = new FormData();
      form.append('doc_type', docType);
      form.append('file', file);
      const res = await apiFetch('/employee/documents/upload', {
        method: 'POST',
        body: form,
      });
      setNotice(
        `Uploaded ${res.document.filename}: AI Status -> ${res.document.status}`
      );
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploadingDoc('');
    }
  };

  const navItems = [
    { id: 'overview', label: 'Overview', icon: Home },
    { id: 'tasks', label: 'Onboarding Tasks', icon: ClipboardList },
    { id: 'documents', label: 'Documents', icon: FileUp },
    { id: 'accounts', label: 'Accounts & Induction', icon: KeyRound },
  ];

  if (loading) {
    return (
      <Layout title="Employee Onboarding" navItems={navItems} activeTab={activeTab} onTabChange={setActiveTab}>
        <div className="text-sm text-slate-500">Loading your onboarding dashboard...</div>
      </Layout>
    );
  }

  const ob = data?.onboarding;
  const tasks = data?.tasks || [];
  const docs = data?.documents || [];
  const provs = data?.provisioning_requests || [];
  const inductions = data?.induction_events || [];

  const pendingTasks = tasks.filter((t) => t.status !== 'Completed');
  const pendingDocs = docs.filter((d) => d.required && d.status !== 'Verified');

  return (
    <Layout
      title={`Welcome, ${ob?.name || 'Employee'}`}
      subtitle={`${ob?.designation || ''} • ${ob?.department || ''}`}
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

      {activeTab === 'overview' && (
        <div className="space-y-6">
          {/* Progress & Summary */}
          <div className="bg-white border border-slate-200 rounded-lg p-5">
            <div className="flex flex-wrap items-center justify-between gap-4 mb-3">
              <div>
                <div className="text-xs font-medium uppercase tracking-wider text-slate-500">
                  Onboarding Progress
                </div>
                <div className="text-base font-semibold text-slate-900 mt-0.5">
                  Current Stage: <StatusBadge status={ob?.stage} />
                </div>
              </div>
              <div className="w-64">
                <ProgressBar percent={ob?.progress_percent || 0} />
              </div>
            </div>
            {ob?.ai_welcome_summary && (
              <p className="text-sm text-slate-600 bg-slate-50 border border-slate-200 rounded p-3">
                {ob.ai_welcome_summary}
              </p>
            )}
          </div>

          {/* Pending Actions */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white border border-slate-200 rounded-lg p-5">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold text-slate-900">Pending Tasks ({pendingTasks.length})</h2>
                <button
                  onClick={() => setActiveTab('tasks')}
                  className="text-xs text-slate-600 hover:text-slate-900 underline"
                >
                  View all
                </button>
              </div>
              {pendingTasks.length === 0 ? (
                <p className="text-sm text-emerald-700">All assigned tasks completed.</p>
              ) : (
                <ul className="space-y-2">
                  {pendingTasks.slice(0, 4).map((t) => (
                    <li key={t.id} className="flex items-center justify-between gap-2 text-sm border-b border-slate-100 pb-2">
                      <span className="text-slate-800">{t.title}</span>
                      <button
                        onClick={() => handleCompleteTask(t.id)}
                        className="px-2.5 py-1 text-xs font-medium bg-slate-900 text-white rounded hover:bg-slate-800 shrink-0"
                      >
                        Done
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="bg-white border border-slate-200 rounded-lg p-5">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold text-slate-900">Pending Documents ({pendingDocs.length})</h2>
                <button
                  onClick={() => setActiveTab('documents')}
                  className="text-xs text-slate-600 hover:text-slate-900 underline"
                >
                  Upload documents
                </button>
              </div>
              {pendingDocs.length === 0 ? (
                <p className="text-sm text-emerald-700">All required documents verified.</p>
              ) : (
                <ul className="space-y-2">
                  {pendingDocs.map((d) => (
                    <li key={d.id} className="flex items-center justify-between gap-2 text-sm border-b border-slate-100 pb-2">
                      <span className="text-slate-800">{d.label}</span>
                      <StatusBadge status={d.status} />
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Personal & Joining Details */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white border border-slate-200 rounded-lg p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-3">Personal & Joining Information</h2>
              <dl className="grid grid-cols-2 gap-y-2.5 text-sm">
                <dt className="text-slate-500">Full Name</dt>
                <dd className="text-slate-900 font-medium">{ob?.name}</dd>
                <dt className="text-slate-500">Personal Email</dt>
                <dd className="text-slate-900">{ob?.personal_email}</dd>
                <dt className="text-slate-500">Department</dt>
                <dd className="text-slate-900">{ob?.department}</dd>
                <dt className="text-slate-500">Designation</dt>
                <dd className="text-slate-900">{ob?.designation}</dd>
                <dt className="text-slate-500">Joining Date</dt>
                <dd className="text-slate-900 font-medium">{ob?.joining_date}</dd>
                <dt className="text-slate-500">Stipend / Salary</dt>
                <dd className="text-slate-900 font-medium">{ob?.stipend_salary}</dd>
                <dt className="text-slate-500">Reporting Manager</dt>
                <dd className="text-slate-900">{ob?.reporting_manager}</dd>
                <dt className="text-slate-500">Corporate Email</dt>
                <dd className="text-slate-900">{ob?.corporate_email}</dd>
              </dl>
            </div>

            <div className="bg-white border border-slate-200 rounded-lg p-5">
              <h2 className="text-sm font-semibold text-slate-900 mb-3">Important Announcements</h2>
              <ul className="space-y-2 text-sm text-slate-700">
                {(ob?.announcements || []).map((a, idx) => (
                  <li key={idx} className="p-2.5 bg-slate-50 border border-slate-200 rounded">
                    {a}
                  </li>
                ))}
              </ul>
              {inductions.length > 0 && (
                <div className="mt-4 p-3 bg-purple-50 border border-purple-200 rounded text-sm">
                  <div className="font-medium text-purple-900 flex items-center gap-1.5">
                    <Calendar className="w-4 h-4" />
                    {inductions[0].title}
                  </div>
                  <div className="text-purple-800 text-xs mt-1">
                    {inductions[0].date} • {inductions[0].slot} ({inductions[0].mode === 'demo' ? 'Demo Mode' : 'Live'})
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'tasks' && (
        <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200">
            <h2 className="text-sm font-semibold text-slate-900">Assigned Onboarding Checklist</h2>
          </div>
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Task</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Stage</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {tasks.map((t) => (
                <tr key={t.id}>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">{t.title}</div>
                    <div className="text-xs text-slate-500">{t.description}</div>
                  </td>
                  <td className="px-4 py-3 text-slate-600">{t.category}</td>
                  <td className="px-4 py-3 text-slate-600">{t.stage}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={t.status} />
                  </td>
                  <td className="px-4 py-3 text-right">
                    {t.status === 'Completed' ? (
                      <span className="inline-flex items-center gap-1 text-xs text-emerald-700">
                        <CheckCircle2 className="w-4 h-4" /> Done
                      </span>
                    ) : (
                      <button
                        onClick={() => handleCompleteTask(t.id)}
                        className="px-3 py-1 text-xs font-medium bg-slate-900 text-white rounded hover:bg-slate-800"
                      >
                        Mark Complete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {activeTab === 'documents' && (
        <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Document Submission & AI Verification</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Supported formats: PDF, DOCX, TXT, PNG, JPG. AI extracts key fields and flags discrepancies for HR review.
              </p>
            </div>
          </div>
          <div className="divide-y divide-slate-200">
            {docs.map((d) => (
              <div key={d.id} className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="space-y-1 max-w-2xl">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-sm text-slate-900">{d.label}</span>
                    {d.required && (
                      <span className="text-[11px] px-1.5 py-0.5 bg-slate-100 text-slate-600 rounded">Required</span>
                    )}
                    <StatusBadge status={d.status} />
                  </div>
                  {d.filename && (
                    <div className="text-xs text-slate-500">
                      File: <span className="font-medium text-slate-700">{d.filename}</span>
                    </div>
                  )}
                  {d.ai_summary && (
                    <div className="text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded p-2 mt-1">
                      <span className="font-medium">AI Check:</span> {d.ai_summary}
                    </div>
                  )}
                  {d.discrepancies?.length > 0 && (
                    <ul className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded p-2 list-disc list-inside">
                      {d.discrepancies.map((disc, i) => (
                        <li key={i}>{disc}</li>
                      ))}
                    </ul>
                  )}
                  {d.hr_notes && (
                    <div className="text-xs text-slate-700">
                      <span className="font-medium">HR Notes:</span> {d.hr_notes}
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {d.filename && (
                    <button
                      onClick={() => downloadWithAuth(`/employee/documents/${d.id}/download`, d.filename)}
                      className="px-2.5 py-1.5 text-xs border border-slate-300 rounded hover:bg-slate-50 inline-flex items-center gap-1"
                    >
                      <Download className="w-3.5 h-3.5" />
                      Download
                    </button>
                  )}
                  <label className="px-3 py-1.5 text-xs font-medium bg-slate-900 text-white rounded hover:bg-slate-800 cursor-pointer">
                    {uploadingDoc === d.doc_type ? 'Uploading...' : d.filename ? 'Re-upload' : 'Upload File'}
                    <input
                      type="file"
                      className="hidden"
                      accept=".pdf,.docx,.txt,.png,.jpg,.jpeg"
                      disabled={uploadingDoc === d.doc_type}
                      onChange={(e) => handleUpload(d.doc_type, e.target.files?.[0])}
                    />
                  </label>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'accounts' && (
        <div className="space-y-6">
          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Corporate Email & Account Provisioning</h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Requested corporate email: <span className="font-medium text-slate-800">{ob?.corporate_email}</span>
                </p>
              </div>
              <StatusBadge status={ob?.corporate_email_status || 'Pending Approval'} />
            </div>
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">System / Tool</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Identifier</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {provs.map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{p.system_name}</td>
                    <td className="px-4 py-3 text-slate-600">{p.category}</td>
                    <td className="px-4 py-3 text-slate-600">{p.target_identifier}</td>
                    <td className="px-4 py-3"><StatusBadge status={p.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="bg-white border border-slate-200 rounded-lg p-5">
            <h2 className="text-sm font-semibold text-slate-900 mb-3">Induction Schedule</h2>
            {inductions.length === 0 ? (
              <p className="text-sm text-slate-500">
                Induction meeting will be scheduled automatically once required documents are verified.
              </p>
            ) : (
              <div className="space-y-2">
                {inductions.map((ev) => (
                  <div key={ev.id} className="p-3 bg-slate-50 border border-slate-200 rounded text-sm flex items-center justify-between">
                    <div>
                      <div className="font-medium text-slate-900">{ev.title}</div>
                      <div className="text-xs text-slate-600">{ev.date} • {ev.slot}</div>
                    </div>
                    <StatusBadge status={ev.mode === 'demo' ? 'Simulated (Demo Mode)' : 'Provisioned'} />
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
      <OnboardingAssistant
        onNavigateTab={(tab) => setActiveTab(tab)}
        refreshKey={assistantRefreshKey}
      />
    </Layout>
  );
}
