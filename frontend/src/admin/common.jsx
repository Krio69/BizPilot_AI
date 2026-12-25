import React from 'react';
import { State } from '../components/ui';

export const day = (value) => (value ? String(value).slice(0, 10) : '—');
export const moment = (value) => (value ? new Date(value).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' }) : '—');
export const ROLE_NAMES = { administrator: 'Administrator', entrepreneur: 'Entrepreneur', owner: 'Existing business owner' };

export function Skeleton() {
  return (
    <div className="card animate-pulse space-y-3" role="status" aria-label="Loading">
      <div className="h-4 w-1/3 rounded bg-slate-200" /><div className="h-24 rounded bg-slate-100" />
    </div>
  );
}

/** Skeleton while loading, message with retry on error. */
export function Loaded({ query, children }) {
  if (query.loading && !query.data) return <Skeleton />;
  return <State {...query}>{query.data ? children(query.data) : null}</State>;
}

export function Stat({ title, value, note }) {
  return (
    <div className="card !p-4">
      <p className="text-sm text-slate-500">{title}</p>
      <p className="mt-1 text-2xl font-bold">{value}</p>
      {note && <p className="mt-1 text-xs text-slate-500">{note}</p>}
    </div>
  );
}

export function Table({ columns, rows, empty = 'No data available yet.' }) {
  if (!rows.length) return <p className="py-6 text-center text-sm text-slate-500">{empty}</p>;
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Table">
      <table className="w-full text-sm">
        <thead><tr className="text-left text-slate-500">{columns.map((c) => <th key={c.key} className="py-2 pr-4 font-medium">{c.title}</th>)}</tr></thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={row.id ?? i} className="border-t">
              {columns.map((c) => <td key={c.key} className="py-2 pr-4 align-top">{c.render ? c.render(row) : (row[c.key] || row[c.key] === 0 ? row[c.key] : '—')}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Pager({ data, page, onPage }) {
  if (!data) return null;
  return (
    <div className="mt-3 flex items-center justify-between text-sm">
      <button className="ghost" disabled={!data.previous} onClick={() => onPage(page - 1)}>Previous</button>
      <span className="text-slate-500">{data.count} total · page {page}</span>
      <button className="ghost" disabled={!data.next} onClick={() => onPage(page + 1)}>Next</button>
    </div>
  );
}

export const ACTIVITY_COLUMNS = [
  { key: 'user', title: 'User' }, { key: 'type', title: 'Activity' }, { key: 'business', title: 'Business' },
  { key: 'at', title: 'Date and time', render: (r) => moment(r.at) }, { key: 'status', title: 'Status' },
];
