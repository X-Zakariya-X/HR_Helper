import React from 'react';

const STYLES = {
  Verified: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Completed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Provisioned: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  'Simulated (Demo Mode)': 'bg-sky-50 text-sky-700 border-sky-200',
  'Requires HR Review': 'bg-amber-50 text-amber-700 border-amber-200',
  'Pending Approval': 'bg-amber-50 text-amber-700 border-amber-200',
  Pending: 'bg-slate-100 text-slate-700 border-slate-200',
  'Not Submitted': 'bg-slate-100 text-slate-600 border-slate-200',
  Submitted: 'bg-blue-50 text-blue-700 border-blue-200',
  'AI Verification': 'bg-indigo-50 text-indigo-700 border-indigo-200',
  Rejected: 'bg-rose-50 text-rose-700 border-rose-200',
  'Employee Invitation': 'bg-slate-100 text-slate-700 border-slate-200',
  'Document Collection': 'bg-blue-50 text-blue-700 border-blue-200',
  'Account Provisioning': 'bg-indigo-50 text-indigo-700 border-indigo-200',
  'Final Onboarding': 'bg-purple-50 text-purple-700 border-purple-200',
};

export default function StatusBadge({ status }) {
  const cls = STYLES[status] || 'bg-slate-100 text-slate-700 border-slate-200';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 text-xs font-medium rounded border ${cls}`}>
      {status}
    </span>
  );
}
