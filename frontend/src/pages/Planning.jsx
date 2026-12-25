import React, { useEffect, useState } from 'react';
import { api, fieldErrors, label, list, money } from '../api';
import { Empty, Fields, Header, State, useFetch, useList, useUI } from '../components/ui';
import Records from './Records';
import PriceList from './PriceList';

const num = (key, text) => ({ key, label: text, type: 'number' });
const area = (key, text) => ({ key, label: text, type: 'textarea' });
const CATEGORIES = ['Operating', 'Assets and equipment', 'Premises and infrastructure', 'Technology', 'Marketing and sales', 'Transport and logistics', 'Legal and professional', 'Employee benefits', 'Utilities', 'Expansion', 'Startup'];

/** One record per business (premises, financial assumptions). */
function Single({ title, url, business, fields, onSaved, transform }) {
  const query = useFetch(url, { business: business.id });
  const [values, setValues] = useState({});
  const [errors, setErrors] = useState({});
  const { toast, fail } = useUI();
  useEffect(() => { if (query.data) { const row = list(query.data)[0] || {}; setValues(transform ? transform.load(row) : row); } }, [query.data]);

  async function submit(e) {
    e.preventDefault();
    let payload = { ...values, business: business.id };
    fields.forEach((f) => { if (f.type === 'number' && payload[f.key] === '') payload[f.key] = 0; });
    if (transform) payload = transform.save(payload);
    try {
      await api[values.id ? 'patch' : 'post'](url + (values.id ? `${values.id}/` : ''), payload);
      setErrors({});
      toast('Saved and recalculated');
      query.reload();
      onSaved?.();
    } catch (err) { setErrors(fieldErrors(err)); fail(err); }
  }

  return (
    <State {...query}>
      <form className="card" onSubmit={submit}>
        <h2 className="mb-4">{title}</h2>
        <Fields fields={fields} values={values} onChange={setValues} errors={errors} />
        <button className="btn mt-5">Save and recalculate</button>
      </form>
    </State>
  );
}

