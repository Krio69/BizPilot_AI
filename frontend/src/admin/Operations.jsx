import React, { useState } from 'react';
import { Header, useFetch } from '../components/ui';
import { Audit, Import, Review } from '../pages/Admin';
import { ACTIVITY_COLUMNS, Loaded, Stat, Table, moment } from './common';

export function DataManagement() {
  const [tab, setTab] = useState('Review');
  const summary = useFetch('admin/dashboard/data/');
  const quality = useFetch('admin/quality/');
  return (
    <>
      <Header title="Data management" text="Excel imports, approval and data quality. Server-side permission checks apply to every action." />
      <Loaded query={summary}>{(d) => (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            <Stat title="Imported records" value={d.total} />
            {['Approved', 'Pending Review', 'Rejected', 'Expired'].map((s) => <Stat key={s} title={s} value={d.statuses[s]} />)}
          </div>
          <div className="card">
            <h2 className="mb-2 !text-base">Latest import batches</h2>
            <Table empty="No imports yet." rows={d.batches} columns={[{ key: 'id', title: 'Batch' }, { key: 'filename', title: 'File' }, { key: 'total_rows', title: 'Rows' }, { key: 'created_at', title: 'Imported', render: (b) => moment(b.created_at) }]} />
          </div>
        </>
      )}</Loaded>
      <div className="card">
        <h2 className="mb-2 !text-base">Data quality by worksheet</h2>
        <Loaded query={quality}>{(rows) => <Table rows={rows} columns={[['kind', 'Worksheet'], ['total', 'Total'], ['approved', 'Approved'], ['missing_source_url', 'No source link'], ['missing_amount', 'No amount'], ['flagged', 'Flagged'], ['stale', 'Stale']].map(([key, title]) => ({ key, title }))} />}</Loaded>
      </div>
      <div className="flex gap-2" role="tablist" aria-label="Data tools">
        {['Review', 'Import'].map((t) => <button key={t} role="tab" aria-selected={tab === t} className={tab === t ? 'btn' : 'ghost border'} onClick={() => setTab(t)}>{t}</button>)}
      </div>
      {tab === 'Review' ? <Review /> : <Import onImported={() => { summary.reload(); quality.reload(); }} />}
    </>
  );
}

export function ActivityLogs() {
  const [type, setType] = useState('');
  const activity = useFetch('admin/dashboard/activity/', { limit: 100 });
  return (
    <>
      <Header title="Activity logs" />
      <div className="card">
        <div className="mb-2 flex flex-wrap justify-between gap-2">
          <h2 className="!text-base">Platform activity (latest 100)</h2>
          <select className="!w-auto !py-1.5" aria-label="Activity type" value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">All activity</option>
            {[...new Set((activity.data || []).map((r) => r.type))].sort().map((t) => <option key={t}>{t}</option>)}
          </select>
        </div>
        <Loaded query={activity}>{(rows) => <Table columns={ACTIVITY_COLUMNS} rows={rows.filter((r) => !type || r.type === type)} />}</Loaded>
      </div>
      <h2 className="!text-base">Audit trail of administrative actions</h2>
      <Audit />
    </>
  );
}
