import React, { Suspense, lazy, useCallback, useEffect, useState } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { api, getToken, list, setExpiredHandler, setToken } from './api';
import { UIProvider, useUI } from './components/ui';
import Layout from './components/Layout';
import ErrorBoundary from './components/ErrorBoundary';
import Auth, { ForgotPassword, ResetPassword, VerifyEmail } from './pages/Auth';
import Legal from './pages/Legal';
import Onboarding, { StartBusiness } from './pages/Onboarding';
import { Businesses, SettingsPage } from './pages/Account';
import AccessDenied from './pages/AccessDenied';

const Dashboard = lazy(() => import('./pages/Dashboard'));
const Advisor = lazy(() => import('./pages/Advisor'));
const Reports = lazy(() => import('./pages/Reports'));
const PlanDraft = lazy(() => import('./pages/PlanDraft'));
const AdminApp = lazy(() => import('./admin/AdminApp'));
const planning = (name) => lazy(() => import('./pages/Planning').then((m) => ({ default: m[name] })));
const Costs = planning('Costs');
const Staff = planning('Staff');
const Premises = planning('Premises');
const Finance = planning('Finance');
const Compliance = planning('Compliance');

// Readable addresses for the business workspace pages.
const ALIASES = {
  '/dashboard/business': '/businesses', '/dashboard/financial-planning': '/finance',
  '/dashboard/business-plan': '/plan', '/dashboard/registration': '/compliance', '/dashboard/settings': '/settings',
};

/** After signing in, go back to the page that asked for it; each role's routes decide whether it is allowed. */
function AfterSignIn() {
  const { state } = useLocation();
  return <Navigate to={state?.from || '/'} replace />;
}

function Workspace({ user, setUser, onLogout }) {
  const [businesses, setBusinesses] = useState(null);
  const [selected, setSelected] = useState(() => localStorage.getItem('bizpilot_business') || '');
  const { fail } = useUI();
  const { pathname } = useLocation();

  const load = useCallback(async (preferred) => {
    try {
      const items = list((await api.get('businesses/')).data);
      setBusinesses(items);
      setSelected((old) => {
        const wanted = String(preferred || old);
        return items.some((b) => String(b.id) === wanted) ? wanted : String(items[0]?.id || '');
      });
    } catch (err) { fail(err); setBusinesses([]); }
  }, [fail]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { localStorage.setItem('bizpilot_business', selected); }, [selected]);

  if (!businesses) return <main className="p-12" role="status">Loading…</main>;
  const business = businesses.find((b) => String(b.id) === String(selected));
  const start = <StartBusiness user={user} onCreated={load} />;
  // Pages that work on one business; the key resets their state when it changes.
  const page = (Component, extra = {}) => (business ? <Component key={business.id} business={business} {...extra} /> : start);

  return (
    <Layout user={user} businesses={businesses} selected={selected} onSelect={(id) => setSelected(String(id))} onLogout={onLogout}>
      <ErrorBoundary resetKey={pathname}>
      <Suspense fallback={<p role="status">Loading…</p>}>
        <Routes>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={page(Dashboard, { user })} />
          {Object.entries(ALIASES).map(([from, to]) => <Route key={from} path={from} element={<Navigate to={to} replace />} />)}
          <Route path="/login" element={<AfterSignIn />} />
          <Route path="/register" element={<AfterSignIn />} />
          <Route path="/start" element={start} />
          <Route path="/setup" element={page(Onboarding, { onChanged: load })} />
          <Route path="/advisor" element={page(Advisor)} />
          <Route path="/reports" element={page(Reports)} />
          <Route path="/plan" element={page(PlanDraft)} />
          <Route path="/costs" element={page(Costs)} />
          <Route path="/staff" element={page(Staff)} />
          <Route path="/premises" element={page(Premises)} />
          <Route path="/finance" element={page(Finance)} />
          <Route path="/compliance" element={page(Compliance)} />
          <Route path="/businesses" element={<Businesses businesses={businesses} selected={selected} onSelect={(id) => setSelected(String(id))} onChanged={load} />} />
          <Route path="/settings" element={<SettingsPage user={user} setUser={setUser} />} />
          <Route path="/admin/*" element={<AccessDenied />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </Suspense>
      </ErrorBoundary>
    </Layout>
  );
}

function Root() {
  const [user, setUser] = useState(null);
  const [busy, setBusy] = useState(Boolean(getToken()));
  const { pathname, search } = useLocation();
  const { toast } = useUI();

  async function logout() {
    try { await api.post('auth/logout/'); } catch { /* the local token is removed regardless */ }
    setToken(null);
    // A full page load forgets everything the previous account had open.
    window.location.assign('/login');
  }

  useEffect(() => {
    setExpiredHandler(() => { setUser(null); toast('Your session expired. Please sign in again.', true); });
    if (getToken()) api.get('auth/me/').then((r) => setUser(r.data)).catch(() => {}).finally(() => setBusy(false));
  }, [toast]);

  // Public pages work with or without a session.
  if (pathname === '/privacy') return <Legal kind="privacy" />;
  if (pathname === '/terms') return <Legal kind="terms" />;
  if (pathname === '/reset-password') return <ResetPassword />;
  if (pathname === '/verify-email') return <VerifyEmail />;
  if (busy) return <main className="p-12" role="status">Loading…</main>;
  // The role comes from the server; the API enforces it again on every request.
  if (user?.role === 'administrator') {
    return (
      <Suspense fallback={<main className="p-12" role="status">Loading…</main>}>
        <Routes>
          <Route path="/login" element={<AfterSignIn />} />
          <Route path="*" element={<AdminApp user={user} setUser={setUser} onLogout={logout} />} />
        </Routes>
      </Suspense>
    );
  }
  if (user) return <Workspace user={user} setUser={setUser} onLogout={logout} />;
  return (
    <Routes>
      <Route path="/register" element={<Auth key="register" mode="register" onLogin={setUser} />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/login" element={<Auth key="login" mode="login" onLogin={setUser} />} />
      <Route path="*" element={<Navigate to="/login" replace state={{ from: pathname + search }} />} />
    </Routes>
  );
}

export default function App() {
  return <UIProvider><Root /></UIProvider>;
}
