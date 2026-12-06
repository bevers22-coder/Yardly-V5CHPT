# Yardly API

The backend is built with FastAPI.

## Run locally

From the repository root:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

## Useful endpoints

- `GET /` — API status and documentation link
- `GET /api/health` — health check
- `/docs` — interactive API documentation

Database integration, authentication, marketplace routes, and payments will be added in later stages.
