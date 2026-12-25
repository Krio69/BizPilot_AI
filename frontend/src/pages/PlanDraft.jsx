import React, { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { api, download, list } from '../api';
import { Empty, Header, State, useFetch, useUI } from '../components/ui';

export default function PlanDraft({ business }) {
  const query = useFetch('plans/', { business: business.id });
  const [plan, setPlan] = useState(null);
  const { toast, fail } = useUI();
  useEffect(() => { if (query.data) setPlan(list(query.data)[0] || null); }, [query.data]);

  const run = async (action, message) => {
    try { setPlan((await action()).data); toast(message); } catch (err) { fail(err); }
  };

  return (
    <>
      <Header title="Plan draft" text="A free-form business plan you write yourself. For the structured report, use Reports.">
        <button className="btn" onClick={() => run(() => api.post(`businesses/${business.id}/generate-plan/`), 'Draft updated')}>{plan ? 'Fill missing sections' : 'Create draft'}</button>
        {plan && <button className="ghost border" onClick={() => download(`businesses/${business.id}/plan.pdf`, 'BizPilot-Business-Plan.pdf').catch(fail)}><Download size={16} className="inline" /> PDF</button>}
      </Header>
      <State {...query}>
        <div className="card">
          {plan ? (
            <>
              {Object.entries(plan.sections).map(([key, value]) => (
                <div className="field mb-4" key={key}><label htmlFor={key}>{key}</label><textarea id={key} rows="3" value={value} onChange={(e) => setPlan({ ...plan, sections: { ...plan.sections, [key]: e.target.value } })} /></div>
              ))}
              <button className="btn" onClick={() => run(() => api.patch(`plans/${plan.id}/`, { sections: plan.sections }), 'Plan saved')}>Save changes</button>
            </>
          ) : <Empty>No draft yet.</Empty>}
        </div>
      </State>
    </>
  );
}