export function References({ kind, business }) {
  const query = useList('references/', { kind, business: business.id });
  const items = query.data || [];
  return (
    <div className="card">
      <h2 className="mb-1">Approved reference records</h2>
      <p className="text-xs text-slate-500 mb-3">Records marked “confirm” come from secondary or market sources and are not official confirmation.</p>
      <State {...query}>
        {!items.length ? <Empty>Data unavailable. Requires verification with the relevant authority.</Empty> : items.map((r) => (
          <div className="border-t py-3" key={r.id}>
            <div className="flex flex-wrap justify-between gap-2"><b className="text-sm">{r.name}</b><span className="badge">{r.official ? 'Official source' : `${r.data_quality || 'Source'}: confirm`}</span></div>
            {r.description && <p className="text-sm text-slate-600 mt-1">{r.description}</p>}
            <p className="text-sm mt-1">{r.minimum === null ? 'Amount unavailable' : `${Number(r.minimum)}${r.maximum !== null && r.maximum !== r.minimum ? ` – ${Number(r.maximum)}` : ''} ${r.unit}`}</p>
            <p className="text-xs text-slate-500">{[r.authority, r.location, r.source].filter(Boolean).join(' · ')} · Reviewed {r.last_verified || 'not yet'}</p>
            {/^https?:\/\//.test(r.source_url) && <a href={r.source_url} target="_blank" rel="noopener noreferrer" className="text-teal-700 text-sm underline">Source link</a>}
          </div>
        ))}
      </State>
    </div>
  );
}

export function Costs({ business }) {
  const [version, setVersion] = useState(0);
  return (
    <>
      <Header title="Business costs" text="Your own quotes and estimates. These drive every calculation." />
      <Records key={version} title="Cost and expense items" url="expenses/" business={business}
        defaults={{ type: 'startup', quantity: 1, category: 'Startup', unit: 'item' }}
        fields={[
          { key: 'name', label: 'Item name', required: true }, { key: 'category', label: 'Category', type: 'select', options: CATEGORIES, required: true },
          { key: 'type', label: 'Cost timing (startup or monthly)', type: 'select', options: ['startup', 'monthly'], required: true }, { key: 'unit', label: 'Unit' },
          num('minimum', 'Low unit cost (NPR)'), num('typical', 'Typical unit cost (optional)'), num('maximum', 'High unit cost (NPR)'), num('quantity', 'Quantity'),
          area('description', 'Description'),
        ]}
        columns={[['name', 'Item'], ['category', 'Category'], ['type', 'Timing'], ['quantity', 'Qty'], ['minimum', 'Low', 'money'], ['maximum', 'High', 'money'], ['source', 'Source']]} />
      <PriceList business={business} onAdded={() => setVersion((v) => v + 1)} />
    </>
  );
}

export function Staff({ business }) {
  return (
    <>
      <Header title="Employment planning" text="Salary figures are your assumptions. Statutory rules appear separately, only when approved." />
      <Records title="Staffing plan" url="staff/" business={business} defaults={{ count: 1 }}
        fields={[{ key: 'position', label: 'Job position', required: true }, num('count', 'Number of employees'), num('monthly_salary', 'Monthly salary each (NPR)'), num('benefits', 'Benefits and employer contributions each'), num('overtime', 'Overtime each'), area('note', 'Working hours, leave and other notes')]}
        columns={[['position', 'Position'], ['count', 'Count'], ['monthly_salary', 'Salary', 'money'], ['benefits', 'Benefits', 'money'], ['overtime', 'Overtime', 'money']]} />
      <References kind="Employment_rules" business={business} />
    </>
  );
}

export function Premises({ business }) {
  return (
    <>
      <Header title="Premises" text={business.premises_type === 'owned' ? 'Marked as owned: rent and deposit are excluded from totals.' : 'Rent, deposit and running costs are your assumptions.'} />
      <Single title="Premises and rent assumptions" url="premises/" business={business}
        fields={[num('monthly_rent', 'Monthly rent'), num('deposit_months', 'Security deposit (months)'), num('utilities', 'Utilities per month'), num('maintenance', 'Maintenance per month'), num('rental_tax', 'Rental tax per month (your figure, NPR)'), num('annual_increase_percent', 'Annual rent increase assumption (%)'), area('notes', 'Location and infrastructure notes')]} />
      <References kind="Premises_rules" business={business} />
    </>
  );
}

const revenueRange = {
  load: (row) => ({ ...row, revenue_low: row.assumptions?.revenue_low ?? '', revenue_high: row.assumptions?.revenue_high ?? '' }),
  save: ({ revenue_low, revenue_high, ...row }) => ({ ...row, assumptions: { ...row.assumptions, revenue_low, revenue_high } }),
};

export function Finance({ business }) {
  const summary = useFetch(`businesses/${business.id}/summary/`);
  const s = summary.data;
  const keys = ['startup_min', 'startup_expected', 'startup_max', 'startup_with_contingency', 'monthly_min', 'monthly_expected', 'monthly_max', 'salary', 'rent_and_utilities', 'funding_gap', 'profit', 'annual_profit_estimate', 'first_month_closing_cash', 'break_even_revenue'];
  return (
    <>
      <Header title="Financial planning" text="Change any assumption and save to recalculate. Nothing here is a guarantee." />
      <Single title="Assumptions" url="financial-plans/" business={business} onSaved={summary.reload} transform={revenueRange}
        fields={[num('revenue', 'Expected monthly revenue'), num('revenue_low', 'Low-case monthly revenue'), num('revenue_high', 'High-case monthly revenue'), num('variable_cost', 'Monthly variable costs'), num('contingency_percent', 'Startup contingency (%)'), num('opening_cash', 'Opening cash')]} />
      <State {...summary}>
        {s && (
          <>
            {s.warnings.map((w) => <p key={w} className="text-sm bg-amber-50 rounded-xl p-3">{w}</p>)}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              {keys.map((k) => <div className="card !p-4" key={k}><p className="text-xs text-slate-500">{label(k)}</p><p className="font-bold mt-1">{money(s[k])}</p></div>)}
            </div>
            <div className="card overflow-x-auto">
              <h2 className="mb-3">Scenarios</h2>
              <table className="w-full text-sm">
                <thead><tr className="text-left text-slate-500"><th>Scenario</th><th>Startup</th><th>Monthly cost</th><th>Revenue</th><th>Profit</th></tr></thead>
                <tbody>{Object.entries(s.scenarios).map(([name, x]) => <tr key={name} className="border-t"><td className="py-2">{label(name)}</td><td>{money(x.startup)}</td><td>{money(x.monthly_cost)}</td><td>{money(x.revenue)}</td><td>{money(x.profit)}</td></tr>)}</tbody>
              </table>
            </div>
            <div className="card"><h2>How it is calculated</h2>{Object.entries(s.formulae).map(([k, v]) => <p className="text-sm mt-2" key={k}><b>{label(k)}:</b> {v}</p>)}</div>
          </>
        )}
      </State>
    </>
  );
}

export function Compliance({ business }) {
  const [version, setVersion] = useState(0);
  const { toast, fail } = useUI();
  async function starter() {
    try {
      const { data } = await api.post(`businesses/${business.id}/starter-checklist/`);
      toast(data.created ? `${data.created} tasks added` : 'Checklist already up to date');
      setVersion((v) => v + 1);
    } catch (err) { fail(err); }
  }
  return (
    <>
      <Header title="Registration and compliance" text="Only approved records are shown. Missing information requires verification with the relevant authority.">
        <button className="btn" onClick={starter}>Build starter checklist</button>
      </Header>
      <Records key={version} title="Compliance checklist" url="tasks/" business={business}
        fields={[{ key: 'title', label: 'Task', required: true }, { key: 'due_date', label: 'Due date', type: 'date' }, { key: 'complete', label: 'Completed (true or false)', type: 'select', options: ['true', 'false'] }]}
        columns={[['title', 'Task'], ['due_date', 'Due'], ['complete', 'Done']]} />
      <References kind="Registration_fees" business={business} />
    </>
  );
}
