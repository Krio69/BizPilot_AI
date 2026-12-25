import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api';
import { Header, useFetch, useUI } from '../components/ui';
import { Loaded, Pager, ROLE_NAMES, Table, day, moment } from './common';

export function UserList() {
  const [filter, setFilter] = useState({ search: '', role: '', status: '', joined_from: '', joined_to: '', page: 1 });
  const query = useFetch('admin/users/', Object.fromEntries(Object.entries(filter).filter(([, v]) => v)));
  const change = (next) => setFilter({ ...filter, page: 1, ...next });
  const bind = (key) => ({ value: filter[key], onChange: (e) => change({ [key]: e.target.value }) });
  return (
    <>
      <Header title="User management" />
      <div className="card">
        <div className="mb-3 grid gap-3 md:grid-cols-5">
          <input aria-label="Search users" placeholder="Name, username or email" {...bind('search')} />
          <select aria-label="Role" {...bind('role')}><option value="">All roles</option>{Object.entries(ROLE_NAMES).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>
          <select aria-label="Account status" {...bind('status')}><option value="">Active and inactive</option><option value="active">Active</option><option value="inactive">Inactive</option></select>
          <input type="date" aria-label="Registered from" {...bind('joined_from')} />
          <input type="date" aria-label="Registered to" {...bind('joined_to')} />
        </div>
        <Loaded query={query}>{(data) => (
          <>
            <Table empty="No users match." rows={data.results} columns={[
              { key: 'username', title: 'User', render: (u) => <Link className="font-semibold text-teal-700 underline" to={`/admin/users/${u.id}`}>{u.username}</Link> },
              { key: 'email', title: 'Email' }, { key: 'role', title: 'Role', render: (u) => ROLE_NAMES[u.role] },
              { key: 'is_active', title: 'Status', render: (u) => (u.is_active ? 'Active' : 'Inactive') },
              { key: 'business_count', title: 'Businesses' },
              { key: 'date_joined', title: 'Registered', render: (u) => day(u.date_joined) },
              { key: 'last_login', title: 'Last login', render: (u) => day(u.last_login) },
            ]} />
            <Pager data={data} page={filter.page} onPage={(page) => setFilter({ ...filter, page })} />
          </>
        )}</Loaded>
      </div>
    </>
  );
}

export function UserDetail({ currentUser }) {
  const { id } = useParams();
  const query = useFetch(`admin/users/${id}/`);
  const { toast, fail, confirm } = useUI();

  async function update(change, question) {
    if (!(await confirm(question))) return;
    try { await api.patch(`admin/users/${id}/`, change); toast('Account updated'); query.reload(); } catch (err) { fail(err); }
  }

  return (
    <>
      <Link className="text-sm text-teal-700 underline" to="/admin/users">← All users</Link>
      <Loaded query={query}>{(u) => (
        <>
          <Header title={u.username} text={`${u.email || 'No email'} · ${ROLE_NAMES[u.role]} · ${u.is_active ? 'Active' : 'Inactive'}`} />
          <div className="card text-sm">
            <p>Registered {moment(u.date_joined)} · Last login {moment(u.last_login)} · Email {u.email_verified ? 'verified' : 'not verified'}</p>
            {u.id === currentUser.id ? <p className="mt-3 text-slate-500">This is your account. Another super-administrator must change its role or status.</p> : (
              <div className="mt-3 flex flex-wrap items-end gap-3">
                <button className="ghost border" onClick={() => update({ is_active: !u.is_active }, `${u.is_active ? 'Deactivate' : 'Reactivate'} ${u.username}?`)}>{u.is_active ? 'Deactivate account' : 'Reactivate account'}</button>
                <label className="normal-case">Role
                  <select className="mt-1" value={u.role} onChange={(e) => update({ role: e.target.value },
                    `Change ${u.username} to ${ROLE_NAMES[e.target.value]}?${e.target.value === 'administrator' ? ' They get full control of the platform and no longer see the business workspace.' : ''} They will be signed out.`)}>
                    {Object.entries(ROLE_NAMES).map(([v, t]) => <option key={v} value={v}>{t}</option>)}
                  </select>
                </label>
              </div>
            )}
          </div>
          <div className="card">
            <h2 className="mb-2 !text-base">Business profiles</h2>
            <Table empty="This user has no business profile." rows={u.businesses} columns={[
              { key: 'name', title: 'Business', render: (b) => <Link className="text-teal-700 underline" to={`/admin/businesses/${b.id}`}>{b.name}</Link> },
              { key: 'industry', title: 'Industry' }, { key: 'location', title: 'Location' },
              { key: 'setup_status', title: 'Setup' }, { key: 'setup_progress', title: 'Questions answered', render: (b) => `${b.setup_progress}%` },
            ]} />
          </div>
        </>
      )}</Loaded>
    </>
  );
}
