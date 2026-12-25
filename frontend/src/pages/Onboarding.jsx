import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Plus } from 'lucide-react';
import { api, errorText, fieldErrors } from '../api';
import { Fields, Header, State, useFetch, useUI } from '../components/ui';

export function StartBusiness({ user, onCreated }) {
  const [stage, setStage] = useState(user.role === 'owner' ? 'existing' : 'new');
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const { fail } = useUI();
  const navigate = useNavigate();

  async function submit(e) {
    e.preventDefault();
    try {
      const { data } = await api.post('businesses/', { name, stage });
      await onCreated(data.id);
      navigate('/setup');
    } catch (err) { setError(fieldErrors(err).name || ''); fail(err); }
  }

  return (
    <form className="card max-w-2xl mx-auto space-y-4" onSubmit={submit}>
      <div className="flex gap-2">
        {[['new', 'Start a new business'], ['existing', 'Improve my existing business']].map(([value, text]) => (
          <button type="button" key={value} aria-pressed={stage === value} className={stage === value ? 'btn' : 'ghost border'} onClick={() => setStage(value)}>{text}</button>
        ))}
      </div>
      <label htmlFor="start" className="block text-lg !normal-case !text-slate-800">
        {stage === 'new' ? 'What business are you thinking of starting?' : 'What business do you currently own, and what would you like to improve?'}
      </label>
      <input id="start" required maxLength="180" value={name} aria-invalid={Boolean(error) || undefined} onChange={(e) => { setName(e.target.value); setError(''); }}
        placeholder={stage === 'new' ? 'e.g. A café in Lalitpur' : 'Your business name'} />
      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
      <button className="btn">Begin guided questions <ArrowRight size={16} /></button>
    </form>
  );
}

export default function Onboarding({ business, onChanged }) {
  const url = business ? `businesses/${business.id}/questionnaire/` : null;
  const query = useFetch(url);
  const [answers, setAnswers] = useState({});
  const [page, setPage] = useState(0);
  const [error, setError] = useState('');
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const { toast } = useUI();
  const navigate = useNavigate();

  // Resume at the first group that still has an unanswered required question.
  useEffect(() => {
    if (!query.data) return;
    setAnswers(query.data.answers);
    const first = query.data.groups.findIndex((g) => g.questions.some((q) => query.data.missing_required.includes(q.key)));
    setPage(first < 0 ? 0 : first);
  }, [query.data?.journey, business?.id, !query.data]);

  /** Mark the rejected questions and open the first group that has one. */
  function markWrong(err) {
    const found = fieldErrors(err);
    const unanswered = err.response?.data?.missing || [];
    const groups = query.data.groups;
    groups.flatMap((g) => g.questions).filter((q) => unanswered.includes(q.label))
      .forEach((q) => { found[q.key] = 'This answer is required.'; });
    const first = groups.findIndex((g) => g.questions.some((q) => q.key in found));
    if (first >= 0) setPage(first);
    setErrors(found);
  }

  async function save(complete, nextPage) {
    setBusy(true);
    setError('');
    setErrors({});
    try {
      const { data } = await api.put(url, { answers, complete });
      query.setData(data);
      await onChanged();
      if (complete) { toast('Setup complete. Here is your workspace.'); navigate('/'); }
      else if (nextPage === null) toast('Progress saved. You can continue later.');
      else setPage(nextPage);
    } catch (err) {
      setError(errorText(err));
      markWrong(err);
    } finally { setBusy(false); }
  }

  return (
    <State {...query}>
      {query.data && (() => {
        const groups = query.data.groups;
        const group = groups[Math.min(page, groups.length - 1)];
        const visible = group.questions
          .filter((q) => Object.entries(q.show_if || {}).every(([k, v]) => String(answers[k] ?? '') === v))
          .map((q) => ({ ...q, required: false, label: q.required ? `${q.label} *` : q.label }));
        const last = page >= groups.length - 1;
        return (
          <>
            <Header title="Guided setup" text={`${query.data.journey === 'new' ? 'New business' : 'Existing business'} · ${query.data.progress}% answered`}>
              <button className="ghost" onClick={() => navigate('/start')}><Plus size={16} className="inline" /> Another business</button>
            </Header>
            <div className="h-2 bg-slate-200 rounded-full" role="progressbar" aria-label="Questions answered" aria-valuenow={query.data.progress} aria-valuemin="0" aria-valuemax="100">
              <div className="h-2 bg-teal-500 rounded-full" style={{ width: `${query.data.progress}%` }} />
            </div>
            <nav className="flex flex-wrap gap-2" aria-label="Question groups">
              {groups.map((g, i) => <button key={g.key} className={i === page ? 'btn' : 'ghost border'} aria-current={i === page ? 'step' : undefined} onClick={() => save(false, i)}>{g.title}</button>)}
            </nav>
            <form className="card" onSubmit={(e) => { e.preventDefault(); save(last, last ? null : page + 1); }}>
              <h2 className="mb-4">{group.title}</h2>
              <Fields fields={visible} values={answers} onChange={setAnswers} errors={errors} />
              {error && <p role="alert" className="text-rose-700 text-sm mt-4">{error}</p>}
              <div className="flex flex-wrap justify-between gap-2 mt-6">
                <button type="button" className="ghost" disabled={page === 0 || busy} onClick={() => save(false, page - 1)}>Back</button>
                <div className="flex gap-2">
                  <button type="button" className="ghost" disabled={busy} onClick={() => save(false, null)}>Save progress</button>
                  <button className="btn" disabled={busy}>{last ? 'Finish and see my plan' : 'Save and continue'} <ArrowRight size={16} /></button>
                </div>
              </div>
            </form>
          </>
        );
      })()}
    </State>
  );
}
