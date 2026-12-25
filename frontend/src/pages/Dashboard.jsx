import React from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, ArrowRight, CheckCircle2, Circle } from 'lucide-react';
import { Bar } from 'react-chartjs-2';
import { BarElement, CategoryScale, Chart, Legend, LinearScale, Tooltip } from 'chart.js';
import { money, label } from '../api';
import { Header, State, useFetch } from '../components/ui';
import { t } from '../i18n/translate';

Chart.register(CategoryScale, LinearScale, BarElement, Tooltip, Legend);

const PAGES = { onboarding: '/setup', costs: '/costs', finance: '/finance', reports: '/reports', staff: '/staff', compliance: '/compliance', premises: '/premises', advisor: '/advisor' };

export default function Dashboard({ business, user }) {
  const query = useFetch(`businesses/${business.id}/dashboard/`);
  const board = query.data;
  const s = board?.summary;
  const existing = business.stage === 'existing';
  const known = (value) => (Number(value) ? money(value) : 'Not entered');
  const described = [business.name, business.business_type, business.industry || 'Industry not set', business.district || 'Location not set'];

  return (
    <State {...query}>
      {board && (
        <>
          <Header title={`Welcome, ${user.first_name || user.username}`} text={described.filter(Boolean).join(' · ')}>
            <Link className="ghost border" to="/advisor">Ask the advisor</Link>
            <Link className="btn" to="/reports">{existing ? 'Performance report' : 'Startup report'}</Link>
          </Header>

          {!board.setup.completed && (
            <div className="rounded-2xl border border-teal-200 bg-teal-50 p-4" role="note">
              <h2 className="!text-base">Complete your business profile</h2>
              <p className="mt-1 text-sm">The guided setup is {board.setup.progress}% answered. Your roadmap and recommendations improve with each answer.</p>
              <Link className="btn mt-3" to="/setup">Continue guided setup</Link>
            </div>
          )}

          <div className={`grid gap-4 sm:grid-cols-2 ${existing ? 'xl:grid-cols-4' : 'xl:grid-cols-3'}`}>
            {(existing
              ? [['Monthly revenue', known(s.revenue)], ['Monthly expenses', known(s.monthly_max)], ['Estimated monthly profit', Number(s.revenue) ? money(s.profit) : 'Needs revenue'], ['Employees', business.expected_employees]]
              : [['Estimated startup investment', known(s.startup_with_contingency)], ['Monthly operating costs', known(s.monthly_max)], ['Estimated monthly revenue', known(s.revenue)], ['Available capital', known(s.available_capital)], ['Funding gap', Number(s.startup_with_contingency) ? money(s.funding_gap) : 'Needs costs'], ['Estimated monthly profit', Number(s.revenue) ? money(s.profit) : 'Needs revenue']]
            ).map(([title, value]) => (
              <div className="card" key={title}><p className="text-slate-500 text-sm">{title}</p><p className="mt-2 text-2xl font-bold">{value}</p><p className="text-xs text-slate-500 mt-1">From your inputs</p></div>
            ))}
          </div>

          {board.warnings.length > 0 && (
            <div className="rounded-2xl bg-amber-50 border border-amber-200 p-4" role="note">
              <h2 className="flex items-center gap-2 !text-base"><AlertTriangle size={18} />Important warnings</h2>
              {board.warnings.map((w) => <p key={w} className="text-sm mt-1">{w}</p>)}
            </div>
          )}

          <div className="grid md:grid-cols-2 gap-5">
            <div className="card">
              <h2>{existing ? 'Improvement steps' : 'Startup roadmap'}</h2>
              <p className="text-sm text-slate-500 mb-3">{board.progress}% complete · Monthly expenses {known(s.monthly_max)} · Break-even {s.break_even_revenue ? money(s.break_even_revenue) : 'unavailable'}</p>
              {board.roadmap.map((step) => (
                <Link key={step.key} to={PAGES[step.page]} className="flex gap-3 border-b py-3 text-sm hover:text-teal-700">
                  {step.done ? <CheckCircle2 size={18} className="text-teal-600 shrink-0" aria-label="Done" /> : <Circle size={18} className="text-slate-400 shrink-0" aria-label="To do" />}
                  <span className="flex-1"><b>{step.title}</b><span className="block text-slate-500">{step.detail}</span></span>
                  <ArrowRight size={16} />
                </Link>
              ))}
            </div>
            <div className="space-y-5">
              {(board.observations.length > 0) && (
                <div className="card"><h2 className="mb-2">{existing ? 'Performance and risks' : 'Risks and findings'}</h2>
                  {board.observations.map((o) => <p key={o.text} className={`text-sm py-1 ${o.level === 'risk' ? 'text-rose-700' : ''}`}>{o.level === 'risk' ? 'Risk: ' : ''}{o.text}</p>)}
                </div>
              )}
              <div className="card">
                <h2 className="mb-2">Suggested actions</h2>
                <p className="text-xs text-slate-500 mb-2">General suggestions, not verified findings.</p>
                <ul className="list-disc pl-5 text-sm space-y-1">{board.recommendations.map((r) => <li key={r}>{r}</li>)}</ul>
              </div>
            </div>
          </div>

          <div className="grid md:grid-cols-3 gap-5">
            <div className="card">
              <h2>Registration and compliance</h2>
              {board.compliance.total ? (
                <>
                  <p className="mt-2 text-sm">{board.compliance.done} of {board.compliance.total} tasks done</p>
                  <progress className="mt-2 w-full" max={board.compliance.total} value={board.compliance.done} aria-label="Compliance progress" />
                </>
              ) : <p className="mt-2 text-sm text-slate-500">No compliance tasks yet.</p>}
              <Link className="mt-3 inline-block text-sm text-teal-700 underline" to="/compliance">Open checklist</Link>
            </div>
            <div className="card">
              <h2>Recent activity</h2>
              {board.activity.map((a) => <p key={`${a.at}${a.text}`} className="border-b py-2 text-sm">{a.text}<span className="block text-xs text-slate-500">{new Date(a.at).toLocaleDateString('en-GB', { dateStyle: 'medium' })}</span></p>)}
              {!board.activity.length && <p className="mt-2 text-sm text-slate-500">No activity yet.</p>}
            </div>
            <div className="card">
              <h2 className="mb-3">Quick actions</h2>
              <div className="flex flex-wrap gap-2">
                {[['/costs', 'Add a cost'], ['/finance', 'Plan finances'], ['/plan', 'Draft business plan'], ['/businesses', 'Edit business']].map(([to, text]) => <Link key={to} className="ghost border" to={to}>{text}</Link>)}
              </div>
            </div>
          </div>

          <div className="grid md:grid-cols-2 gap-5">
            <div className="card">
              <h2>Monthly cost breakdown</h2>
              {Object.keys(s.breakdown).length
                ? <Bar aria-label="Monthly cost breakdown chart" data={{ labels: Object.keys(s.breakdown).map((k) => t(label(k))), datasets: [{ label: 'NPR', data: Object.values(s.breakdown).map(Number), backgroundColor: '#23b79a' }] }} options={{ indexAxis: 'y', plugins: { legend: { display: false } } }} />
                : <p className="text-slate-500 text-sm mt-3">Add monthly costs to see this chart.</p>}
            </div>
            <div className="card">
              <h2>Scenarios</h2>
              {Number(s.revenue)
                ? <Bar aria-label="Scenario chart" data={{ labels: Object.keys(s.scenarios).map((k) => t(label(k))), datasets: [['Revenue', 'revenue', '#182b50'], ['Monthly cost', 'monthly_cost', '#f5b760'], ['Profit', 'profit', '#23b79a']].map(([name, key, colour]) => ({ label: t(name), backgroundColor: colour, data: Object.values(s.scenarios).map((x) => Number(x[key])) })) }} />
                : <p className="text-slate-500 text-sm mt-3">Add a revenue assumption to compare scenarios.</p>}
            </div>
          </div>
        </>
      )}
    </State>
  );
}
