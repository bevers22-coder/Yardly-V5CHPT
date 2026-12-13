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


## Health and deployment

`GET /api/health` checks that the API can query its database and reports whether a compiled frontend is present. A failed database check returns HTTP 503 so hosting platforms can detect an unhealthy instance.

The root Dockerfile builds the React frontend and packages it with this API. The container expects persistent storage at `/data` and uses `YARDLY_DATABASE_PATH=/data/yardly.sqlite3`. See the repository README for the Docker Compose launch instructions.

For local development, Vite still serves the frontend on port 5173 and proxies `/api` to port 8000. The Docker image is the combined production-style preview.
