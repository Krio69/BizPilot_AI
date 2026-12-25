// @vitest-environment jsdom
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, configure, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { api, errorText, money } from './api';
import App from './App';
import { startTranslating, t } from './i18n/translate';

vi.mock('react-chartjs-2', () => ({ Bar: () => null, Doughnut: () => null, Line: () => null }));
configure({ asyncUtilTimeout: 20000 });

const user = { id: 1, username: 'asha', role: 'entrepreneur', first_name: '' };
const start = (path = '/') => render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);

function mockGet(routes) {
  return vi.spyOn(api, 'get').mockImplementation(async (url) => {
    if (url in routes) return { data: routes[url] };
    return { data: [] };
  });
}

beforeEach(() => localStorage.clear());
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe('helpers', () => {
  it('formats money and unavailable values', () => {
    expect(money(null)).toBe('Unavailable');
    expect(money('1500000')).toBe('NPR 15,00,000');
  });
  it('explains API errors', () => {
    expect(errorText({})).toMatch(/Cannot reach/);
    expect(errorText({ response: { status: 400, data: { password: ['Too short.'] } } })).toBe('Password: Too short.');
  });
});

describe('journeys', () => {
  it('registers a new owner and asks what business they want to start', async () => {
    const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { token: 't', user } });
    mockGet({ 'businesses/': [] });
    start('/register');
    const actions = userEvent.setup();
    await actions.type(screen.getByLabelText(/username/i), 'asha');
    await actions.type(screen.getByLabelText(/^email/i), 'asha@example.org');
    await actions.type(screen.getByLabelText(/password/i), 'Kathmandu-Trail-2026');
    await actions.click(screen.getByRole('checkbox'));
    await actions.click(screen.getByRole('button', { name: /create account/i }));
    expect(await screen.findByText('What business are you thinking of starting?')).toBeTruthy();
    expect(post.mock.calls[0][1]).toMatchObject({ role: 'entrepreneur', accept_terms: true });
  });

  it('asks an existing owner about their current business', async () => {
    localStorage.setItem('bizpilot_token', 't');
    mockGet({ 'auth/me/': { ...user, role: 'owner' }, 'businesses/': [] });
    start();
    expect(await screen.findByText(/What business do you currently own/)).toBeTruthy();
  });

  it('keeps the question and shows the reason when the advisor fails', async () => {
    localStorage.setItem('bizpilot_token', 't');
    mockGet({ 'auth/me/': user, 'businesses/': [{ id: 5, name: 'Momo House', stage: 'new' }] });
    vi.spyOn(api, 'post').mockRejectedValue({ response: { status: 503, data: { answer: 'Gemini quota exceeded.' } } });
    start('/advisor');
    const box = await screen.findByLabelText('Your question');
    await userEvent.setup().type(box, 'Hello{Enter}');
    expect(await screen.findByText('Gemini quota exceeded.')).toBeTruthy();
    await waitFor(() => expect(box.value).toBe('Hello'));
  });

});

const shop = { id: 5, name: 'Momo House', stage: 'new', industry: 'Hospitality' };
const signedIn = (routes) => {
  localStorage.setItem('bizpilot_token', 't');
  return mockGet({ 'auth/me/': { ...user, email: 'asha@example.org' }, 'businesses/': [shop], ...routes });
};

describe('planning screens', () => {
  it('shows every page of a long cost list', async () => {
    localStorage.setItem('bizpilot_token', 't');
    const row = (id) => ({ id, name: `Item ${id}`, category: 'Startup', type: 'startup' });
    vi.spyOn(api, 'get').mockImplementation(async (url, config) => {
      if (url === 'auth/me/') return { data: user };
      if (url === 'businesses/') return { data: [shop] };
      if (url === 'expenses/') return { data: config.params.page ? { results: [row(2)], next: null } : { results: [row(1)], next: 'more' } };
      return { data: [] };
    });
    start('/costs');
    expect(await screen.findByText('Item 2')).toBeTruthy();
    expect(screen.getByText('Item 1')).toBeTruthy();
  });

  it('adds a cost from the approved price list with its reference', async () => {
    signedIn({ 'references/': [{ id: 9, name: 'Deep freezer', category: 'Appliance', minimum: '40000.0000', maximum: '60000.0000', unit: 'unit' }] });
    const post = vi.spyOn(api, 'post').mockResolvedValue({ data: {} });
    start('/costs');
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Add Deep freezer' }));
    expect(post.mock.calls[0]).toEqual(['expenses/', expect.objectContaining({ reference: 9, minimum: '40000.00', maximum: '60000.00' })]);
  });

  it('renders AI bold text without interpreting HTML', async () => {
    signedIn({});
    vi.spyOn(api, 'post').mockResolvedValue({ data: { answer: '**Budget** <img src=x onerror=alert(1)>', conversation: 1 } });
    start('/advisor');
    await userEvent.setup().type(await screen.findByLabelText('Your question'), 'Hi{Enter}');
    expect((await screen.findByText('Budget')).tagName).toBe('STRONG');
    expect(document.querySelector('img')).toBeNull();
  });

  it('asks for the password only when the email changes', async () => {
    signedIn({});
    start('/settings');
    const email = await screen.findByLabelText('Email');
    expect(screen.queryByLabelText(/needed to change email/)).toBeNull();
    await userEvent.setup().type(email, 'x');
    expect(screen.getByLabelText(/needed to change email/)).toBeTruthy();
  });

  it('saves edited report text before downloading the PDF', async () => {
    const report = { id: 3, version: 1, title: 'Report', sections: [{ id: 'summary', title: 'Executive summary', body: 'Old', source: 'calculated' }] };
    signedIn({ 'businesses/5/reports/': [{ id: 3, version: 1, created_at: '2026-12-24' }], 'reports/3/': report, 'reports/3/report.pdf': new Blob() });
    const patch = vi.spyOn(api, 'patch').mockResolvedValue({ data: report });
    URL.createObjectURL = vi.fn(() => 'blob:x');
    URL.revokeObjectURL = vi.fn();
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    start('/reports');
    const actions = userEvent.setup();
    await actions.type(await screen.findByRole('textbox'), ' and new');
    await actions.click(screen.getByRole('button', { name: /pdf/i }));
    await waitFor(() => expect(URL.createObjectURL).toHaveBeenCalled());
    expect(patch).toHaveBeenCalledWith('reports/3/', { sections: [{ id: 'summary', body: 'Old and new' }] });
  });
});

