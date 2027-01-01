# Yardly

Yardly is a local outdoor-services marketplace connecting homeowners with independent yard-care professionals.

The project is being rebuilt as a responsive React + Vite frontend and a Python FastAPI backend. The product direction is a national marketplace with a commission-based revenue model.

## Project structure

- `src/` — React frontend
- `backend/app/main.py` — FastAPI application and API routes
- `backend/app/database.py` — SQLite persistence and initial service catalogue
- `backend/tests/` — backend API and database regression tests
- `backend/data/` — local SQLite database (created automatically and not committed)

## Keep your computer and GitHub in sync

GitHub is the saved, shared copy of Yardly. A change made in a Codespace or on your computer is **not** saved to GitHub until it is committed and pushed. A GitHub commit is **not** copied onto your computer until you pull it.

For a fresh local copy on Windows, install Git, open PowerShell in the folder where you want Yardly, and run:

```powershell
git clone https://github.com/bevers22-coder/Yardly-V5CHPT.git
cd Yardly-V5CHPT
git checkout main
git pull origin main
```

For an existing Yardly folder, open its terminal and run:

```powershell
git status
git fetch origin
git checkout main
git pull --ff-only origin main
git log -1 --oneline
```

The final command should show the newest commit from GitHub. If Git says there are local changes or a merge conflict, stop before using reset/force commands; those can discard work. Save your local edits first, then resolve the conflict.

To save your own edits back to GitHub:

```powershell
git add .
git commit -m "Describe the Yardly change"
git push origin main
```

