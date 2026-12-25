import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { api, errorText } from '../api';

const UIContext = createContext(null);
export const useUI = () => useContext(UIContext);

/** Toast messages and a confirmation dialog for the whole application. */
export function UIProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const [question, setQuestion] = useState(null);
  const next = useRef(0);

  const toast = useCallback((text, isError = false) => {
    const id = ++next.current;
    setToasts((all) => [...all, { id, text, isError }]);
    setTimeout(() => setToasts((all) => all.filter((t) => t.id !== id)), isError ? 8000 : 4000);
  }, []);
  const fail = useCallback((error) => toast(errorText(error), true), [toast]);
  const confirm = useCallback((text) => new Promise((resolve) => setQuestion({ text, resolve })), []);
  const answer = (value) => { question.resolve(value); setQuestion(null); };

  return (
    <UIContext.Provider value={{ toast, fail, confirm }}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 space-y-2 max-w-sm no-print">
        {toasts.map((t) => (
          <div key={t.id} role={t.isError ? 'alert' : 'status'}
            className={`rounded-xl px-4 py-3 text-sm shadow-lg text-white ${t.isError ? 'bg-rose-600' : 'bg-teal-700'}`}>
            {t.text}
          </div>
        ))}
      </div>
      {question && (
        <div className="fixed inset-0 z-40 bg-black/40 flex items-center justify-center p-4" onKeyDown={(e) => e.key === 'Escape' && answer(false)}>
          <div className="card max-w-sm w-full" role="alertdialog" aria-modal="true" aria-label={question.text}>
            <p>{question.text}</p>
            <div className="mt-5 flex justify-end gap-2">
              <button className="ghost" autoFocus onClick={() => answer(false)}>Cancel</button>
              <button className="btn" onClick={() => answer(true)}>Confirm</button>
            </div>
          </div>
        </div>
      )}
    </UIContext.Provider>
  );
}

/** Load data from the API with loading and error states. */
export function useFetch(url, params) {
  const [state, setState] = useState({ data: null, error: '', loading: true });
  const [version, setVersion] = useState(0);
  const key = JSON.stringify(params || {});
  useEffect(() => {
    let live = true;
    if (!url) return undefined;
    setState((s) => ({ ...s, loading: true, error: '' }));
    api.get(url, { params: JSON.parse(key) })
      .then(({ data }) => live && setState({ data, error: '', loading: false }))
      .catch((error) => live && setState({ data: null, error: errorText(error), loading: false }));
    return () => { live = false; };
  }, [url, key, version]);
  return { ...state, reload: useCallback(() => setVersion((v) => v + 1), []), setData: (data) => setState({ data, error: '', loading: false }) };
}

/** Every page of a paginated list endpoint, so long tables are never silently cut off. */
export function useList(url, params) {
  const [state, setState] = useState({ data: null, error: '', loading: true });
  const [version, setVersion] = useState(0);
  const key = JSON.stringify(params || {});
  useEffect(() => {
    let live = true;
    (async () => {
      setState((s) => ({ ...s, loading: true, error: '' }));
      try {
        let rows = [];
        for (let page = 1; page <= 30; page += 1) {
          const { data } = await api.get(url, { params: { ...JSON.parse(key), ...(page > 1 && { page }) } });
          rows = rows.concat(Array.isArray(data) ? data : data.results || []);
          if (!data.next) break;
        }
        if (live) setState({ data: rows, error: '', loading: false });
      } catch (error) {
        if (live) setState({ data: null, error: errorText(error), loading: false });
      }
    })();
    return () => { live = false; };
  }, [url, key, version]);
  return { ...state, reload: useCallback(() => setVersion((v) => v + 1), []) };
}

export function State({ loading, error, data, reload, children }) {
  if (error) {
    return <div className="card text-center" role="alert"><p className="text-rose-700">{error}</p>
      {reload && <button className="ghost mt-3" onClick={reload}>Try again</button>}</div>;
  }
  if (loading && !data) return <div className="card text-slate-500" role="status">Loading…</div>;
  return children;
}

export const Empty = ({ children }) => <p className="text-slate-500 text-center py-10">{children}</p>;

export const Header = ({ title, text, children }) => (
  <div className="flex flex-wrap items-start justify-between gap-3">
    <div><h1>{title}</h1>{text && <p className="text-slate-500 mt-1 text-sm">{text}</p>}</div>
    <div className="flex flex-wrap gap-2 no-print">{children}</div>
  </div>
);

const NO_ERRORS = {};

/** Render a form from [{key,label,type,options,required,help}] definitions. `errors` marks fields in red. */
export function Fields({ fields, values, onChange, errors = NO_ERRORS }) {
  const box = useRef(null);
  // A field stays marked until its value changes from the one that was rejected.
  const rejected = useMemo(() => values, [errors]);
  useEffect(() => { box.current?.querySelector('[aria-invalid="true"]')?.focus(); }, [errors]);
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4" ref={box}>
      {fields.map(({ key, label, type = 'text', options, required, help, placeholder }) => {
        const id = `field-${key}`;
        const wrong = key in errors && values[key] === rejected[key];
        const common = {
          id, required, placeholder, value: values[key] ?? '',
          'aria-invalid': wrong || undefined, 'aria-describedby': wrong && errors[key] ? `${id}-error` : undefined,
          onChange: (e) => onChange({ ...values, [key]: e.target.value }),
        };
        return (
          <div className={`field ${type === 'textarea' ? 'md:col-span-2' : ''}`} key={key}>
            <label htmlFor={id}>{label}{required && ' *'}</label>
            {type === 'select' ? (
              <select {...common}>
                <option value="">Select</option>
                {options.map((o) => <option key={o} value={o}>{o}</option>)}
              </select>
            ) : type === 'textarea' ? <textarea rows="3" {...common} />
              : <input type={type} min={type === 'number' ? '0' : undefined} step={type === 'number' ? 'any' : undefined} {...common} />}
            {wrong && errors[key] && <p id={`${id}-error`} className="text-sm text-rose-700">{errors[key]}</p>}
            {help && <p className="text-xs text-slate-500">{help}</p>}
          </div>
        );
      })}
    </div>
  );
}
