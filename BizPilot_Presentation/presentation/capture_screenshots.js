// Seeds fictional demo data into the disposable e2e server and captures real screens.
// 1) bash e2e/server.sh   2) node BizPilot_Presentation/presentation/capture_screenshots.js
const path = require('path');
const fs = require('fs');
const os = require('os');
const { chromium } = require(path.join(__dirname, '../../e2e/node_modules/playwright-core'));

const BASE = 'http://127.0.0.1:8765';
const OUT = path.join(__dirname, '../assets/screenshots');
const WORKBOOK = process.env.BIZPILOT_WORKBOOK || path.join(os.homedir(), 'Downloads', 'BizPilot_merged_data.xlsx');
const PASSWORD = 'Kathmandu-Trail-2026';

async function api(url, { token, body, method, form } = {}) {
  const headers = token ? { Authorization: `Token ${token}` } : {};
  if (body) headers['Content-Type'] = 'application/json';
  const res = await fetch(`${BASE}/api/${url}`, { method: method || (body || form ? 'POST' : 'GET'), headers, body: form || (body && JSON.stringify(body)) });
  if (!res.ok) throw new Error(`${url} -> ${res.status} ${(await res.text()).slice(0, 300)}`);
  return res.status === 204 ? null : res.json();
}

const PEOPLE = [
  ['demo_sita', 'Sita', 'entrepreneur', 'Himal Coffee House', 'new', 'Cafe', 'Hospitality', 'Bagmati', 'Lalitpur'],
  ['demo_ram', 'Ram', 'owner', 'Everest Hardware', 'existing', 'Hardware shop', 'Trading and retail', 'Bagmati', 'Kathmandu'],
  ['demo_maya', 'Maya', 'entrepreneur', 'Phewa Homestay', 'new', 'Homestay', 'Tourism', 'Gandaki', 'Kaski'],
  ['demo_bikash', 'Bikash', 'entrepreneur', 'Koshi Agro Farm', 'new', 'Farm', 'Agriculture', 'Koshi', 'Morang'],
  ['demo_anju', 'Anju', 'owner', 'Lumbini Learning Centre', 'existing', 'Tuition centre', 'Education', 'Lumbini', 'Rupandehi'],
];

async function seed() {
  const admin = (await api('auth/login/', { body: { username: 'e2eadmin', password: 'Disposable-Admin-Phrase-42' } })).token;
  const form = new FormData();
  form.append('file', new Blob([fs.readFileSync(WORKBOOK)]), path.basename(WORKBOOK));
  form.append('commit', 'true');
  await api('admin/import/', { token: admin, form });
  for (const kind of ['Items', 'Registration_fees']) {
    const page = await api(`references/?kind=${kind}&status=Pending%20Review`, { token: admin });
    const ids = (page.results || page).slice(0, 60).map((r) => r.id);
    await api('admin/review/bulk/', { token: admin, body: { ids, status: 'Approved', comment: 'Demonstration only' } }).catch((e) => console.log(e.message));
  }
  const users = {};
  for (const [username, first, role, name, stage, type, industry, province, district] of PEOPLE) {
    const { token } = await api('auth/register/', { body: { username, email: `${username}@example.org`, password: PASSWORD, role, accept_terms: true } });
    await api('auth/me/', { token, method: 'PATCH', body: { first_name: first } });
    const business = await api('businesses/', { token, body: { name, stage } });
    const answers = {
      business_type: type, industry, province, district, premises_type: 'rented', products: 'Coffee, snacks and light meals',
      customers: 'Students and office workers', expected_employees: '3', objectives: 'Break even within the first year',
      available_capital: '800000', revenue_low: '220000', revenue_high: '450000', legal_structure: 'Private Limited Company',
      ...(stage === 'new'
        ? { name, investment_budget: '1500000', monthly_rent: '40000', deposit_months: '3', revenue_expected: '350000', launch_date: '2027-04-01' }
        : { existing_name: name, monthly_revenue: '900000', monthly_expenses: '760000', challenges: 'Slow stock movement', years_operating: '6' }),
    };
    await api(`businesses/${business.id}/questionnaire/`, { token, method: 'PUT', body: { answers, complete: stage === 'new' ? username !== 'demo_bikash' : true } });
    users[username] = { token, id: business.id };
  }
  const { token, id } = users.demo_sita;
  for (const [name, category, type, minimum, maximum, quantity] of [
    ['Espresso machine', 'Assets and equipment', 'startup', 180000, 260000, 1], ['Tables and chairs', 'Assets and equipment', 'startup', 8000, 12000, 8],
    ['Interior fit-out', 'Premises and infrastructure', 'startup', 250000, 350000, 1], ['Billing software', 'Technology', 'monthly', 1500, 2500, 1],
    ['Online marketing', 'Marketing and sales', 'monthly', 8000, 15000, 1],
  ]) await api('expenses/', { token, body: { business: id, name, category, type, minimum, maximum, quantity } });
  for (const [position, count, monthly_salary] of [['Barista', 2, 25000], ['Cook', 1, 28000]]) await api('staff/', { token, body: { business: id, position, count, monthly_salary } });
  await api(`businesses/${id}/starter-checklist/`, { token, body: {} });
  await api(`businesses/${id}/reports/`, { token, body: { include_ai: false } });
}

