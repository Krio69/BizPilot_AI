import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { api, errorText, fieldErrors, setToken } from '../api';
import { Fields } from '../components/ui';
import Credit from '../components/Credit';
import LanguageSwitch from '../components/LanguageSwitch';

function Shell({ children }) {
  return (
    <div className="min-h-screen grid lg:grid-cols-2">
      <div className="bg-navy text-white p-8 md:p-16 flex flex-col justify-between gap-8">
        <div className="text-2xl font-black">◆ BizPilot <span className="text-mint">AI</span></div>
        <div>
          <h1 className="text-4xl lg:text-5xl leading-tight">Your business journey, simplified.</h1>
          <p className="text-slate-300 mt-6 max-w-lg">Answer guided questions, get a roadmap, talk to an AI advisor and download your report. Built for Nepal.</p>
        </div>
        <div className="text-slate-400 text-sm">
          <p>Estimates depend on your inputs. Regulatory records require review.</p>
          <Credit className="mt-2" />
        </div>
      </div>
      <div className="flex flex-col items-center justify-center gap-4 p-6"><LanguageSwitch className="self-end" />{children}</div>
    </div>
  );
}

export default function Auth({ mode, onLogin }) {
  const register = mode === 'register';
  const [form, setForm] = useState({ username: '', password: '', email: '', role: 'entrepreneur', accept_terms: false });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState({});

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError('');
    setErrors({});
    try {
      const { data } = await api.post(`auth/${mode}/`, form);
      setToken(data.token);
      onLogin(data.user);
    } catch (err) {
      setError(errorText(err));
      // A failed sign-in does not say which of the two is wrong, so both are marked.
      setErrors(!register && err.response?.status === 400 ? { username: '', password: '' } : fieldErrors(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell>
      <form className="card w-full max-w-md space-y-4" onSubmit={submit}>
        <h1>{register ? 'Create your account' : 'Welcome back'}</h1>
        {register && (
          <fieldset className="grid grid-cols-2 gap-3">
            <legend className="text-sm font-semibold mb-2">Which describes you?</legend>
            {[['entrepreneur', 'New Business Owner', 'I want to start a business'], ['owner', 'Existing Business Owner', 'I want to improve mine']].map(([value, title, text]) => (
              <label key={value} className={`cursor-pointer border rounded-xl p-3 normal-case ${form.role === value ? 'border-teal-600 bg-teal-50' : ''}`}>
                <input type="radio" className="sr-only" name="role" checked={form.role === value} onChange={() => setForm({ ...form, role: value })} />
                <span className="block text-sm text-slate-800">{title}</span><span className="block font-normal mt-1">{text}</span>
              </label>
            ))}
          </fieldset>
        )}
        <Fields values={form} onChange={setForm} errors={errors} fields={[
          { key: 'username', label: 'Username', required: true },
          ...(register ? [{ key: 'email', label: 'Email', type: 'email', required: true }] : []),
          { key: 'password', label: 'Password', type: 'password', required: true, help: register ? 'At least 8 characters, not a common password.' : '' },
        ]} />
        {register && (
          <label className="flex gap-2 items-start normal-case font-normal text-sm">
            <input type="checkbox" className="!w-auto mt-1" required aria-invalid={Boolean(errors.accept_terms) || undefined} checked={form.accept_terms} onChange={(e) => setForm({ ...form, accept_terms: e.target.checked })} />
            <span>I accept the <Link className="underline" to="/terms" target="_blank">terms</Link> and <Link className="underline" to="/privacy" target="_blank">privacy notice</Link>, including that AI questions and business details are sent to Google Gemini.</span>
          </label>
        )}
        {error && <p role="alert" className="text-rose-700 text-sm">{error}</p>}
        <button className="btn w-full" disabled={busy}>{register ? 'Create account' : 'Sign in'} <ArrowRight size={17} /></button>
        <div className="flex justify-between text-sm text-teal-700">
          <Link to={register ? '/login' : '/register'}>{register ? 'Already registered? Sign in' : 'New here? Create account'}</Link>
          {!register && <Link to="/forgot-password">Forgot password?</Link>}
        </div>
      </form>
    </Shell>
  );
}

export function ForgotPassword() {
  const [form, setForm] = useState({ email: '' });
  const [message, setMessage] = useState('');
  const [errors, setErrors] = useState({});
  async function submit(e) {
    e.preventDefault();
    setErrors({});
    try { setMessage((await api.post('auth/password-reset/', form)).data.detail); } catch (err) { setMessage(errorText(err)); setErrors(fieldErrors(err)); }
  }
  return (
    <Shell>
      <form className="card w-full max-w-md space-y-4" onSubmit={submit}>
        <h1>Reset password</h1>
        <Fields values={form} onChange={setForm} errors={errors} fields={[{ key: 'email', label: 'Account email', type: 'email', required: true }]} />
        {message && <p role="status" className="text-sm">{message}</p>}
        <button className="btn w-full">Send reset link</button>
        <Link to="/login" className="text-sm text-teal-700">Back to sign in</Link>
      </form>
    </Shell>
  );
}

export function ResetPassword() {
  const [params] = useSearchParams();
  const [form, setForm] = useState({ password: '' });
  const [message, setMessage] = useState('');
  const [errors, setErrors] = useState({});
  async function submit(e) {
    e.preventDefault();
    setErrors({});
    try {
      const { data } = await api.post('auth/password-reset/confirm/', { ...form, uid: params.get('uid'), token: params.get('token') });
      setToken(null);
      setMessage(data.detail);
    } catch (err) { setMessage(errorText(err)); setErrors(fieldErrors(err)); }
  }
  return (
    <Shell>
      <form className="card w-full max-w-md space-y-4" onSubmit={submit}>
        <h1>Choose a new password</h1>
        <Fields values={form} onChange={setForm} errors={errors} fields={[{ key: 'password', label: 'New password', type: 'password', required: true }]} />
        {message && <p role="status" className="text-sm">{message}</p>}
        <button className="btn w-full">Change password</button>
        <a href="/login" className="text-sm text-teal-700">Go to sign in</a>
      </form>
    </Shell>
  );
}

export function VerifyEmail() {
  const [params] = useSearchParams();
  const [message, setMessage] = useState('Confirming…');
  useEffect(() => {
    api.post('auth/verify-email/', { uid: params.get('uid'), token: params.get('token') })
      .then(({ data }) => setMessage(data.detail))
      .catch((err) => setMessage(errorText(err)));
  }, [params]);
  return <Shell><div className="card max-w-md"><p role="status">{message}</p><a href="/" className="text-teal-700 underline text-sm">Continue</a></div></Shell>;
}
