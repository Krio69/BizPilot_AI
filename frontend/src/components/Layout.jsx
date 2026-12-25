import React, { useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import {
  Bell, Bot, Building2, ChartNoAxesCombined, ClipboardList, FileText, LayoutDashboard,
  LogOut, MapPin, Menu, Settings, ShieldCheck, Users, Wallet, X, PenLine,
} from 'lucide-react';
import { useFetch } from './ui';
import Credit from './Credit';
import LanguageSwitch from './LanguageSwitch';

const NAV = [
  ['Your journey', [
    ['/dashboard', 'Dashboard', LayoutDashboard], ['/setup', 'Guided setup', ClipboardList],
    ['/advisor', 'AI Business Advisor', Bot], ['/reports', 'Reports', FileText],
  ]],
  ['Planning tools', [
    ['/costs', 'Business costs', Wallet], ['/finance', 'Financial planning', ChartNoAxesCombined],
    ['/staff', 'Employment planning', Users], ['/premises', 'Premises', MapPin],
    ['/compliance', 'Registration & compliance', ShieldCheck], ['/plan', 'Plan draft', PenLine],
  ]],
  ['Account', [['/businesses', 'My businesses', Building2], ['/settings', 'Settings', Settings]]],
];

export default function Layout({ user, businesses, selected, onSelect, onLogout, children }) {
  const [open, setOpen] = useState(false);
  const [showNotes, setShowNotes] = useState(false);
  const { pathname } = useLocation();
  const notes = useFetch('notifications/', { at: pathname });
  const unread = (notes.data || []).filter((n) => !n.read);

  return (
    <div className="min-h-screen lg:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:bg-white focus:p-2">Skip to content</a>
      <aside className={`${open ? 'block' : 'hidden'} lg:block lg:w-64 bg-navy text-white shrink-0 no-print`}>
        <div className="p-6 text-2xl font-extrabold">◆ BizPilot <span className="text-mint">AI</span></div>
        <nav className="px-3 pb-6 space-y-4" aria-label="Main">
          {NAV.map(([title, items]) => (
            <div key={title}>
              <p className="px-4 text-xs text-slate-400 uppercase tracking-widest mb-1">{title}</p>
              {items.map(([to, name, Icon]) => (
                <NavLink key={to} to={to} onClick={() => setOpen(false)}
                  className={({ isActive }) => `flex items-center gap-3 rounded-lg px-4 py-2.5 text-sm ${isActive ? 'bg-teal-700 font-semibold' : 'text-slate-300 hover:bg-slate-700'}`}>
                  <Icon size={18} />{name}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
      </aside>
      <div className="flex-1 min-w-0">
        <header className="bg-white border-b px-4 md:px-8 py-3 flex items-center justify-between gap-3 no-print">
          <button className="lg:hidden" onClick={() => setOpen(!open)} aria-label="Toggle navigation" aria-expanded={open}>{open ? <X /> : <Menu />}</button>
          <select className="!w-56 max-w-[45vw]" aria-label="Active business" value={selected || ''} onChange={(e) => onSelect(e.target.value)}>
            {!businesses.length && <option value="">No business yet</option>}
            {businesses.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
          <div className="flex items-center gap-4 ml-auto">
            <LanguageSwitch />
            <div className="relative">
              <button onClick={() => setShowNotes(!showNotes)} aria-label={`Notifications, ${unread.length} unread`} className="relative">
                <Bell size={20} />
                {unread.length > 0 && <span className="absolute -top-2 -right-2 bg-rose-600 text-white text-xs rounded-full px-1.5">{unread.length}</span>}
              </button>
              {showNotes && (
                <div className="absolute right-0 mt-3 w-72 card !p-3 z-30 max-h-80 overflow-auto">
                  {(notes.data || []).map((n) => <p key={n.id} className="text-sm border-b py-2">{n.text}</p>)}
                  {!notes.data?.length && <p className="text-sm text-slate-500">No reminders.</p>}
                </div>
              )}
            </div>
            <div className="hidden sm:block text-right text-sm font-semibold">{user.username}<p className="text-xs text-slate-500 font-normal">{user.role}</p></div>
            <button onClick={onLogout} aria-label="Log out"><LogOut size={19} /></button>
          </div>
        </header>
        <main id="main" className="max-w-6xl mx-auto p-4 md:p-8 space-y-5">
          {children}
          <footer className="text-center text-slate-500 text-xs pt-6 no-print">
            BizPilot AI is a planning aid. Verify regulatory information with the relevant authority.{' '}
            <NavLink className="underline" to="/privacy">Privacy</NavLink> · <NavLink className="underline" to="/terms">Terms</NavLink>
            <Credit className="mt-1" />
          </footer>
        </main>
      </div>
    </div>
  );
}