describe('business profile', () => {
  it('offers legal structure as a list and drops an unknown saved value', async () => {
    signedIn({ 'businesses/': [{ ...shop, legal_structure: 'Okay' }] });
    const patch = vi.spyOn(api, 'patch').mockResolvedValue({ data: {} });
    start('/businesses');
    const actions = userEvent.setup();
    await actions.click(await screen.findByRole('button', { name: 'Edit Momo House' }));
    const field = screen.getByLabelText('Legal structure');
    expect([field.tagName, field.value]).toEqual(['SELECT', '']);
    await actions.selectOptions(field, 'Partnership Firm');
    await actions.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(patch.mock.calls[0][1].legal_structure).toBe('Partnership Firm'));
  });
});

const boss = { id: 1, username: 'sita', role: 'administrator', first_name: '' };
const EMPTY_ADMIN = {
  'admin/dashboard/overview/': { users: { total: 1, active: 1, inactive: 0, administrators: 1, new_today: 0, new_week: 0, new_month: 0 }, businesses: 0, completed_setups: 0, reports: 0, plan_drafts: 0, pending_records: 0 },
  'admin/dashboard/user-growth/': { period: 'day', new_in_range: 0, points: [] },
  'admin/dashboard/business-distribution/': { industry: [], business_type: [], province: [], district: [], municipality: [] },
  'admin/dashboard/data/': { total: 0, statuses: { Approved: 0, 'Pending Review': 0, Rejected: 0, Expired: 0, Draft: 0 }, batches: [], warnings: [] },
  'admin/dashboard/system/': { database: 'Connected', database_engine: 'sqlite', environment: 'Development', last_import: null, pending_records: 0, inactive_users: 0, ai_errors_7_days: [] },
};
const BOARD = {
  setup: { completed: false, progress: 20 }, compliance: { total: 4, done: 1 }, activity: [{ at: '2026-12-20T10:00:00Z', text: 'Business profile created' }],
  summary: { breakdown: {}, scenarios: {}, revenue: '0', monthly_max: '0', startup_with_contingency: '0' },
  progress: 0, roadmap: [], observations: [], recommendations: [], warnings: [],
};
const signIn = (who, routes = {}) => {
  localStorage.setItem('bizpilot_token', 't');
  return mockGet({ 'auth/me/': who, ...routes });
};
async function submitSignIn() {
  const actions = userEvent.setup();
  await actions.type(await screen.findByLabelText(/username/i), 'someone');
  await actions.type(screen.getByLabelText(/password/i), 'x');
  await actions.click(screen.getByRole('button', { name: /sign in/i }));
}

