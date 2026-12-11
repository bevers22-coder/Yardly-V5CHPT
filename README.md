# Yardly

Yardly is a local outdoor-services marketplace connecting homeowners with independent yard-care professionals.

The project is being rebuilt as a responsive React + Vite frontend and a Python FastAPI backend. The product direction is a national marketplace with a commission-based revenue model.

## Project structure

- `src/` — React frontend
- `backend/app/main.py` — FastAPI application and API routes
- `backend/app/database.py` — SQLite persistence and initial service catalogue
- `backend/tests/` — backend database tests
- `backend/data/` — local SQLite database (created automatically and not committed)

## Run the app in Codespaces

### 1. Install frontend dependencies

From the repository root:

```bash
npm install
```

### 2. Start the backend

Open a second terminal:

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

The API documentation is available at `http://localhost:8000/docs`.

### 3. Start the frontend

In the repository-root terminal:

```bash
npm run dev -- --host 0.0.0.0
```

Open the forwarded Vite port (5173). Vite proxies `/api` requests to the backend on port 8000.

## Current API

- `GET /api/health` — confirms that the API is running.
- `GET /api/services` — returns the active service catalogue.
- `POST /api/searches` — validates and saves a service + five-digit ZIP-code search to SQLite.

Example request:

```json
{
  "service_id": "lawn-care",
  "zip_code": "60540"
}
```

A saved search is only an expression of interest. It does not contact providers, create a job, or book a service. Provider discovery, accounts, job workflows, messaging, and payments are not implemented yet.

## Run backend tests

From the `backend/` directory with the virtual environment active:

```bash
python -m unittest discover -s tests -v
```

## Product roadmap

1. Establish the API, service catalogue, and persistent database.
2. Build homeowner and professional accounts with secure authentication.
3. Build professional profiles, service areas, and provider discovery.
4. Build job posting, quotes/applications, hiring, and scheduling.
5. Add messaging, notifications, reviews, and trust/safety workflows.
6. Integrate payments and the marketplace commission workflow.
7. Add production security, automated tests, monitoring, and deployment.

Never commit passwords, API keys, local database files, or `.env` files.
