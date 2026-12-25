# Architecture

```
Browser (React) ── /api ──> Django REST ──> SQLite or PostgreSQL
                                  └──> Gemini API (server-side key)
```
Development: Vite serves the UI and proxies `/api`. Production: Django serves the built UI (WhiteNoise) under waitress, behind an HTTPS reverse proxy.

| Module in `backend/core` | Responsibility |
|---|---|
| `views.py`, `accounts.py`, `admin_api.py` | HTTP and permissions |
| `questionnaire.py` | Questions as configuration; add one entry and the UI renders it |
| `finance.py` | All money arithmetic (Decimal). The AI never calculates |
| `planning.py` | Roadmap, observations, suggestions |
| `references.py` | Which approved records apply |
| `reports.py`, `pdf.py` | Report sections with a source label; PDF |
| `importer.py` | Workbook parsing and comparison |
| `ai/` | Provider interface, Gemini client, context, prompt, history, usage |

To add another AI provider, implement `AIProvider` and return it from `ai.advisor.get_provider`.