describe('role-based dashboards', () => {
  it('sends an entrepreneur to the user dashboard after sign in', async () => {
    vi.spyOn(api, 'post').mockResolvedValue({ data: { token: 't', user } });
    mockGet({ 'businesses/': [shop], 'businesses/5/dashboard/': BOARD });
    start('/login');
    await submitSignIn();
    expect(await screen.findByText('Welcome, asha')).toBeTruthy();
    expect(screen.getByText('Complete your business profile')).toBeTruthy();
    expect(screen.queryByText('Admin overview')).toBeNull();
  });

  it('sends an administrator to the admin dashboard without loading a business workspace', async () => {
    vi.spyOn(api, 'post').mockResolvedValue({ data: { token: 't', user: boss } });
    const get = mockGet(EMPTY_ADMIN);
    start('/login');
    await submitSignIn();
    expect(await screen.findByText('Admin overview')).toBeTruthy();
    expect(screen.getByRole('link', { name: 'User Management' })).toBeTruthy();
    expect(get.mock.calls.map(([url]) => url)).not.toContain('businesses/');
  });

  it.each(['/', '/dashboard', '/admin', '/admin/dashboard'])('shows an administrator the admin dashboard at %s', async (path) => {
    signIn(boss, EMPTY_ADMIN);
    start(path);
    expect(await screen.findByText('Admin overview')).toBeTruthy();
  });

  it('shows empty states, not invented figures, on an empty platform', async () => {
    signIn(boss, EMPTY_ADMIN);
    start('/admin/dashboard');
    await waitFor(() => expect(screen.getAllByText('No data available yet.').length).toBeGreaterThanOrEqual(5));
    expect(await screen.findByText('None yet')).toBeTruthy();
  });

  it.each(['/admin', '/admin/dashboard', '/admin/users/1'])('denies an ordinary user %s without requesting admin data', async (path) => {
    const get = signIn(user, { 'businesses/': [shop] });
    start(path);
    expect(await screen.findByText('403 · Access denied')).toBeTruthy();
    expect(get.mock.calls.filter(([url]) => url.includes('admin'))).toEqual([]);
    expect(screen.queryByRole('link', { name: 'User Management' })).toBeNull();
  });

  it('asks visitors to sign in and then returns them to the page they wanted', async () => {
    vi.spyOn(api, 'post').mockResolvedValue({ data: { token: 't', user: boss } });
    mockGet({ 'admin/users/': { count: 0, next: null, previous: null, results: [] } });
    start('/admin/users');
    expect(await screen.findByText('Welcome back')).toBeTruthy();
    await submitSignIn();
    expect(await screen.findByText('User management')).toBeTruthy();
    expect(await screen.findByText('No users match.')).toBeTruthy();
  });

  it('confirms a role change before sending it', async () => {
    signIn(boss, { 'admin/users/7/': { id: 7, username: 'ram', email: '', role: 'entrepreneur', is_active: true, businesses: [] } });
    const patch = vi.spyOn(api, 'patch').mockResolvedValue({ data: {} });
    start('/admin/users/7');
    const actions = userEvent.setup();
    await actions.selectOptions(await screen.findByLabelText('Role'), 'administrator');
    expect(patch).not.toHaveBeenCalled();
    await actions.click(screen.getByRole('button', { name: 'Confirm' }));
    await waitFor(() => expect(patch).toHaveBeenCalledWith('admin/users/7/', { role: 'administrator' }));
  });
});

describe('form errors', () => {
  const invalid = (name) => screen.getByLabelText(name).getAttribute('aria-invalid');
  const rejected = (data) => ({ response: { status: 400, data } });

  it('marks the field the server rejected and clears the mark when it is edited', async () => {
    signedIn({ 'businesses/': [shop] });
    vi.spyOn(api, 'patch').mockRejectedValue(rejected({ district: ['Keep this under 80 characters.'] }));
    start('/businesses');
    const actions = userEvent.setup();
    await actions.click(await screen.findByRole('button', { name: 'Edit Momo House' }));
    await actions.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(invalid('District')).toBe('true'));
    expect(screen.getByLabelText('District').getAttribute('aria-describedby')).toBe('field-district-error');
    expect(invalid('Province')).toBeNull();
    await actions.type(screen.getByLabelText('District'), 'K');
    expect(invalid('District')).toBeNull();
  });

  it('marks username and password after a failed sign in', async () => {
    vi.spyOn(api, 'post').mockRejectedValue(rejected({ detail: 'Invalid credentials' }));
    start('/login');
    const actions = userEvent.setup();
    await actions.type(screen.getByLabelText(/username/i), 'asha');
    await actions.type(screen.getByLabelText(/password/i), 'x');
    await actions.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText('Invalid credentials')).toBeTruthy();
    expect([invalid(/username/i), invalid(/password/i)]).toEqual(['true', 'true']);
  });
});

describe('Nepali interface', () => {
  it('translates interface text, keeps option values and leaves typed text alone', () => {
    localStorage.setItem('bizpilot_language', 'ne');
    expect(t('Dashboard')).toBe('ड्यासबोर्ड');
    expect(t('Welcome, Sita')).toBe('स्वागत छ, Sita');
    expect(t('District *')).toBe('जिल्ला *');
    expect(t('Himal Coffee House')).toBe('Himal Coffee House');
    document.body.innerHTML = '<select><option>Approved</option></select><textarea>Save</textarea><input placeholder="Search">';
    startTranslating();
    const option = document.querySelector('option');
    expect([option.textContent, option.value]).toEqual(['स्वीकृत', 'Approved']);
    expect(document.querySelector('textarea').value).toBe('Save');
    expect(document.querySelector('input').placeholder).toBe('खोज्नुहोस्');
    document.body.innerHTML = '';
  });

  it('stays in English until Nepali is chosen', () => {
    expect(t('Dashboard')).toBe('Dashboard');
  });
});
