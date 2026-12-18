import React from 'react';
import { LogOut, ShieldCheck, Users, UserCheck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function Layout({ title, subtitle, navItems = [], activeTab, onTabChange, children }) {
  const { user, logout } = useAuth();

  const roleBadge = {
    admin: { label: 'Admin', icon: ShieldCheck, cls: 'bg-purple-50 text-purple-700 border-purple-200' },
    hr: { label: 'Operations (HR)', icon: Users, cls: 'bg-blue-50 text-blue-700 border-blue-200' },
    employee: { label: 'Employee', icon: UserCheck, cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  }[user?.role || 'employee'];

  const RoleIcon = roleBadge.icon;

  return (
    <div className="min-h-screen flex bg-slate-50">
      <aside className="w-60 bg-white border-r border-slate-200 flex flex-col justify-between shrink-0">
        <div>
          <div className="px-5 py-4 border-b border-slate-200">
            <div className="text-base font-bold tracking-tight text-slate-900">ACEVECTOR</div>
            <div className="text-xs text-slate-500">AI Onboarding Portal</div>
          </div>

          <nav className="p-3 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => onTabChange?.(item.id)}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 text-sm rounded-md text-left ${
                    active
                      ? 'bg-slate-900 text-white font-medium'
                      : 'text-slate-700 hover:bg-slate-100'
                  }`}
                >
                  {Icon && <Icon className="w-4 h-4 shrink-0" />}
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        <div className="p-4 border-t border-slate-200 space-y-3">
          <div>
            <div className="text-sm font-medium text-slate-900 truncate">{user?.name}</div>
            <div className="text-xs text-slate-500 truncate">{user?.email}</div>
            <span className={`mt-1.5 inline-flex items-center gap-1 px-2 py-0.5 text-xs font-medium rounded border ${roleBadge.cls}`}>
              <RoleIcon className="w-3 h-3" />
              {roleBadge.label}
            </span>
          </div>
          <button
            onClick={logout}
            className="w-full flex items-center justify-center gap-2 px-3 py-1.5 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-md"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0">
        <header className="bg-white border-b border-slate-200 px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-lg font-semibold text-slate-900">{title}</h1>
            {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
          </div>
          <span className="text-xs px-2.5 py-1 rounded bg-sky-50 text-sky-700 border border-sky-200 font-medium">
            MCP Demo Mode Ready
          </span>
        </header>
        <div className="p-6 max-w-7xl mx-auto">{children}</div>
      </main>
    </div>
  );
}
