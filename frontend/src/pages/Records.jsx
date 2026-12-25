import React, { useState } from 'react';
import { Pencil, Plus, Trash2 } from 'lucide-react';
import { api, fieldErrors, money } from '../api';
import { Empty, Fields, State, useList, useUI } from '../components/ui';

/** Searchable add/edit/delete table for business-scoped records. */
export default function Records({ title, url, business, fields, columns, defaults = {}, onChanged }) {
  const query = useList(url, { business: business.id });
  const [draft, setDraft] = useState(null);
  const [search, setSearch] = useState('');
  const [errors, setErrors] = useState({});
  const edit = (row) => { setErrors({}); setDraft(row); };
  const { toast, fail, confirm } = useUI();
  const rows = query.data || [];
  const shown = rows.filter((r) => fields.some((f) => String(r[f.key] ?? '').toLowerCase().includes(search.toLowerCase())));

  const changed = () => { query.reload(); onChanged?.(); };

  async function submit(e) {
    e.preventDefault();
    const payload = { ...draft, business: business.id };
    fields.forEach((f) => {
      if (['number', 'date'].includes(f.type) && payload[f.key] === '') {
        if (['typical', 'due_date'].includes(f.key)) payload[f.key] = null;
        else delete payload[f.key];
      }
    });
    try {
      await api[draft.id ? 'patch' : 'post'](url + (draft.id ? `${draft.id}/` : ''), payload);
      edit(null);
      toast('Saved');
      changed();
    } catch (err) { setErrors(fieldErrors(err)); fail(err); }
  }

  async function remove(row) {
    if (!(await confirm('Delete this entry? This cannot be undone.'))) return;
    try { await api.delete(`${url}${row.id}/`); toast('Deleted'); changed(); } catch (err) { fail(err); }
  }

  return (
    <div className="card">
      <div className="flex flex-wrap justify-between items-center gap-3 mb-4">
        <h2>{title}</h2>
        <button className="btn" onClick={() => edit({ ...defaults })}><Plus size={16} />Add</button>
      </div>
      {draft && (
        <form onSubmit={submit} className="mb-5 bg-slate-50 rounded-xl p-4 border">
          <Fields fields={fields} values={draft} onChange={setDraft} errors={errors} />
          <div className="mt-4 flex justify-end gap-2"><button type="button" className="ghost" onClick={() => edit(null)}>Cancel</button><button className="btn">Save</button></div>
        </form>
      )}
      <State {...query}>
        {rows.length > 0 && <input aria-label={`Search ${title}`} placeholder="Search" className="mb-3" value={search} onChange={(e) => setSearch(e.target.value)} />}
        {!rows.length ? <Empty>No records yet.</Empty> : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr className="text-left text-slate-500">{columns.map(([key, name]) => <th key={key} className="py-2 pr-3">{name}</th>)}<th><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>
                {shown.map((row) => (
                  <tr key={row.id} className="border-t">
                    {columns.map(([key, , kind]) => <td key={key} className="py-2 pr-3">{kind === 'money' ? money(row[key]) : typeof row[key] === 'boolean' ? (row[key] ? 'Yes' : 'No') : row[key] || '—'}</td>)}
                    <td className="text-right whitespace-nowrap">
                      <button className="ghost !px-2" aria-label="Edit" onClick={() => edit(row)}><Pencil size={16} /></button>
                      <button className="ghost !px-2 text-rose-600" aria-label="Delete" onClick={() => remove(row)}><Trash2 size={16} /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </State>
    </div>
  );
}