In GitHub Codespaces, use the same commands in the integrated terminal. Changes in a Codespace are stored in that Codespace until committed and pushed; they are not automatically downloaded to your Windows computer. You can also download the current repository as a ZIP from [the main branch](https://github.com/bevers22-coder/Yardly-V5CHPT/archive/refs/heads/main.zip).

For a complete step-by-step guide, see [docs/SAVING_AND_SYNCING.md](docs/SAVING_AND_SYNCING.md).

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
- `POST /api/provider-applications` — accepts a professional's business/contact details and selected services as a private, pending-review application. It requires explicit contact consent and records the consent timestamp. Applicants can list up to 9 additional ZIP codes they serve; approved providers can appear in searches across every submitted service-area ZIP.
- `GET /api/providers?service_id=lawn-care&zip_code=60540` — returns approved professionals matching the exact service and ZIP code; pending applications are never included.
- `GET /api/providers/{provider_id}` — returns an approved public profile, including services, service areas, and availability; private contact details are excluded.
- `GET /api/provider/profile` — returns the authenticated professional's own profile for editing when a valid staff-issued bearer token is supplied.
- `PATCH /api/provider/profile` — lets an approved professional update their public profile with a private bearer token issued by trusted staff. Editable fields include business name, introduction, services, service ZIP codes, availability note, and whether they are accepting new work.
- `POST /api/accounts` — creates a household or teen account; teen registration requires a separate parent/guardian email.
- `POST /api/sessions`, `GET /api/accounts/me`, and `DELETE /api/sessions/current` — sign in, inspect the current account, and revoke the current session.
- `GET /api/jobs` and `GET /api/jobs/{job_id}` — browse approved public jobs without signing in.
- `POST /api/jobs` and `GET /api/account/jobs` — let an active household submit a job for review and view its own jobs.
- `POST /api/jobs/{job_id}/applications` and `GET /api/account/applications` — let an active teen apply and review their own application history.
- `GET /api/account/jobs/{job_id}/applications` — returns limited applicant details to the household that owns the job.
- `PATCH /api/account/applications/{application_id}` — lets the owning household accept or decline a pending application. Accepting one applicant atomically fills the job and declines the remaining pending applications.

Example request:

```json
{
  "service_id": "lawn-care",
  "zip_code": "60540"
}
```

A saved search is only an expression of interest. It does not contact providers or book a service. The marketplace backend now includes household and teen account records, password hashing, expiring/revocable bearer sessions, guardian-approval and email-verification status gates, household job posting, staff-reviewed job publication, and teen job applications. Public job browsing is read-only and does not require an account. Staff actions are protected by the `YARDLY_ADMIN_API_KEY` server-side secret. Important launch limitations remain: there is no email delivery/verification link or password recovery flow yet, guardian approval is currently a staff moderation action rather than a verified guardian portal, and identity verification, messaging, payments, rate limiting, and abuse monitoring still need to be built. The React preview now connects to the account, job-posting, application-history, and household application-review APIs. Sessions are held in browser session storage for this early preview; a production authentication review and stronger session-delivery controls are still required. Do not treat the current status flags as proof of identity or use the preview for real teen/customer activity. Provider applications remain private until reviewed and approved; the interim provider profile token is separate from the household/teen account system.

## Mobile-friendly preview and navigation

The React interface is responsive down to narrow phone widths and includes a fixed four-item mobile navigation bar for Home, Explore, Post, and Account. The public preview remains browseable without signing in; it loads approved live jobs from the API and clearly labels sample tasks if the API is unavailable. Signup, login, job posting, teen applications, household application review, and account activity are connected to the backend. This is responsive web UI, not a native iOS or Android app.

## Run backend tests

From the `backend/` directory with the virtual environment active:

```bash
python -m unittest discover -s tests -v
```

## Product roadmap

1. Establish the API, service catalogue, and persistent database.
2. Add secure homeowner and professional accounts, application moderation, spam protection, and privacy controls.
3. Expand professional self-service profile management, service areas, and availability (initial token-protected profile editing is now implemented).
4. Build job posting, applications, and basic household application decisions (initial posting and application review APIs/UI are now implemented); scheduling remains future work.
5. Add messaging, notifications, reviews, and trust/safety workflows.
6. Integrate payments and the marketplace commission workflow.
7. Add production security, automated tests, monitoring, and deployment.

Never commit passwords, API keys, local database files, or `.env` files.


## Run the complete app with Docker

The repository includes a production-style single-container build. It compiles the React frontend, runs the FastAPI backend, and serves both from one origin.

Requirements: Docker Desktop or Docker Engine with the Compose plugin.

From the repository root:

```bash
docker compose up --build
```

Then open `http://localhost:8000`. The API documentation is at `http://localhost:8000/docs`, and the health check is at `http://localhost:8000/api/health`.

Stop the app with `Ctrl+C`. The named Docker volume `yardly_data` keeps the SQLite database when the container is recreated. To intentionally erase this local test data, run `docker compose down --volumes`.

For a hosted deployment, use a platform that supports Docker containers and persistent storage. Keep the `/data` mount persistent; otherwise SQLite data may disappear when a host replaces the container. SQLite is suitable for this early single-instance preview, not the final national marketplace. Before accepting real customers or public provider applications at scale, move to managed PostgreSQL, add authentication and role-based application moderation, rate limiting/CAPTCHA, privacy controls and a published privacy policy, and operational monitoring. The current application form is an early-access intake flow, not a secure professional account.

## About Streamlit hosting

Yardly's current interface is React + Vite, with a FastAPI backend. Streamlit Community Cloud runs Streamlit Python applications; it does not directly host this React application from the current entry point. The Docker setup above preserves the existing interface and is the intended launch path for this codebase. We can build a separate Streamlit version if that is specifically required, but that would mean rebuilding the interface rather than simply uploading this repository.

## Deployment configuration

- `YARDLY_DATABASE_PATH` — SQLite file path. The container defaults to `/data/yardly.sqlite3`.
- `YARDLY_CORS_ORIGINS` — optional comma-separated list of trusted browser origins when the frontend and API are hosted separately. When the app is served from the same origin by the Docker image, no extra production CORS origin is needed.

Do not put secrets in frontend environment variables. Anything bundled into a Vite frontend is visible to visitors.


## Preview launch checklist and smoke test

See [docs/LAUNCH_CHECKLIST.md](docs/LAUNCH_CHECKLIST.md) for hosting requirements and launch safeguards, and [docs/PROVIDER_REVIEW.md](docs/PROVIDER_REVIEW.md) for the trusted local application-review workflow.

After starting the Docker container, run the read-only smoke test from the repository root:

```bash
python scripts/smoke_test.py http://127.0.0.1:8000
```

It checks that the homepage is served, the API and SQLite database are healthy, the service catalogue loads, and invalid ZIP input is rejected. It does not create a search record.

## Deploy a free preview on Render

The repository includes a Render Blueprint at `render.yaml`. The Blueprint explicitly sets `rootDir: .` so Docker builds from the repository root.

**Important for an already-created manual Web Service:** changing `render.yaml` does not automatically change that service's dashboard settings unless the service is managed by a linked Blueprint. If its deploy log says `Root directory 'App.jsx' does not exist`, open that service's **Settings → Build & Deploy → Root Directory**, clear the value completely (leave it blank), save, and redeploy. Keep Dockerfile Path as `./Dockerfile` and Docker Context Directory as `.`. Alternatively, create a new Blueprint from this repository; do not assume a manually-created service has adopted the Blueprint settings.

To create a new preview using the Blueprint:

1. Open [Render](https://render.com/) and sign in with GitHub.
2. Choose **New → Blueprint**.
3. Connect `bevers22-coder/Yardly-V5CHPT` and select the `main` branch.
4. Review the Blueprint. It creates one Docker web service named `yardly` using the existing `Dockerfile`.
5. Confirm the service uses the **Free** plan, then deploy the Blueprint.
6. When deployment finishes, open the service URL and check that the homepage loads. The health check uses `/api/health`.

**Preview-only data warning:** The free Render plan does not support persistent disks. This Blueprint therefore stores its temporary SQLite database at `/tmp/yardly.sqlite3`. Data such as provider applications and saved searches can be lost when the service restarts, spins down, or redeploys. Do not use this preview for real customer information or live marketplace operations. Persistent storage requires a paid service, or we must first migrate the application to a managed database such as PostgreSQL. No paid service or database is created by this Blueprint.
