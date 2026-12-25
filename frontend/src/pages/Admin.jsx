// Data tools used by the administrator app (admin/Operations.jsx).
import React, { useState } from 'react';
import { api, fieldErrors, label, list } from '../api';
import { Empty, Header, State, useFetch, useUI } from '../components/ui';

const SHEETS = ['Items', 'Registration_fees', 'Employment_rules', 'Premises_rules'];
const STATUSES = ['Pending Review', 'Approved', 'Rejected', 'Expired'];

function Table({ columns, rows }) {
  if (!rows.length) return <Empty>Nothing to show.</Empty>;
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Records table"><table className="w-full text-sm">
      <thead><tr className="text-left text-slate-500">{columns.map((c) => <th key={c} className="py-2 pr-3">{label(c)}</th>)}</tr></thead>
      <tbody>{rows.map((row, i) => <tr key={row.id ?? i} className="border-t">{columns.map((c) => <td key={c} className="py-2 pr-3 align-top">{typeof row[c] === 'object' && row[c] !== null ? (React.isValidElement(row[c]) ? row[c] : JSON.stringify(row[c])) : String(row[c] ?? '—')}</td>)}</tr>)}</tbody>
    </table></div>
  );
}

export function Import({ onImported }) {
  const [file, setFile] = useState(null);
  const [sheets, setSheets] = useState(SHEETS);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [wrong, setWrong] = useState('');
  const batches = useFetch('batches/');
  const { toast, fail, confirm } = useUI();

  async function send(commit) {
    if (!file) return toast('Choose an Excel file first', true);
    if (commit && !(await confirm('Import new and changed rows into the review queue?'))) return;
    const form = new FormData();
    form.append('file', file);
    form.append('commit', String(commit));
    sheets.forEach((s) => form.append('sheets', s));
    setBusy(true);
    try {
      const { data } = await api.post('admin/import/', form, { timeout: 120000 });
      setResult(data);
      if (commit) { toast(`${data.imported} records added for review`); batches.reload(); onImported?.(); }
    } catch (err) { setWrong(fieldErrors(err).file || ''); fail(err); } finally { setBusy(false); }
  }

  return (
    <>
      <div className="card">
        <h2>Excel import</h2>
        <p className="text-sm text-slate-500 mt-1 mb-4">The workbook is not modified or stored. Nothing is approved automatically.</p>
        <input type="file" accept=".xlsx" aria-label="Workbook" aria-invalid={Boolean(wrong) || undefined} onChange={(e) => { setFile(e.target.files?.[0]); setResult(null); setWrong(''); }} />
        {wrong && <p className="text-sm text-rose-700">{wrong}</p>}
        <div className="flex flex-wrap gap-4 my-4">{SHEETS.map((s) => <label key={s} className="flex items-center gap-2 normal-case"><input type="checkbox" className="!w-auto" checked={sheets.includes(s)} onChange={(e) => setSheets(e.target.checked ? [...sheets, s] : sheets.filter((x) => x !== s))} />{s}</label>)}</div>
        <div className="flex gap-2"><button className="btn" disabled={busy} onClick={() => send(false)}>Preview</button><button className="ghost border" disabled={busy} onClick={() => send(true)}>Import to review queue</button></div>
        {result && (
          <div className="mt-4 text-sm">
            <p><b>{result.total}</b> rows: {result.new} new, {result.changed} changed, {result.unchanged} unchanged. {result.warning_count} warnings.</p>
            <div className="max-h-48 overflow-auto my-2" role="region" aria-label="Import warnings" tabIndex={0}>{result.warnings.map((w, i) => <p key={i} className="text-amber-700">{w}</p>)}</div>
            {result.preview && <Table columns={['worksheet', 'row_number', 'name', 'minimum', 'maximum', 'source_url']} rows={result.preview} />}
          </div>
        )}
      </div>
      <div className="card"><h2 className="mb-2">Import history</h2><State {...batches}><Table columns={['id', 'filename', 'total_rows', 'created_at']} rows={list(batches.data)} /></State></div>
    </>
  );
}

