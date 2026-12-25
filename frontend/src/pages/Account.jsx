import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Pencil, Plus, Trash2 } from 'lucide-react';
import { api, download, fieldErrors, setToken } from '../api';
import { Empty, Fields, Header, useUI } from '../components/ui';

const text = (key, label, extra = {}) => ({ key, label, ...extra });
// Must match STRUCTURES in backend/core/questionnaire.py; reference records are matched on these names.
const STRUCTURES = ['Not decided', 'Sole Proprietorship (industry)', 'Sole Proprietorship (trading / service)', 'Partnership Firm', 'Private Limited Company', 'Public Limited Company', 'Non-profit Company'];
const PROFILE = [
  text('name', 'Business name', { required: true }), text('business_type', 'Business type'), text('industry', 'Industry'), text('category', 'Category'),
  text('legal_structure', 'Legal structure', { type: 'select', options: STRUCTURES }), text('stage', 'Stage', { type: 'select', options: ['new', 'existing'] }),
  text('country', 'Country'), text('province', 'Province'), text('district', 'District'), text('municipality', 'Municipality'), text('location', 'Street / area'),
  text('premises_type', 'Premises', { type: 'select', options: ['rented', 'owned'] }), text('business_size', 'Business size'),
  text('investment_budget', 'Investment budget (NPR)', { type: 'number' }), text('available_capital', 'Available capital (NPR)', { type: 'number' }),
  text('expected_employees', 'Employees', { type: 'number' }), text('objectives', 'Objectives', { type: 'textarea' }),
];

export function Businesses({ businesses, selected, onSelect, onChanged }) {
  const [draft, setDraft] = useState(null);
  const [errors, setErrors] = useState({});
  const { toast, fail, confirm } = useUI();
  const navigate = useNavigate();

  async function save(e) {
    e.preventDefault();
    try { await api.patch(`businesses/${draft.id}/`, draft); setDraft(null); await onChanged(); toast('Saved'); } catch (err) { setErrors(fieldErrors(err)); fail(err); }
  }
  async function remove(b) {
    if (!(await confirm(`Delete “${b.name}” with all its costs, reports and conversations?`))) return;
    try { await api.delete(`businesses/${b.id}/`); setDraft(null); await onChanged(); toast('Business deleted'); } catch (err) { fail(err); }
  }

  return (
    <>
      <Header title="My businesses"><button className="btn" onClick={() => navigate('/start')}><Plus size={16} />New business</button></Header>
      {!businesses.length && <Empty>No businesses yet.</Empty>}
      <div className="grid md:grid-cols-2 gap-4">
        {businesses.map((b) => (
          <div key={b.id} className={`card ${String(b.id) === String(selected) ? 'border-teal-500' : ''}`}>
            <button className="text-left w-full" onClick={() => { onSelect(b.id); navigate('/'); }}>
              <h2>{b.name}</h2><p className="text-sm text-slate-500 mt-1">{b.industry || 'Industry not set'} · {b.district || 'Location not set'}</p><span className="badge inline-block mt-2">{b.stage}</span>
            </button>
            <div className="flex justify-end">
              <button className="ghost" aria-label={`Edit ${b.name}`} onClick={() => setErrors({}) || setDraft({ ...b, legal_structure: STRUCTURES.includes(b.legal_structure) ? b.legal_structure : '' })}><Pencil size={16} /></button>
              <button className="ghost text-rose-600" aria-label={`Delete ${b.name}`} onClick={() => remove(b)}><Trash2 size={16} /></button>
            </div>
          </div>
        ))}
      </div>
      {draft && (
        <form className="card" onSubmit={save}>
          <h2 className="mb-4">Edit business profile</h2>
          <Fields fields={PROFILE} values={draft} onChange={setDraft} errors={errors} />
          <div className="flex justify-end gap-2 mt-4"><button type="button" className="ghost" onClick={() => setDraft(null)}>Cancel</button><button className="btn">Save</button></div>
        </form>
      )}
    </>
  );
}

export function SettingsPage({ user, setUser }) {
  const [profile, setProfile] = useState(user);
  const [passwords, setPasswords] = useState({ current_password: '', password: '' });
  const [removal, setRemoval] = useState({ password: '' });
  const { toast, fail, confirm } = useUI();
  const [errors, setErrors] = useState({});
  // Errors are kept per form: two forms here both have a "password" field.
  const reject = (form) => (err) => { setErrors({ [form]: fieldErrors(err) }); fail(err); };

  async function saveProfile(e) {
    e.preventDefault();
    try {
      const { data } = await api.patch('auth/me/', profile);
      setUser(data);
      setProfile(data);
      setErrors({});
      toast('Profile updated');
    } catch (err) { reject('profile')(err); }
  }
  async function changePassword(e) {
    e.preventDefault();
    try {
      const { data } = await api.post('auth/change-password/', passwords);
      setToken(data.token);
      setPasswords({ current_password: '', password: '' });
      setErrors({});
      toast('Password changed');
    } catch (err) { reject('password')(err); }
  }
  async function deleteAccount(e) {
    e.preventDefault();
    if (!(await confirm('Permanently delete your account and all your data?'))) return;
    try { await api.post('auth/delete-account/', removal); setToken(null); setUser(null); } catch (err) { reject('removal')(err); }
  }

  return (
    <div className="space-y-5 max-w-2xl">
      <Header title="Settings" />
      <form className="card" onSubmit={saveProfile}>
        <h2 className="mb-4">Profile</h2>
        <Fields values={profile} onChange={setProfile} errors={errors.profile} fields={[
          text('first_name', 'First name'), text('last_name', 'Last name'), text('email', 'Email', { type: 'email' }),
          ...((profile.email || '') !== (user.email || '') ? [text('current_password', 'Password (needed to change email)', { type: 'password', required: true })] : []),
        ]} />
        <div className="flex flex-wrap gap-2 mt-4">
          <button className="btn">Save profile</button>
          {!user.email_verified && <button type="button" className="ghost" onClick={() => api.post('auth/resend-verification/').then(({ data }) => toast(data.detail)).catch(fail)}>Send verification email</button>}
        </div>
        <p className="text-sm text-slate-500 mt-3">Email {user.email_verified ? 'verified' : 'not verified'}.</p>
      </form>
      <form className="card" onSubmit={changePassword}>
        <h2 className="mb-4">Change password</h2>
        <Fields values={passwords} onChange={setPasswords} errors={errors.password} fields={[text('current_password', 'Current password', { type: 'password', required: true }), text('password', 'New password', { type: 'password', required: true })]} />
        <button className="btn mt-4">Change password</button>
      </form>
      <div className="card">
        <h2>Your data</h2>
        <button className="ghost border mt-3" onClick={() => download('auth/export/', 'bizpilot-data.json').catch(fail)}>Download my data</button>
      </div>
      {user.role !== 'administrator' && (
        <form className="card border-rose-200" onSubmit={deleteAccount}>
          <h2 className="mb-4 text-rose-700">Delete account</h2>
          <Fields values={removal} onChange={setRemoval} errors={errors.removal} fields={[text('password', 'Confirm your password', { type: 'password', required: true })]} />
          <button className="btn !bg-rose-600 mt-4">Delete my account</button>
        </form>
      )}
    </div>
  );
}
