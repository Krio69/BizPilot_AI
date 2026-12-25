// Renders Lucide icons (from the frontend) and technology marks (simple-icons) to PNG.
// Needs: frontend/node_modules, e2e/node_modules, and `npm install simple-icons` somewhere on NODE_PATH.
const path = require('path');
const root = path.join(__dirname, '../..');
const need = (m) => require(path.join(root, 'frontend/node_modules', m));
const React = need('react');
const { renderToStaticMarkup } = need('react-dom/server');
const lucide = need('lucide-react');
const si = require('simple-icons');
const { chromium } = require(path.join(root, 'e2e/node_modules/playwright-core'));
const OUT = path.join(__dirname, '../assets/icons');

const ICONS = ['Rocket', 'Compass', 'Wallet', 'ShieldCheck', 'Users', 'Bot', 'ChartNoAxesCombined', 'FileText', 'Search', 'Calculator',
  'Scale', 'Puzzle', 'Lock', 'LayoutDashboard', 'Database', 'ClipboardList', 'Building2', 'MapPin', 'Upload', 'CircleCheck', 'Bell', 'UserRound', 'Briefcase', 'Store', 'Lightbulb', 'TrendingUp'];
const BRANDS = ['react', 'vite', 'tailwindcss', 'javascript', 'reactrouter', 'chartdotjs', 'python', 'django', 'sqlite', 'postgresql', 'googlegemini', 'vitest'];

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const page = await browser.newPage({ viewport: { width: 256, height: 256 } });
  const save = async (svg, name) => {
    await page.setContent(`<style>body{margin:0;background:transparent}svg{width:256px;height:256px;display:block}</style>${svg}`);
    await page.screenshot({ path: path.join(OUT, `${name}.png`), omitBackground: true });
  };
  for (const name of ICONS) {
    for (const [suffix, color] of [['', '#6D4AFF'], ['_white', '#FFFFFF']]) {
      await save(renderToStaticMarkup(React.createElement(lucide[name], { color, strokeWidth: 1.8 })), name + suffix);
    }
  }
  for (const slug of BRANDS) {
    const icon = si[`si${slug[0].toUpperCase()}${slug.slice(1)}`];
    if (!icon) { console.log('no logo for', slug); continue; }
    await save(`<svg viewBox="0 0 24 24" fill="#${icon.hex}" xmlns="http://www.w3.org/2000/svg"><path d="${icon.path}"/></svg>`, `brand_${slug}`);
  }
  await browser.close();
})();
