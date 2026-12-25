# Testing report (2026-12-24, Windows 11, Python 3.13.5, Node 24)

| Check | Result |
|---|---|
| `manage.py test core` | 61 passed (includes the real workbook import and admin access-control tests) |
| Backend line coverage (`coverage`, tests and migrations excluded) | 91% |
| `manage.py check`, `makemigrations --check` | Clean |
| `manage.py check --deploy` | 2 warnings: HSTS subdomains and preload (domain decision) |
| `npm test` | 25 passed, including role routing, access denial and marked form fields |
| `npm run build` | Succeeds |
| `npm audit` | 0 vulnerabilities |
| `pip-audit` | 1: Pillow GHSA-rr9w-vmjp-9cg9, no fixed release |
| Browser journeys (`e2e`, production mode, Edge) | 23 of 23, including admin and user dashboards, direct-URL denial, refresh, and mobile admin pages |
| Automated WCAG A/AA scan (axe) on the pages visited | No violations |
| Live Gemini (`gemini-3.5-flash-lite`) | Answers received, history remembered |
| Nepali text in PDF | Checked by eye: headings, body, table |

The only browser console errors were the 403 and 404 responses the isolation test provokes on purpose.

## Not tested
PostgreSQL; Linux; a real HTTPS proxy (header handling was simulated with curl); real SMTP delivery; load; other browsers or physical phones; manual screen-reader use; restoring a backup; running the advisor when Gemini quota is exhausted (covered by mocked tests only).

## Manual observation
In one test conversation the advisor stated that 800,000 exceeded 1,500,000. Comparisons are now computed by the server and the later runs were correct, but AI answers are not guaranteed.
