import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const user = await login(email, password);
      if (user.role === 'admin') navigate('/admin');
      else if (user.role === 'hr') navigate('/hr');
      else navigate('/employee');
    } catch (err) {
      setError(err.message || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  const fillDemo = (demoEmail, demoPass) => {
    setEmail(demoEmail);
    setPassword(demoPass);
    setError('');
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-md bg-white border border-slate-200 rounded-lg p-6 shadow-sm">
        <div className="mb-6">
          <h1 className="text-xl font-bold text-slate-900">ACEVECTOR Onboarding</h1>
          <p className="text-sm text-slate-500 mt-1">Sign in to access your role-specific dashboard</p>
        </div>

        {error && (
          <div className="mb-4 p-3 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@acevector.ai"
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2 px-4 text-sm font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md disabled:opacity-60"
          >
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <div className="mt-6 pt-5 border-t border-slate-200">
          <div className="text-xs font-medium text-slate-500 mb-2">Demo Accounts (Click to fill):</div>
          <div className="grid grid-cols-3 gap-2">
            <button
              type="button"
              onClick={() => fillDemo('hr@acevector.ai', 'Hr@12345')}
              className="px-2 py-1.5 text-xs border border-slate-200 rounded hover:bg-slate-50 text-slate-700"
            >
              HR Ops
            </button>
            <button
              type="button"
              onClick={() => fillDemo('admin@acevector.ai', 'Admin@123')}
              className="px-2 py-1.5 text-xs border border-slate-200 rounded hover:bg-slate-50 text-slate-700"
            >
              Admin
            </button>
            <button
              type="button"
              onClick={() => fillDemo('siddharth.rao@example.com', 'Emp@12345')}
              className="px-2 py-1.5 text-xs border border-slate-200 rounded hover:bg-slate-50 text-slate-700"
            >
              Employee
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
