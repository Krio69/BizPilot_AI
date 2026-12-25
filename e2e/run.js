// Browser journeys against e2e/server.sh. Uses installed Microsoft Edge; the advisor steps call Gemini.
const { chromium } = require('playwright-core');
const fs = require('fs');
const axeSource = require('axe-core').source;

const BASE = 'http://127.0.0.1:8765';
const path = require('path');
const WORKBOOK = process.env.BIZPILOT_WORKBOOK || path.join(require('os').homedir(), 'Downloads', 'BizPilot_merged_data.xlsx');
const OUT = path.join(__dirname, 'out');
fs.mkdirSync(OUT, { recursive: true });
const results = [];
const problems = [];
const violations = {};

async function step(name, fn) {
  try { await fn(); results.push(['PASS', name]); }
  catch (e) { results.push(['FAIL', name, e.message.split('\n').slice(0, 3).join(' | ')]); }
  console.log(results.at(-1).join('  '));
}

async function newPage(browser, viewport) {
  const context = await browser.newContext({ viewport, acceptDownloads: true });
  const page = await context.newPage();
  page.setDefaultTimeout(30000);
  page.on('pageerror', (e) => problems.push(`pageerror: ${e.message}`));
  page.on('console', (m) => { if (m.type() === 'error') problems.push(`console: ${m.text().slice(0, 200)}`); });
  page.on('response', (r) => { if (r.status() >= 500) problems.push(`HTTP ${r.status()} ${r.url()}`); });
  return page;
}

async function axe(page, label) {
  await page.waitForTimeout(600);
  await page.evaluate(axeSource);
  const found = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ['wcag2a', 'wcag2aa'] })).violations
    .map((v) => ({ id: v.id, impact: v.impact, count: v.nodes.length, sample: v.nodes[0].html.slice(0, 120) })));
  for (const v of found) violations[v.id] = { ...v, page: label };
}

const click = (page, name) => page.getByRole('button', { name }).click();
const nav = (page, name) => page.getByRole('link', { name, exact: true }).click();

async function register(page, username, roleName) {
  await page.goto(`${BASE}/register`);
  await page.getByText(roleName, { exact: true }).click();
  await page.getByLabel(/^Username/).fill(username);
  await page.getByLabel(/^Email/).fill(`${username}@example.org`);
  await page.getByLabel(/^Password/).fill('Kathmandu-Trail-2026');
  await page.getByRole('checkbox').check();
  await click(page, 'Create account');
}

/** Walk every question group, filling visible fields from the answer sheet. */
async function answer(page, sheet) {
  for (let i = 0; i < 8; i += 1) {
    await page.locator('form h2').waitFor();
    const title = await page.locator('form h2').innerText();
    for (const [key, value] of Object.entries(sheet)) {
      const field = page.locator(`#field-${key}`);
      if (!(await field.count())) continue;
      if ((await field.evaluate((el) => el.tagName)) === 'SELECT') await field.selectOption(value);
      else await field.fill(value);
    }
    const finish = page.getByRole('button', { name: /Finish and see my plan/ });
    if (await finish.count()) { await finish.click(); return; }
    await page.getByRole('button', { name: /Save and continue/ }).click();
    await page.waitForFunction((old) => document.querySelector('form h2')?.innerText !== old, title);
  }
  throw new Error('questionnaire did not finish');
}

