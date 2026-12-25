# Installation (Windows PowerShell)

Needs Python 3.13 and Node.js 20 or newer. All commands run in the `BizPilot_AI` folder.

## 1. Python environment
```powershell
py -3.13 -m venv .venv            # skip if .venv already exists
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
```
If activation is blocked, use `.\.venv\Scripts\python.exe` wherever you see `python`.

## 2. Settings
Only if you have no `.env` yet (never overwrite an existing one):
```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -c "import secrets; print(secrets.token_urlsafe(60))"
```
Put the printed value in `DJANGO_SECRET_KEY` and keep `DEBUG=true` for local work.

## 3. Database
SQLite is used when `DATABASE_URL` is empty. For PostgreSQL, create an empty database and set
`DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/bizpilot`.
```powershell
python backend\manage.py backup_db     # SQLite with existing data: back up first
python backend\manage.py migrate
python backend\manage.py createsuperuser
```

## 4. Gemini (optional)
Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`, then restart Django. `gemini-3.5-flash-lite` was tested successfully on 24 December 2026. Without a key, the advisor gives rule-based guidance. Read the data-use note in [the security checklist](documentation/SECURITY_CHECKLIST.md) before entering real business data.

## 5. Start
```powershell
python backend\manage.py runserver 127.0.0.1:8000
```
Second window:
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. Without SMTP settings, verification and password-reset links are printed in the Django window.

## 6. Test
```powershell
python backend\manage.py test core
cd frontend; npm test; npm run build
```
Browser journeys need Git Bash for the server script, installed Microsoft Edge, and the workbook in your Downloads folder (or `BIZPILOT_WORKBOOK` set). The advisor steps make real Gemini calls.
```powershell
cd frontend; npm run build; cd ..
bash e2e/server.sh                 # window 1
cd e2e; npm install; npm test      # window 2
```

## 7. Reference data
Sign in as the administrator, open **Data Management → Import**, preview `BizPilot_merged_data.xlsx`, import, then check and approve rows under **Review**. See the [admin guide](documentation/ADMIN_GUIDE.md).
