import React, { Suspense, useState } from 'react';
import { NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { Activity, BarChart3, Building2, Database, LayoutDashboard, LogOut, Menu, Settings, Users, X } from 'lucide-react';
import ErrorBoundary from '../components/ErrorBoundary';
import Credit from '../components/Credit';
import LanguageSwitch from '../components/LanguageSwitch';
import { SettingsPage } from '../pages/Account';
import { Skeleton } from './common';
import { Analytics, Overview } from './Overview';
import { UserDetail, UserList } from './Users';
import { BusinessDetail, BusinessList } from './Businesses';
import { ActivityLogs, DataManagement } from './Operations';

const NAV = [
  ['/admin/dashboard', 'Overview', LayoutDashboard], ['/admin/users', 'User Management', Users],
  ['/admin/businesses', 'Business Management', Building2], ['/admin/analytics', 'Analytics', BarChart3],
  ['/admin/data-management', 'Data Management', Database], ['/admin/activity-logs', 'Activity Logs', Activity],
  ['/admin/settings', 'Settings', Settings],
];

/** The platform control centre. It never loads or shows a personal business workspace. */
export default function AdminApp({ user, setUser, onLogout }) {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  return (
    <div className="min-h-screen lg:flex bg-slate-50">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:bg-white focus:p-2">Skip to content</a>
      <aside className={`${open ? 'block' : 'hidden'} lg:block lg:w-64 shrink-0 bg-slate-900 text-white no-print`}>
        <div className="border-b border-slate-700 p-6">
          <p className="text-xl font-extrabold">◆ BizPilot <span className="text-mint">AI</span></p>
          <p className="mt-1 inline-block rounded bg-amber-300 px-2 py-0.5 text-xs font-bold uppercase tracking-wide text-slate-900">Admin control centre</p>
        </div>
        <nav className="space-y-1 p-3" aria-label="Administration">
          {NAV.map(([to, name, Icon]) => (
            <NavLink key={to} to={to} onClick={() => setOpen(false)}
              className={({ isActive }) => `flex items-center gap-3 rounded-lg px-4 py-2.5 text-sm ${isActive ? 'bg-indigo-600 font-semibold' : 'text-slate-300 hover:bg-slate-800'}`}>
              <Icon size={18} />{name}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-between gap-3 border-b bg-white px-4 py-3 md:px-8 no-print">
          <button className="lg:hidden" onClick={() => setOpen(!open)} aria-label="Toggle navigation" aria-expanded={open}>{open ? <X /> : <Menu />}</button>
          <p className="text-sm font-semibold text-slate-600">Platform administration</p>
          <div className="ml-auto flex items-center gap-4">
            <LanguageSwitch />
            <p className="hidden text-right text-sm font-semibold sm:block">{user.username}<span className="block text-xs font-normal text-slate-500">Administrator</span></p>
            <button onClick={onLogout} aria-label="Log out"><LogOut size={19} /></button>
          </div>
        </header>
        <main id="main" className="mx-auto max-w-7xl space-y-5 p-4 md:p-8">
          <ErrorBoundary resetKey={pathname}>
            <Suspense fallback={<Skeleton />}>
              <Routes>
                <Route path="/admin/dashboard" element={<Overview user={user} />} />
                <Route path="/admin/analytics" element={<Analytics />} />
                <Route path="/admin/users" element={<UserList />} />
                <Route path="/admin/users/:id" element={<UserDetail currentUser={user} />} />
                <Route path="/admin/businesses" element={<BusinessList />} />
                <Route path="/admin/businesses/:id" element={<BusinessDetail />} />
                <Route path="/admin/data-management" element={<DataManagement />} />
                <Route path="/admin/activity-logs" element={<ActivityLogs />} />
                <Route path="/admin/settings" element={<SettingsPage user={user} setUser={setUser} />} />
                {/* Includes "/", "/dashboard" and every business-owner address. */}
                <Route path="*" element={<Navigate to="/admin/dashboard" replace />} />
              </Routes>
            </Suspense>
          </ErrorBoundary>
          <Credit className="pt-6 text-center text-xs text-slate-600 no-print" />
        </main>
      </div>
    </div>
  );
}
