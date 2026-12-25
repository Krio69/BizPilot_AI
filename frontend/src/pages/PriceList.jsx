import React, { useState } from 'react';
import { api } from '../api';
import { Empty, State, useList, useUI } from '../components/ui';

const amount = (value) => Number(value).toFixed(2);

/** Add startup costs from the administrator-approved price list. */
export default function PriceList({ business, onAdded }) {
  const query = useList('references/', { kind: 'Items', business: business.id });
  const [search, setSearch] = useState('');
  const { toast, fail } = useUI();
  const priced = (query.data || []).filter((r) => r.minimum !== null || r.maximum !== null);
  const matches = priced.filter((r) => `${r.name} ${r.category}`.toLowerCase().includes(search.toLowerCase()));

  async function add(record) {
    try {
      await api.post('expenses/', {
        business: business.id, reference: record.id, name: record.name.slice(0, 180),
        category: 'Assets and equipment', type: 'startup', quantity: 1, unit: (record.unit || 'item').slice(0, 40),
        minimum: amount(record.minimum ?? record.maximum), maximum: amount(record.maximum ?? record.minimum),
      });
      toast(`Added ${record.name}. Check the quantity and replace with your own quote when you have one.`);
      onAdded();
    } catch (err) { fail(err); }
  }

  return (
    <div className="card">
      <h2 className="mb-1">Approved price list</h2>
      <p className="text-xs text-slate-500 mb-3">Reviewed estimates, not quotations. Confirm prices with suppliers.</p>
      <State {...query}>
        {!priced.length ? <Empty>No approved price records yet. Enter your own quotes above.</Empty> : (
          <>
            <input aria-label="Search price list" placeholder="Search items, e.g. refrigerator" value={search} onChange={(e) => setSearch(e.target.value)} />
            {matches.slice(0, 15).map((r) => (
              <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 border-b py-2 text-sm">
                <span><b>{r.name}</b><span className="block text-slate-500">NPR {Number(r.minimum ?? r.maximum).toLocaleString('en-IN')} – {Number(r.maximum ?? r.minimum).toLocaleString('en-IN')} · {r.data_quality || 'confidence not stated'}</span></span>
                <button className="ghost border" onClick={() => add(r)} aria-label={`Add ${r.name}`}>Add</button>
              </div>
            ))}
            <p className="text-xs text-slate-500 mt-2">Showing {Math.min(15, matches.length)} of {matches.length}. Search to narrow the list.</p>
          </>
        )}
      </State>
    </div>
  );
}
