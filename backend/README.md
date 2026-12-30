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

## Account and job API foundation

The current API includes the first account and task workflows:

- `POST /api/accounts` — create a `household` or `teen` account.
- `POST /api/sessions` — sign in and receive a bearer token (14-day expiry).
- `GET /api/accounts/me` — read the signed-in account.
- `DELETE /api/sessions/current` — revoke the current session.
- `GET /api/jobs` and `GET /api/jobs/{job_id}` — browse approved, open jobs publicly.
- `POST /api/jobs` — submit a household job for staff review.
- `GET /api/account/jobs` — list the household's own jobs.
- `POST /api/jobs/{job_id}/applications` — submit an application from an eligible teen account.

Passwords are PBKDF2-SHA256 hashed; bearer tokens are stored as SHA-256 hashes and expire after 14 days. New household accounts remain pending email verification. Teen accounts additionally require guardian approval. Jobs remain private in pending review until approved by staff. Public job responses do not include street addresses, phone numbers, or email addresses.

Staff moderation routes require the `YARDLY_ADMIN_API_KEY` environment variable and the `X-Yardly-Admin-Key` request header:

- `POST /api/admin/accounts/{account_id}/moderation` with `{"action":"verify_email"}`, `{"action":"approve_guardian"}`, or `{"action":"suspend"}`.
- `POST /api/admin/jobs/{job_id}/review` with `{"decision":"open"}` or `{"decision":"rejected"}`.

**Important:** the moderation endpoints are a protected staff foundation, not an automated email-verification or guardian-consent workflow. Do not approve a teen account until actual guardian consent has been obtained and recorded through a proper consent process. Payment processing, messaging, identity verification, background/safety checks, guardian portal, and automated email delivery are not implemented. Do not accept real jobs or teen applications until those protections and the relevant legal review are complete.


## Health and deployment

`GET /api/health` checks that the API can query its database and reports whether a compiled frontend is present. A failed database check returns HTTP 503 so hosting platforms can detect an unhealthy instance.

The root Dockerfile builds the React frontend and packages it with this API. The container expects persistent storage at `/data` and uses `YARDLY_DATABASE_PATH=/data/yardly.sqlite3`. See the repository README for the Docker Compose launch instructions.

For local development, Vite still serves the frontend on port 5173 and proxies `/api` to port 8000. The Docker image is the combined production-style preview.