export function Review() {
  const [filter, setFilter] = useState({ status: 'Pending Review', kind: '', search: '', page: 1 });
  const [chosen, setChosen] = useState([]);
  const [comment, setComment] = useState('');
  const query = useFetch('references/', Object.fromEntries(Object.entries(filter).filter(([, v]) => v)));
  const rows = list(query.data);
  const { toast, fail, confirm } = useUI();
  const change = (next) => { setFilter({ ...filter, page: 1, ...next }); setChosen([]); };

  async function decide(status) {
    if (!(await confirm(`Mark ${chosen.length} record(s) as ${status}? Check each original source first.`))) return;
    try {
      const { data } = await api.post('admin/review/bulk/', { ids: chosen, status, comment });
      toast(`${data.updated} updated${data.skipped.length ? `, ${data.skipped.length} skipped: ${data.skipped[0].reason}` : ''}`, data.skipped.length > 0);
      setChosen([]);
      query.reload();
    } catch (err) { fail(err); }
  }

  return (
    <div className="card">
      <div className="grid md:grid-cols-3 gap-3 mb-3">
        <select aria-label="Status" value={filter.status} onChange={(e) => change({ status: e.target.value })}><option value="">All statuses</option>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select>
        <select aria-label="Worksheet" value={filter.kind} onChange={(e) => change({ kind: e.target.value })}><option value="">All worksheets</option>{SHEETS.map((s) => <option key={s}>{s}</option>)}</select>
        <input aria-label="Search records" placeholder="Search name or category" value={filter.search} onChange={(e) => change({ search: e.target.value })} />
      </div>
      <div className="flex flex-wrap gap-2 mb-3">
        <input className="!w-64" aria-label="Review comment" placeholder="Review comment" value={comment} onChange={(e) => setComment(e.target.value)} />
        <button className="btn" disabled={!chosen.length} onClick={() => decide('Approved')}>Approve</button>
        <button className="ghost border" disabled={!chosen.length} onClick={() => decide('Rejected')}>Reject</button>
        <button className="ghost border" disabled={!chosen.length} onClick={() => decide('Expired')}>Expire</button>
        <button className="ghost" onClick={() => setChosen(chosen.length === rows.length ? [] : rows.map((r) => r.id))}>Select page</button>
      </div>
      <State {...query}>
        <p className="text-sm text-slate-500">{query.data?.count ?? rows.length} records · {chosen.length} selected</p>
        {rows.map((r) => (
          <div key={r.id} className="border-t py-3 flex gap-3">
            <input type="checkbox" className="!w-auto self-start mt-1" aria-label={`Select ${r.name}`} checked={chosen.includes(r.id)} onChange={(e) => setChosen(e.target.checked ? [...chosen, r.id] : chosen.filter((i) => i !== r.id))} />
            <div className="flex-1 min-w-0">
              <div className="flex flex-wrap justify-between gap-2"><b className="text-sm">{r.name}</b><span className="badge">{r.status}</span></div>
              <p className="text-xs text-slate-500">{r.worksheet} row {r.row_number} · {r.minimum ?? '?'} – {r.maximum ?? '?'} {r.unit} · {r.data_quality || 'no confidence stated'} {r.review_flags && `· ${r.review_flags}`}</p>
              <p className="text-xs break-all">{r.source || 'No source'} {/^https?:\/\//.test(r.source_url) && <a className="text-teal-700 underline" href={r.source_url} target="_blank" rel="noopener noreferrer">{r.source_url}</a>}</p>
              <details className="text-xs text-slate-500"><summary>Original row{r.reviewer_comment && ` · Comment: ${r.reviewer_comment}`}</summary><pre className="whitespace-pre-wrap">{JSON.stringify(r.original, null, 1)}</pre></details>
            </div>
          </div>
        ))}
        {!rows.length && <Empty>No records match.</Empty>}
        <div className="flex justify-between mt-3">
          <button className="ghost" disabled={!query.data?.previous} onClick={() => change({ page: filter.page - 1 })}>Previous</button>
          <button className="ghost" disabled={!query.data?.next} onClick={() => change({ page: filter.page + 1 })}>Next</button>
        </div>
      </State>
    </div>
  );
}

export function Audit() {
  const query = useFetch('admin/audit/');
  return <div className="card"><State {...query}><Table columns={['created_at', 'actor', 'action', 'target', 'detail']} rows={query.data || []} /></State></div>;
}
