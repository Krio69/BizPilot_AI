import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { label } from '../api';
import { Header, useFetch } from '../components/ui';
import { Loaded, Pager, Table, day } from './common';

const INDUSTRIES = ['Hospitality', 'Trading and retail', 'Manufacturing', 'IT and software', 'Consulting', 'Agriculture', 'Education', 'Health', 'Tourism', 'Other'];
const PROVINCES = ['Koshi', 'Madhesh', 'Bagmati', 'Gandaki', 'Lumbini', 'Karnali', 'Sudurpashchim'];
const STAGES = { new: 'New business', existing: 'Existing business' };

export function BusinessList() {
  const [filter, setFilter] = useState({ search: '', industry: '', province: '', stage: '', setup: '', page: 1 });
  const query = useFetch('admin/businesses/', Object.fromEntries(Object.entries(filter).filter(([, v]) => v)));
  const bind = (key) => ({ value: filter[key], onChange: (e) => setFilter({ ...filter, page: 1, [key]: e.target.value }) });
  const options = (items) => items.map((i) => <option key={i} value={i}>{i}</option>);
  return (
    <>
      <Header title="Business management" text="All businesses registered on the platform (view only)." />
      <div className="card">
        <div className="mb-3 grid gap-3 md:grid-cols-5">
          <input aria-label="Search businesses" placeholder="Name, owner, type or district" {...bind('search')} />
          <select aria-label="Industry" {...bind('industry')}><option value="">All industries</option>{options(INDUSTRIES)}</select>
          <select aria-label="Province" {...bind('province')}><option value="">All provinces</option>{options(PROVINCES)}</select>
          <select aria-label="Journey" {...bind('stage')}><option value="">New and existing</option>{Object.entries(STAGES).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>
          <select aria-label="Setup status" {...bind('setup')}><option value="">Any setup status</option><option value="completed">Completed</option><option value="incomplete">Not completed</option></select>
        </div>
        <Loaded query={query}>{(data) => (
          <>
            <Table empty="No businesses match." rows={data.results} columns={[
              { key: 'name', title: 'Business', render: (b) => <Link className="font-semibold text-teal-700 underline" to={`/admin/businesses/${b.id}`}>{b.name}</Link> },
              { key: 'owner', title: 'Owner', render: (b) => <Link className="underline" to={`/admin/users/${b.owner_id}`}>{b.owner}</Link> },
              { key: 'industry', title: 'Industry' }, { key: 'business_type', title: 'Type' }, { key: 'location', title: 'Location' },
              { key: 'created_at', title: 'Created', render: (b) => day(b.created_at) }, { key: 'setup_status', title: 'Setup' },
            ]} />
            <Pager data={data} page={filter.page} onPage={(page) => setFilter({ ...filter, page })} />
          </>
        )}</Loaded>
      </div>
    </>
  );
}

export function BusinessDetail() {
  const { id } = useParams();
  const query = useFetch(`admin/businesses/${id}/`);
  return (
    <>
      <Link className="text-sm text-teal-700 underline" to="/admin/businesses">← All businesses</Link>
      <Loaded query={query}>{(b) => (
        <>
          <Header title={b.name} text={`Owned by ${b.owner} · ${STAGES[b.stage]} · created ${day(b.created_at)}`} />
          <div className="card">
            <dl className="grid grid-cols-2 gap-y-2 text-sm md:grid-cols-4">
              {[['Industry', b.industry], ['Type', b.business_type], ['Legal structure', b.legal_structure], ['Location', b.location],
                ['Premises', b.premises_type], ['Employees', b.expected_employees], ['Setup', `${b.setup_status} (${b.setup_progress}%)`], ['Objectives', b.objectives],
                ...Object.entries(b.counts).map(([k, v]) => [label(k), v])].map(([term, value]) => (
                  <div key={term}><dt className="text-slate-500">{term}</dt><dd className="font-medium">{value || value === 0 ? value : '—'}</dd></div>
              ))}
            </dl>
          </div>
        </>
      )}</Loaded>
    </>
  );
}
