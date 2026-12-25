import React, { useEffect, useState } from 'react';
import { Download, Printer, Trash2 } from 'lucide-react';
import { api, download, list } from '../api';
import { Empty, Header, State, useFetch, useUI } from '../components/ui';

const SOURCES = { user: 'Your information', calculated: 'Calculated', verified: 'Approved references', ai: 'AI suggestion', suggestion: 'Rule-based suggestion', edited: 'Edited by you' };

export default function Reports({ business }) {
  const versions = useFetch(`businesses/${business.id}/reports/`);
  const [report, setReport] = useState(null);
  const [includeAI, setIncludeAI] = useState(false);
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const { toast, fail, confirm } = useUI();

  const open = async (id) => {
    if (dirty && !(await confirm('Discard unsaved changes?'))) return;
    try { setReport((await api.get(`reports/${id}/`)).data); setDirty(false); } catch (err) { fail(err); }
  };
  useEffect(() => { if (!report && versions.data?.length) open(versions.data[0].id); }, [versions.data]);

  async function generate() {
    setBusy(true);
    try {
      const { data } = await api.post(`businesses/${business.id}/reports/`, { include_ai: includeAI }, { timeout: 90000 });
      setReport(data);
      setDirty(false);
      versions.reload();
      toast(data.notice || `Version ${data.version} generated`, Boolean(data.notice));
    } catch (err) { fail(err); } finally { setBusy(false); }
  }

  async function save() {
    try {
      setReport((await api.patch(`reports/${report.id}/`, { sections: report.sections.map(({ id, body }) => ({ id, body })) })).data);
      setDirty(false);
      toast('Report saved');
      return true;
    } catch (err) { fail(err); return false; }
  }

  async function pdf() {
    if (dirty && !(await save())) return;
    try { await download(`reports/${report.id}/report.pdf`, `BizPilot-report-v${report.version}.pdf`); } catch (err) { fail(err); }
  }

  async function remove() {
    if (!(await confirm(`Delete report version ${report.version}?`))) return;
    try { await api.delete(`reports/${report.id}/`); setReport(null); setDirty(false); versions.reload(); } catch (err) { fail(err); }
  }

  const edit = (id, body) => { setDirty(true); setReport({ ...report, sections: report.sections.map((s) => (s.id === id ? { ...s, body } : s)) }); };

  return (
    <>
      <Header title={business.stage === 'new' ? 'Business startup and feasibility report' : 'Business performance and growth report'} text="Generate, edit, save and download. Regenerating creates a new version and keeps the old ones.">
        <label className="flex items-center gap-2 normal-case font-normal text-sm"><input type="checkbox" className="!w-auto" checked={includeAI} onChange={(e) => setIncludeAI(e.target.checked)} />Include AI recommendations</label>
        <button className="btn" disabled={busy} onClick={generate}>{busy ? 'Generating…' : versions.data?.length ? 'Regenerate' : 'Generate report'}</button>
      </Header>
      <State {...versions}>
        {!list(versions.data).length && !report && <div className="card"><Empty>No report yet. Complete the guided setup, then generate one.</Empty></div>}
        {list(versions.data).length > 0 && (
          <div className="flex flex-wrap gap-2 no-print" aria-label="Report versions">
            {versions.data.map((v) => <button key={v.id} className={report?.id === v.id ? 'btn' : 'ghost border'} onClick={() => open(v.id)}>v{v.version} · {v.created_at.slice(0, 10)}</button>)}
          </div>
        )}
      </State>
      {report && (
        <article className="card">
          <div className="flex flex-wrap justify-between gap-2 mb-4">
            <div><h2>{report.title}</h2><p className="text-sm text-slate-500">{business.name} · Version {report.version}{dirty ? ' · Unsaved changes' : ''}</p></div>
            <div className="flex gap-2 no-print">
              <button className="btn" disabled={!dirty} onClick={save}>Save</button>
              <button className="ghost border" onClick={pdf}><Download size={16} className="inline" /> PDF</button>
              <button className="ghost border" onClick={() => window.print()} aria-label="Print"><Printer size={16} /></button>
              <button className="ghost text-rose-600" onClick={remove} aria-label="Delete version"><Trash2 size={16} /></button>
            </div>
          </div>
          <p className="text-xs bg-amber-50 rounded-xl p-3 mb-4">Planning aid only. Figures come from your inputs and are not audited or guaranteed. Verify legal and tax matters with the relevant authority.</p>
          {report.sections.map((s, i) => (
            <section key={s.id} className="mb-6">
              <div className="flex justify-between gap-2 items-center"><h2 className="!text-base" id={`h-${s.id}`}>{i + 1}. {s.title}</h2><span className="badge">{SOURCES[s.source]}{s.original_source && ` (was: ${SOURCES[s.original_source]})`}</span></div>
              <textarea className="mt-2 no-print" aria-labelledby={`h-${s.id}`} rows={Math.min(10, Math.max(2, s.body.split('\n').length + 1))} value={s.body} onChange={(e) => edit(s.id, e.target.value)} />
              <p className="print-only whitespace-pre-wrap text-sm" data-no-translate>{s.body}</p>
              {s.table && (
                <div className="overflow-x-auto mt-2"><table className="w-full text-xs border">
                  <thead className="bg-slate-100"><tr>{s.table.columns.map((c) => <th key={c} className="text-left p-2">{c}</th>)}</tr></thead>
                  <tbody>{s.table.rows.map((row, r) => <tr key={r} className="border-t">{row.map((c, j) => <td key={j} className="p-2 break-all">{c}</td>)}</tr>)}</tbody>
                </table></div>
              )}
            </section>
          ))}
        </article>
      )}
    </>
  );
}
