import React, { useEffect, useRef, useState } from 'react';
import { Bot, Plus, Send, Trash2 } from 'lucide-react';
import { api, errorText } from '../api';
import { Header, useFetch, useUI } from '../components/ui';
import RichText from '../components/RichText';

const STARTERS = {
  new: ['Help me define my business concept.', 'What should I do first?', 'What are the biggest risks for my business?', 'Explain break-even for my figures.'],
  existing: ['Where can I reduce costs?', 'How can I get more repeat customers?', 'Explain my profit figures.', 'Draft a 90-day growth plan.'],
};

export default function Advisor({ business }) {
  const base = `businesses/${business.id}`;
  const history = useFetch(`${base}/conversations/`);
  const [current, setCurrent] = useState(null);
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const end = useRef(null);
  const { fail, confirm } = useUI();

  useEffect(() => { end.current?.scrollIntoView?.({ block: 'nearest' }); }, [messages, busy]);

  async function open(id) {
    setError('');
    try {
      const { data } = await api.get(`${base}/conversations/${id}/`);
      setCurrent(id);
      setMessages(data.messages);
    } catch (err) { fail(err); }
  }

  async function remove(id) {
    if (!(await confirm('Delete this conversation?'))) return;
    try {
      await api.delete(`${base}/conversations/${id}/`);
      if (id === current) { setCurrent(null); setMessages([]); }
      history.reload();
    } catch (err) { fail(err); }
  }

  async function send(question) {
    if (!question.trim() || busy) return;
    setBusy(true);
    setError('');
    setText('');
    setMessages((m) => [...m, { role: 'user', content: question }]);
    try {
      const { data } = await api.post(`${base}/advisor/`, { question, conversation: current });
      setMessages((m) => [...m, { role: 'assistant', content: data.answer, references: data.approved_references }]);
      if (data.conversation) { setCurrent(data.conversation); history.reload(); }
    } catch (err) {
      setError(err.response?.data?.answer || errorText(err));
      setMessages((m) => m.slice(0, -1));
      setText(question);
    } finally { setBusy(false); }
  }

  return (
    <>
      <Header title="AI Business Advisor" text="Uses your saved profile and approved references. AI suggestions are not verified advice.">
        <button className="ghost border" onClick={() => { setCurrent(null); setMessages([]); setError(''); }}><Plus size={16} className="inline" /> New conversation</button>
      </Header>
      <div className="grid md:grid-cols-[14rem_1fr] gap-4">
        <aside className="card !p-3 h-fit" aria-label="Conversation history">
          <p className="text-xs font-semibold text-slate-500 mb-2">HISTORY</p>
          {(history.data || []).map((c) => (
            <div key={c.id} className={`flex items-center rounded-lg ${c.id === current ? 'bg-teal-50' : ''}`}>
              <button className="flex-1 text-left text-sm p-2 truncate" onClick={() => open(c.id)}>{c.title}</button>
              <button aria-label={`Delete conversation ${c.title}`} className="p-2 text-slate-400 hover:text-rose-600" onClick={() => remove(c.id)}><Trash2 size={14} /></button>
            </div>
          ))}
          {!history.data?.length && <p className="text-sm text-slate-500">No conversations yet.</p>}
        </aside>
        <section className="card flex flex-col min-h-[28rem]">
          <div className="flex-1 space-y-3 overflow-y-auto max-h-[60vh]" aria-live="polite" role="log" aria-label="Conversation" tabIndex={0}>
            {!messages.length && (
              <div className="text-center py-6">
                <Bot className="mx-auto text-teal-600" size={36} />
                <p className="mt-2 text-sm text-slate-500">Ask about {business.name}, or start with one of these:</p>
                <div className="flex flex-wrap justify-center gap-2 mt-3">{STARTERS[business.stage].map((s) => <button key={s} className="ghost border" onClick={() => send(s)}>{s}</button>)}</div>
              </div>
            )}
            {messages.map((m, i) => (
              <div key={m.id || i} data-no-translate className={`rounded-2xl p-4 text-sm leading-6 whitespace-pre-wrap ${m.role === 'user' ? 'bg-teal-700 text-white ml-8' : 'bg-slate-100 mr-8'}`}>
                {m.role === 'assistant' ? <RichText text={m.content} /> : m.content}
                {!!m.references?.length && <p className="text-xs text-slate-600 mt-3">References provided to the AI: {m.references.slice(0, 4).map((r) => r.name).join('; ')}</p>}
              </div>
            ))}
            {busy && <p role="status" className="text-sm text-slate-500">Thinking…</p>}
            <div ref={end} />
          </div>
          {error && <p role="alert" className="text-rose-700 text-sm mt-3">{error}</p>}
          <form className="flex gap-2 mt-4" onSubmit={(e) => { e.preventDefault(); send(text); }}>
            <textarea aria-label="Your question" rows="2" maxLength="1500" value={text} placeholder="Type your question or answer"
              onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(text); } }} />
            <button className="btn self-end" disabled={busy || !text.trim()} aria-label="Send"><Send size={18} /></button>
          </form>
        </section>
      </div>
    </>
  );
}