async function shot(page, url, name, wait) {
  if (url) await page.goto(`${BASE}${url}`);
  if (wait) await page.getByText(wait).first().waitFor();
  await page.waitForTimeout(1800);
  await page.screenshot({ path: path.join(OUT, `${name}.png`) });
  console.log('captured', name);
}

async function signIn(browser, username, password) {
  const context = await browser.newContext({ viewport: { width: 1366, height: 768 }, deviceScaleFactor: 1.5 });
  const page = await context.newPage();
  await page.goto(`${BASE}/login`);
  await page.getByLabel(/^Username/).fill(username);
  await page.getByLabel(/^Password/).fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.waitForURL(/dashboard/);
  return page;
}

(async () => {
  if (!process.env.SKIP_SEED) await seed();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const guest = await (await browser.newContext({ viewport: { width: 1366, height: 768 }, deviceScaleFactor: 1.5 })).newPage();
  await shot(guest, '/login', 'login', 'Welcome back');
  await shot(guest, '/register', 'register', 'Create your account');

  const user = await signIn(browser, 'demo_sita', PASSWORD);
  await shot(user, '/dashboard', 'user_dashboard', 'Welcome, Sita');
  await shot(user, '/setup', 'setup_wizard', 'Guided setup');
  await shot(user, '/costs', 'costs', 'Cost and expense items');
  await shot(user, '/finance', 'finance', 'Assumptions');
  await shot(user, '/compliance', 'compliance', 'Compliance checklist');
  await shot(user, '/staff', 'staff', 'Staffing plan');
  await shot(user, '/premises', 'premises', 'Premises and rent assumptions');
  await shot(user, '/reports', 'reports', 'Include AI recommendations');
  await user.goto(`${BASE}/advisor`);
  await user.getByLabel('Your question').fill('What should I check before renting a space for my cafe? Answer briefly.');
  await user.getByRole('button', { name: 'Send' }).click();
  await user.locator('.mr-8').first().waitFor({ timeout: 90000 });
  await shot(user, null, 'advisor');

  const admin = await signIn(browser, 'e2eadmin', 'Disposable-Admin-Phrase-42');
  await shot(admin, '/admin/dashboard', 'admin_dashboard', 'Admin overview');
  await shot(admin, '/admin/analytics', 'admin_analytics', 'Businesses by industry');
  await shot(admin, '/admin/users', 'admin_users', 'demo_sita');
  await shot(admin, '/admin/data-management', 'data_management', 'Latest import batches');
  await admin.getByRole('tab', { name: 'Import' }).click();
  await admin.getByRole('heading', { name: 'Excel import' }).evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await shot(admin, null, 'data_import');
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
