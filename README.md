# WISER — Full-stack workforce intelligence app

WISER is a local full-stack application for workforce skills, talent mobility and workforce planning. The supplied HTML/CSS/JavaScript interface is connected to a FastAPI backend and a persistent SQLite database.

## Requirements

- Python 3.10+
- Chrome, Edge or Firefox
- Internet connection on first run to install Python dependencies

## Run on Windows

1. Extract this folder.
2. Double-click `start-wiser.bat` (or open PowerShell in this folder and run it).
3. Wait for the API server to start at `http://127.0.0.1:8000`.
4. Open `frontend/index.html` using VS Code Live Server (recommended). Do not use a `file://` URL if your browser blocks API requests.
5. Keep the terminal running while using WISER.

## Run on macOS / Linux

From this folder:

```bash
./start-wiser.sh
```

Then serve `frontend/` with a local static server, for example:

```bash
python -m http.server 5500 --directory frontend
```

Open `http://127.0.0.1:5500`.

## Manual setup

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload
```

## Database

SQLite is used so no separate database server is required. On first backend startup, the application creates `backend/wiser.db` and the tables:

- `employees`
- `applicants`
- `dependencies`
- `volunteers`
- `decisions`
- `roi_calculations`

Four employee examples, three applicant examples and four skill-dependency examples are inserted only when each relevant table is empty. All new records and calculation histories persist after refreshes and server restarts.

To reset the demo data, stop the server and delete `backend/wiser.db`. It will be recreated and seeded the next time the backend starts. **This permanently deletes data stored in that local database.**

## API and diagnostics

- App API: `http://127.0.0.1:8000/api`
- Health check: `http://127.0.0.1:8000/api/health`
- Interactive API docs: `http://127.0.0.1:8000/docs`

The frontend uses `http://127.0.0.1:8000/api` by default. If the backend is hosted elsewhere, set `window.WISER_API_URL` before the frontend's main script in `frontend/index.html`.

### API routes

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Backend/database health |
| GET | `/api/dashboard` | Live dashboard counts and risk summary |
| GET, POST | `/api/employees` | List/search and create employees |
| PUT, DELETE | `/api/employees/{id}` | Update/delete employees |
| GET, POST | `/api/applicants` | List/search and create applicants |
| PUT, DELETE | `/api/applicants/{id}` | Update/delete applicants |
| POST | `/api/decisions/compare` | Compare hiring and reskilling; save result |
| GET | `/api/decisions` | Decision history |
| POST | `/api/training/roi` | Calculate ROI; save result |
| GET | `/api/training/roi/history` | ROI history |
| POST | `/api/teams/recommend` | Rank employees by skill overlap |
| GET, POST | `/api/dependencies` | List/create skill dependencies |
| DELETE | `/api/dependencies/{id}` | Delete a dependency |
| GET, POST | `/api/volunteers` | List/create internal mobility requests |
| PATCH | `/api/volunteers/{id}/status` | Update manager review status |

## Important limitations and deployment safety

- Hire-versus-reskill and team matching are transparent rule/keyword-based decision-support calculations, not trained AI. They must not make employment decisions without human review.
- ROI is an estimate based on entered cost and benefit assumptions.
- The UI currently focuses on creating records and running calculations; some update/delete API routes are available without corresponding UI controls.
- This is a local development build, not a production-secured HR system. Before using real employee/applicant data or deploying publicly, implement authentication, role-based access, HTTPS, audit logs, backups, retention/privacy controls, and production database configuration. Do not expose this demo API publicly with real personal data.
