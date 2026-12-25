import React from 'react';
import { Link } from 'react-router-dom';
import { Header, useFetch } from '../components/ui';
import { BusinessCharts, PlatformActivity, UserDistribution, UserGrowth } from './charts';
import { ACTIVITY_COLUMNS, Loaded, Stat, Table, moment } from './common';

function Statistics() {
  const query = useFetch('admin/dashboard/overview/');
  return (
    <Loaded query={query}>{(d) => (
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        <Stat title="Registered users" value={d.users.total} />
        <Stat title="Active users" value={d.users.active} note="Accounts that can sign in" />
        <Stat title="Inactive users" value={d.users.inactive} />
        <Stat title="Administrators" value={d.users.administrators} />
        <Stat title="Businesses" value={d.businesses} />
        <Stat title="New today" value={d.users.new_today} />
        <Stat title="New this week" value={d.users.new_week} note="Since Monday" />
        <Stat title="New this month" value={d.users.new_month} />
        <Stat title="Business plans" value={d.reports + d.plan_drafts} note={`${d.reports} reports, ${d.plan_drafts} drafts`} />
        <Stat title="Completed setups" value={d.completed_setups} />
      </div>
    )}</Loaded>
  );
}

function Pending() {
  const data = useFetch('admin/dashboard/data/');
  const system = useFetch('admin/dashboard/system/');
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <Loaded query={data}>{(d) => (
        <section className="card" aria-label="Pending approvals">
          <h2 className="!text-base">Pending approvals and data</h2>
          <p className="mt-2 text-3xl font-bold">{d.statuses['Pending Review']}</p>
          <p className="text-sm text-slate-500">reference records waiting for review, out of {d.total} imported</p>
          <p className="mt-2 text-sm">Approved {d.statuses.Approved} · Rejected {d.statuses.Rejected} · Expired {d.statuses.Expired}</p>
          {d.warnings.map((w) => <p key={w.text} className="mt-1 text-sm text-amber-800">{w.text}: {w.count}</p>)}
          <Link className="btn mt-3" to="/admin/data-management">Open data management</Link>
        </section>
      )}</Loaded>
      <Loaded query={system}>{(s) => (
        <section className="card text-sm" aria-label="System overview">
          <h2 className="!text-base">System overview</h2>
          <dl className="mt-2 grid grid-cols-2 gap-y-2">
            <dt className="text-slate-500">Database</dt><dd>{s.database} ({s.database_engine})</dd>
            <dt className="text-slate-500">Environment</dt><dd>{s.environment}</dd>
            <dt className="text-slate-500">Latest data import</dt><dd>{s.last_import ? moment(s.last_import) : 'None yet'}</dd>
            <dt className="text-slate-500">Deactivated accounts</dt><dd>{s.inactive_users}</dd>
            <dt className="text-slate-500">AI errors, 7 days</dt><dd>{s.ai_errors_7_days.length ? s.ai_errors_7_days.map((e) => `${e.outcome}: ${e.count}`).join(', ') : 'None recorded'}</dd>
          </dl>
          <p className="mt-2 text-xs text-slate-500">Other server errors are only in the server logs.</p>
        </section>
      )}</Loaded>
    </div>
  );
}

export function Overview({ user }) {
  const activity = useFetch('admin/dashboard/activity/', { limit: 10 });
  return (
    <>
      <Header title="Admin overview" text={`Signed in as ${user.first_name || user.username}. Platform-wide figures from the database.`} />
      <Statistics />
      <div className="grid gap-5 lg:grid-cols-2"><UserGrowth /><UserDistribution /><BusinessCharts /></div>
      <section className="card" aria-label="Recent platform activity">
        <div className="mb-2 flex justify-between gap-2"><h2 className="!text-base">Recent platform activity</h2><Link className="text-sm text-teal-700 underline" to="/admin/activity-logs">All activity</Link></div>
        <Loaded query={activity}>{(rows) => <Table columns={ACTIVITY_COLUMNS} rows={rows} />}</Loaded>
      </section>
      <Pending />
    </>
  );
}

export function Analytics() {
  return (
    <>
      <Header title="Analytics" text="Aggregated from stored records. Cost calculations are computed on demand and are not counted." />
      <div className="grid gap-5 lg:grid-cols-2"><UserGrowth /><UserDistribution /><BusinessCharts withTypes /><PlatformActivity /></div>
    </>
  );
}