async function downloadPdf(page, buttonName) {
  const [download] = await Promise.all([page.waitForEvent('download'), click(page, buttonName)]);
  const bytes = fs.readFileSync(await download.path());
  if (bytes.subarray(0, 4).toString() !== '%PDF') throw new Error('not a PDF');
  fs.copyFileSync(await download.path(), `${OUT}/${download.suggestedFilename()}`);
}

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });

  // ---- Administrator ----
  const admin = await newPage(browser, { width: 1366, height: 900 });
  await step('admin: sign in', async () => {
    await admin.goto(BASE);
    await admin.getByLabel(/^Username/).fill('e2eadmin');
    await admin.getByLabel(/^Password/).fill('Disposable-Admin-Phrase-42');
    await click(admin, 'Sign in');
    await admin.getByRole('heading', { name: 'Admin overview' }).waitFor();
    if (!admin.url().endsWith('/admin/dashboard')) throw new Error(`landed on ${admin.url()}`);
  });
  await step('admin: empty platform shows empty states', async () => {
    await admin.getByText('No data available yet.').first().waitFor();
    await axe(admin, 'admin overview empty');
    await nav(admin, 'Data Management');
  });
  await step('admin: preview and import the real workbook', async () => {
    await admin.getByRole('tab', { name: 'Import' }).click();
    await admin.getByLabel('Workbook').setInputFiles(WORKBOOK);
    await click(admin, 'Preview');
    await admin.getByText(/new, 0 changed/).waitFor({ timeout: 90000 });
    await axe(admin, 'admin import');
    await click(admin, 'Import to review queue');
    await click(admin, 'Confirm');
    await admin.getByText(/records added for review/).waitFor({ timeout: 90000 });
  });
  await step('admin: review records, approve a page of Items, reject one', async () => {
    await admin.getByRole('tab', { name: 'Review' }).click();
    await admin.getByLabel('Worksheet').selectOption('Items');
    await admin.getByText(/records · 0 selected/).waitFor();
    await admin.getByRole('checkbox', { name: /^Select / }).first().waitFor();
    await click(admin, 'Select page');
    await admin.getByLabel('Review comment').fill('E2E test approval on a throwaway database');
    await click(admin, 'Approve');
    await click(admin, 'Confirm');
    await admin.getByText(/updated/).waitFor({ timeout: 60000 });
    await admin.getByText(/· 0 selected/).waitFor();
    await admin.getByRole('checkbox', { name: /^Select / }).first().check();
    await click(admin, 'Reject');
    await click(admin, 'Confirm');
    await admin.getByText('1 updated').waitFor();
    await axe(admin, 'admin review');
  });
  await step('admin: users and audit history', async () => {
    await nav(admin, 'User Management');
    await admin.getByRole('cell', { name: 'e2eadmin' }).waitFor();
    await nav(admin, 'Activity Logs');
    await admin.getByRole('cell', { name: 'reference.import' }).waitFor();
    await admin.getByRole('cell', { name: 'reference.review' }).first().waitFor();
  });

  // ---- New entrepreneur ----
  const user = await newPage(browser, { width: 1366, height: 900 });
  await step('new: register and name the idea', async () => {
    await user.goto(`${BASE}/register`);
    await axe(user, 'register');
    await register(user, 'e2enew', 'New Business Owner');
    await user.locator('#start').fill('Lalitpur Momo Cafe');
    await click(user, /Begin guided questions/);
  });
  await step('new: save progress, reload, resume', async () => {
    await user.locator('#field-business_type').fill('Restaurant');
    await user.locator('#field-industry').selectOption('Hospitality');
    await click(user, 'Save progress');
    await user.getByText('Progress saved').waitFor();
    await user.reload();
    await user.locator('form h2').waitFor();
    await user.getByRole('button', { name: 'Your business', exact: true }).click();
    if ((await user.locator('#field-business_type').inputValue()) !== 'Restaurant') throw new Error('answer lost');
    await axe(user, 'questionnaire');
  });
  await step('new: complete all questions', async () => {
    await answer(user, {
      business_type: 'Restaurant', industry: 'Hospitality', district: 'Lalitpur', province: 'Bagmati',
      premises_type: 'rented', monthly_rent: '40000', deposit_months: '3', products: 'Momo and tea', customers: 'Students and office workers',
      service_mode: 'Both', investment_budget: '1500000', available_capital: '800000', expected_employees: '3',
      revenue_expected: '350000', revenue_low: '220000', revenue_high: '450000', objectives: 'Break even within a year', launch_date: '2027-04-01',
    });
    await user.getByRole('heading', { name: 'Startup roadmap' }).waitFor();
  });
  await step('new: startup cost from price list and by hand', async () => {
    await nav(user, 'Business costs');
    await user.getByRole('button', { name: /^Add (?!$)/ }).nth(1).waitFor();
    await user.locator('button[aria-label^="Add "]').first().click();
    await user.getByRole('cell', { name: /Approved reference #/ }).waitFor();
    await user.getByRole('button', { name: 'Add', exact: true }).click();
    await user.locator('#field-name').fill('Kitchen fit-out');
    await user.locator('#field-category').selectOption('Assets and equipment');
    await user.locator('#field-minimum').fill('500000');
    await user.locator('#field-maximum').fill('700000');
    await click(user, 'Save');
    await user.getByRole('cell', { name: 'Kitchen fit-out' }).waitFor();
    await axe(user, 'costs');
  });
  await step('new: staff, finance and compliance checklist', async () => {
    await nav(user, 'Employment planning');
    await user.getByRole('button', { name: 'Add', exact: true }).click();
    await user.locator('#field-position').fill('Cook');
    await user.locator('#field-count').fill('2');
    await user.locator('#field-monthly_salary').fill('25000');
    await click(user, 'Save');
    await user.getByRole('cell', { name: 'Cook' }).waitFor();
    await nav(user, 'Financial planning');
    await user.locator('#field-contingency_percent').fill('10');
    await click(user, 'Save and recalculate');
    await user.getByText('Saved and recalculated').waitFor();
    await axe(user, 'finance');
    await nav(user, 'Registration & compliance');
    await click(user, 'Build starter checklist');
    await user.getByText(/tasks added/).waitFor();
  });
  await step('new: dashboard figures', async () => {
    await nav(user, 'Dashboard');
    await user.getByText('Estimated startup investment').waitFor();
    await user.getByText('Funding gap', { exact: true }).waitFor();
    await user.waitForTimeout(1500);
    await user.screenshot({ path: `${OUT}/dashboard.png`, fullPage: true });
    await axe(user, 'dashboard');
  });
  await step('new: advisor answers and remembers (live Gemini)', async () => {
    await nav(user, 'AI Business Advisor');
    const box = user.getByLabel('Your question');
    await box.fill('What should I check first before renting a shop?');
    await click(user, 'Send');
    await user.locator('.mr-8').first().waitFor({ timeout: 90000 });
    await box.fill('And what about the second thing after that?');
    await click(user, 'Send');
    await user.locator('.mr-8').nth(1).waitFor({ timeout: 90000 });
    fs.writeFileSync(`${OUT}/advisor.txt`, (await user.locator('.mr-8').allInnerTexts()).join('\n\n-----\n\n'));
    await axe(user, 'advisor');
    await user.reload();
    await user.getByRole('button', { name: /^What should I check first/ }).click();
    await user.locator('.mr-8').nth(1).waitFor();
  });
  await step('new: report with AI section, edit, save, PDF', async () => {
    await nav(user, 'Reports');
    await user.getByRole('checkbox', { name: 'Include AI recommendations' }).check();
    await click(user, 'Generate report');
    await user.getByRole('heading', { name: /AI recommendations/ }).waitFor({ timeout: 120000 });
    await user.locator('textarea[aria-labelledby="h-concept"]').fill('A small cafe serving students.');
    await click(user, 'Save');
    await user.getByText('Edited by you (was: Your information)').waitFor();
    await axe(user, 'reports');
    await downloadPdf(user, 'PDF');
  });

  // ---- Existing owner, on a phone-sized screen ----
  const phone = await newPage(browser, { width: 390, height: 844 });
  const menu = async (name) => { await click(phone, 'Toggle navigation'); await nav(phone, name); };
  await step('existing (mobile): register and complete questions', async () => {
    await register(phone, 'e2eowner', 'Existing Business Owner');
    await phone.locator('#start').fill('Patan Hardware');
    await click(phone, /Begin guided questions/);
    await answer(phone, {
      business_type: 'Hardware shop', industry: 'Trading and retail', years_operating: '6', district: 'Lalitpur', premises_type: 'rented',
      products: 'Paint and tools', customers: 'Builders', expected_employees: '4', monthly_revenue: '900000', monthly_expenses: '760000',
      challenges: 'Slow stock movement', objectives: 'Improve margin',
    });
    await phone.getByRole('heading', { name: 'Improvement steps' }).waitFor();
    await phone.getByText('NPR 1,40,000').first().waitFor();
    await axe(phone, 'mobile dashboard');
    await phone.screenshot({ path: `${OUT}/mobile.png` });
    const overflow = await phone.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (overflow > 2) throw new Error(`page scrolls sideways by ${overflow}px`);
  });
  await step('existing (mobile): advisor growth strategy (live Gemini)', async () => {
    await menu('AI Business Advisor');
    await click(phone, 'Draft a 90-day growth plan.');
    await phone.locator('.mr-8').first().waitFor({ timeout: 90000 });
  });
  await step('existing (mobile): performance report PDF', async () => {
    await menu('Reports');
    await click(phone, 'Generate report');
    await phone.getByRole('heading', { name: /30\/60\/90/ }).waitFor();
    await downloadPdf(phone, 'PDF');
  });
  await step('existing (mobile): no sideways scroll on any page', async () => {
    const wide = [];
    for (const name of ['Guided setup', 'Business costs', 'Financial planning', 'Employment planning', 'Premises', 'Registration & compliance', 'Plan draft', 'My businesses', 'Settings']) {
      await menu(name);
      await phone.waitForTimeout(700);
      const overflow = await phone.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      if (overflow > 2) wide.push(`${name} ${overflow}px`);
      await axe(phone, name);
    }
    if (wide.length) throw new Error(wide.join(', '));
  });
  await step('isolation: owner cannot open the other user data or admin', async () => {
    const status = await phone.evaluate(async () => {
      const headers = { Authorization: `Token ${localStorage.getItem('bizpilot_token')}` };
      const get = async (url) => (await fetch(url, { headers })).status;
      return [await get('/api/businesses/1/dashboard/'), await get('/api/reports/1/report.pdf'), await get('/api/admin/users/'), await get('/django-admin/'),
        await get('/api/admin/dashboard/overview/'), await get('/api/admin/businesses/1/')];
    });
    if (status[0] !== 403 || status[1] !== 404 || status[2] !== 403 || status[4] !== 403 || status[5] !== 403) throw new Error(`statuses ${status}`);
  });
  await step('roles: an owner typing an admin address gets access denied', async () => {
    for (const address of ['/admin', '/admin/dashboard', '/admin/users']) {
      await phone.goto(`${BASE}${address}`);
      await phone.getByRole('heading', { name: /Access denied/ }).waitFor();
    }
    await axe(phone, 'access denied');
    await phone.goto(`${BASE}/dashboard/registration`);
    await phone.getByRole('heading', { name: /compliance/i }).first().waitFor();
    if (!phone.url().endsWith('/compliance')) throw new Error(`alias went to ${phone.url()}`);
  });
  await step('account: data export, logout, login again', async () => {
    const [download] = await Promise.all([phone.waitForEvent('download'), (async () => { await menu('Settings'); await click(phone, 'Download my data'); })()]);
    if (!JSON.parse(fs.readFileSync(await download.path())).businesses.length) throw new Error('empty export');
    await click(phone, 'Log out');
    await phone.getByLabel(/^Username/).fill('e2eowner');
    await phone.getByLabel(/^Password/).fill('Kathmandu-Trail-2026');
    await click(phone, 'Sign in');
    await phone.locator('header select').waitFor();
  });

  // ---- Administrator again, now with real users and businesses ----
  await step('admin: dashboard figures and charts survive a refresh', async () => {
    await admin.goto(`${BASE}/admin/dashboard`);
    await admin.reload();
    await admin.getByRole('heading', { name: 'Admin overview' }).waitFor();
    await admin.getByRole('img', { name: 'Businesses by industry' }).waitFor();
    await admin.getByRole('img', { name: 'Users by role' }).waitFor();
    await admin.getByRole('img', { name: 'User growth' }).waitFor();
    const users = await admin.locator('p:text-is("Registered users") + p').innerText();
    const businesses = await admin.locator('p:text-is("Businesses") + p').innerText();
    if (users !== '3' || businesses !== '2') throw new Error(`users ${users}, businesses ${businesses}`);
    await admin.getByLabel('Growth period').selectOption('month');
    await admin.getByLabel('Location level').selectOption('province');
    await admin.waitForTimeout(1500);
    await admin.screenshot({ path: path.join(OUT, 'admin.png'), fullPage: true });
    await axe(admin, 'admin overview');
    await admin.goto(`${BASE}/dashboard`);
    await admin.getByRole('heading', { name: 'Admin overview' }).waitFor();
  });
  await step('admin: analytics, business detail, deactivate and reactivate a user', async () => {
    await nav(admin, 'Analytics');
    await admin.getByRole('img', { name: 'Platform activity (all time)' }).waitFor();
    await admin.getByRole('img', { name: 'Business types' }).waitFor();
    await admin.waitForTimeout(800);
    await admin.screenshot({ path: path.join(OUT, 'analytics.png'), fullPage: true });
    await axe(admin, 'admin analytics');
    await nav(admin, 'Business Management');
    await admin.getByLabel('Search businesses').fill('Momo');
    await nav(admin, 'Lalitpur Momo Cafe');
    await admin.getByText('Cost items').waitFor();
    await axe(admin, 'admin business');
    await nav(admin, 'User Management');
    await nav(admin, 'e2enew');
    await click(admin, 'Deactivate account');
    await click(admin, 'Confirm');
    await admin.getByRole('button', { name: 'Reactivate account' }).waitFor();
    await click(admin, 'Reactivate account');
    await click(admin, 'Confirm');
    await admin.getByRole('button', { name: 'Deactivate account' }).waitFor();
    await axe(admin, 'admin user');
  });
  await step('admin (mobile): every page fits the screen', async () => {
    await admin.setViewportSize({ width: 390, height: 844 });
    const wide = [];
    for (const name of ['Overview', 'User Management', 'Business Management', 'Analytics', 'Data Management', 'Activity Logs', 'Settings']) {
      await click(admin, 'Toggle navigation');
      await nav(admin, name);
      await admin.waitForTimeout(1200);
      const overflow = await admin.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      if (overflow > 2) wide.push(`${name} ${overflow}px`);
      await axe(admin, `mobile ${name}`);
    }
    if (wide.length) throw new Error(wide.join(', '));
    await click(admin, 'Log out');
    await admin.getByRole('button', { name: 'Sign in' }).waitFor();
  });

  await browser.close();
  console.log('\nFAILED:', results.filter((r) => r[0] === 'FAIL').length, 'of', results.length);
  console.log('BROWSER PROBLEMS:', [...new Set(problems)]);
  console.log('ACCESSIBILITY (WCAG A/AA):', Object.values(violations));
  process.exitCode = results.some((r) => r[0] === 'FAIL') ? 1 : 0;
})();
