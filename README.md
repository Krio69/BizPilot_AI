# BizPilot AI

Business setup, planning and growth advisory platform for Nepal. Two journeys (new and existing business owners), guided questions, a personalised dashboard, deterministic financial calculations, a Gemini advisor, editable PDF reports, and a separate administrator dashboard with user, business and analytics views and review of Excel reference data.

**Status: ready for a supervised pilot after the blockers in [ROADMAP.md](ROADMAP.md) are cleared. Not ready for public commercial launch.** It is a planning aid, not legal, tax or financial advice.

## Run locally (Windows PowerShell)

Already set up? Two PowerShell windows, both in `BizPilot_AI`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe backend\manage.py migrate
.\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000
```

```powershell
cd frontend
npm run dev
```

Open http://localhost:5173. First-time setup: [INSTALLATION.md](INSTALLATION.md).

## Layout

| Folder | Contents |
|---|---|
| `backend/core` | Django 5.2 + DRF app: models, API, finance engine, questionnaire, reports, PDF, importer, AI service |
| `frontend/src` | React 18 + Vite 6 + Tailwind |
| `e2e` | Browser journeys (Microsoft Edge) against a disposable database |
| `documentation` | [User](documentation/USER_GUIDE.md), [admin](documentation/ADMIN_GUIDE.md), [API](documentation/API_DOCUMENTATION.md), [database](documentation/DATABASE_DESIGN.md), [architecture](documentation/SYSTEM_ARCHITECTURE.md), [deployment](documentation/DEPLOYMENT_GUIDE.md), [security](documentation/SECURITY_CHECKLIST.md), [testing](documentation/TESTING_REPORT.md) |

## Copyright
Built by Kripesh Bhele. © 2026 Kripesh Bhele. All rights reserved. See [LICENSE](LICENSE).
