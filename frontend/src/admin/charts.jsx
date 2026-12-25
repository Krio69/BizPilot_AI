import React, { useState } from 'react';
import { Bar, Doughnut, Line } from 'react-chartjs-2';
import { ArcElement, BarElement, CategoryScale, Chart, Legend, LineElement, LinearScale, PointElement, Tooltip } from 'chart.js';
import { useFetch } from '../components/ui';
import { Loaded, Table } from './common';

Chart.register(ArcElement, BarElement, CategoryScale, Legend, LineElement, LinearScale, PointElement, Tooltip);

// Categorical slots in fixed order (colour-blind checked); grey is reserved for "All others".
const SERIES = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac'];
const colours = (rows) => rows.map((r, i) => (r.name === 'All others' ? '#94a3b8' : SERIES[i % SERIES.length]));
const BASE = { maintainAspectRatio: false, animation: false };
const COUNT_AXIS = { beginAtZero: true, ticks: { precision: 0 }, grid: { color: '#e2e8f0' } };

/** A chart with its title, filters, empty state and the same numbers as a table. */
function ChartCard({ title, empty, columns, rows, filters, children }) {
  return (
    <section className="card" aria-label={title}>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><h2 className="!text-base">{title}</h2>{filters}</div>
      {empty ? <p className="py-16 text-center text-sm text-slate-500">No data available yet.</p> : (
        <>
          <div className="relative h-64">{children}</div>
          <details className="mt-3 text-sm"><summary className="cursor-pointer text-slate-600">Show as table</summary><Table columns={columns} rows={rows} /></details>
        </>
      )}
    </section>
  );
}

const NAME_COUNT = [{ key: 'name', title: 'Name' }, { key: 'count', title: 'Count' }];

function CountBars({ title, rows, filters }) {
  return (
    <ChartCard title={title} empty={!rows.length} rows={rows} columns={NAME_COUNT} filters={filters}>
      <Bar aria-label={title} role="img" options={{ ...BASE, indexAxis: 'y', plugins: { legend: { display: false } }, scales: { x: COUNT_AXIS, y: { grid: { display: false } } } }}
        data={{ labels: rows.map((r) => r.name), datasets: [{ label: 'Count', data: rows.map((r) => r.count), backgroundColor: SERIES[0], borderRadius: 4, maxBarThickness: 22 }] }} />
    </ChartCard>
  );
}

function Share({ title, rows }) {
  return (
    <ChartCard title={title} empty={!rows.length} rows={rows} columns={NAME_COUNT}>
      <Doughnut aria-label={title} role="img" options={{ ...BASE, plugins: { legend: { position: 'bottom' } } }}
        data={{ labels: rows.map((r) => `${r.name} (${r.count})`), datasets: [{ data: rows.map((r) => r.count), backgroundColor: colours(rows), borderColor: '#fff', borderWidth: 2 }] }} />
    </ChartCard>
  );
}

const PERIODS = [['day', 'Daily'], ['week', 'Weekly'], ['month', 'Monthly']];

export function UserGrowth() {
  const [period, setPeriod] = useState('day');
  const [measure, setMeasure] = useState('new');
  const query = useFetch('admin/dashboard/user-growth/', { period });
  const title = 'User growth';
  const filters = (
    <div className="flex gap-2">
      <select className="!w-auto !py-1.5" aria-label="Growth period" value={period} onChange={(e) => setPeriod(e.target.value)}>{PERIODS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>
      <select className="!w-auto !py-1.5" aria-label="Growth measure" value={measure} onChange={(e) => setMeasure(e.target.value)}><option value="new">New registrations</option><option value="total">Total users</option></select>
    </div>
  );
  return (
    <Loaded query={query}>{(data) => (
      <ChartCard title={title} filters={filters} empty={!data.points.some((p) => p.total)}
        rows={data.points} columns={[{ key: 'start', title: 'Period starting' }, { key: 'new', title: 'New' }, { key: 'total', title: 'Total' }]}>
        <Line aria-label={title} role="img" options={{ ...BASE, interaction: { mode: 'index', intersect: false }, plugins: { legend: { display: false } }, scales: { y: COUNT_AXIS, x: { grid: { display: false } } } }}
          data={{ labels: data.points.map((p) => p.start), datasets: [{ label: measure === 'new' ? 'New registrations' : 'Total users', data: data.points.map((p) => p[measure]), borderColor: SERIES[0], backgroundColor: SERIES[0], borderWidth: 2, pointRadius: 3 }] }} />
      </ChartCard>
    )}</Loaded>
  );
}

export function UserDistribution() {
  const query = useFetch('admin/dashboard/user-distribution/');
  return <Loaded query={query}>{(rows) => <Share title="Users by role" rows={rows} />}</Loaded>;
}

const PLACES = [['district', 'District'], ['province', 'Province'], ['municipality', 'Municipality']];

export function BusinessCharts({ withTypes }) {
  const query = useFetch('admin/dashboard/business-distribution/');
  const [level, setLevel] = useState('district');
  return (
    <Loaded query={query}>{(data) => (
      <>
        <CountBars title="Businesses by industry" rows={data.industry} />
        <CountBars title="Businesses by location" rows={data[level]} filters={(
          <select className="!w-auto !py-1.5" aria-label="Location level" value={level} onChange={(e) => setLevel(e.target.value)}>{PLACES.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>
        )} />
        {withTypes && <Share title="Business types" rows={data.business_type} />}
      </>
    )}</Loaded>
  );
}

export function PlatformActivity() {
  const query = useFetch('admin/dashboard/platform-activity/');
  return <Loaded query={query}>{(rows) => <CountBars title="Platform activity (all time)" rows={rows} />}</Loaded>;
}
