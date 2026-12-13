# Yardly Preview Launch Checklist

This is a launch checklist for a controlled early-access preview, not a declaration that Yardly is production-ready for public marketplace transactions.

## Choose the correct hosting type

The current app is a React + Vite frontend served by a FastAPI Python backend. Use a host that supports Docker containers and persistent disk/volume storage. Streamlit Community Cloud is not a compatible host for this repository as-is: it expects a Streamlit Python app, while this project starts with a Dockerfile and serves a React website through FastAPI.

Do not replace the existing React app with a Streamlit rewrite just to make it fit a host. If Streamlit is a hard requirement, plan a separate Streamlit frontend that calls the same API.

## Before deploying

- [ ] Confirm the intended branch is `main`.
- [ ] Pull the latest code and confirm the Dockerfile, docker-compose.yml, backend/, src/, package.json, and index.html are present.
- [ ] Run the GitHub Actions checks and confirm frontend, backend, and Docker jobs pass.
- [ ] Configure a persistent disk mounted at `/data`.
- [ ] Set `YARDLY_DATABASE_PATH=/data/yardly.sqlite3`.
- [ ] Set the host's web service to listen on the supplied `PORT` environment variable. The Docker command already uses `${PORT:-8000}`.
- [ ] Use HTTPS at the hosting provider.
- [ ] Do not add credentials or API keys to frontend code or commit them to Git.

## Local container rehearsal

From the repository root:

```bash
docker compose up --build
```

Open `http://localhost:8000`. In a second terminal, run:

```bash
python scripts/smoke_test.py http://127.0.0.1:8000
```

The smoke test checks the health endpoint, verifies the frontend is being served, checks the service catalogue, and confirms invalid ZIP input is rejected.

Stop with `Ctrl+C`. Re-run `docker compose up` and check the health endpoint again. The named `yardly_data` volume should preserve the local SQLite database across container recreation. Do not use `docker compose down --volumes` unless intentionally deleting this test data.

## After deploying

- [ ] Open the public HTTPS homepage on desktop and mobile.
- [ ] Confirm CSS, images/illustrations, navigation, theme toggle, and service cards render.
- [ ] Open `/api/health` and confirm HTTP 200, database connected, and frontend true.
- [ ] Open `/api/services` and confirm the four seeded services are returned.
- [ ] Submit a five-digit ZIP search in the UI and confirm the success message.
- [ ] Submit an invalid ZIP and confirm it is rejected.
- [ ] Restart/redeploy the service and verify the database still reports healthy.
- [ ] Review hosting logs for startup errors and failed requests.

## Current product limitations

- A saved search stores service + ZIP interest only.
- No professional is contacted and no job is created.
- Provider profiles, provider matching, homeowner accounts, professional accounts, quotes, booking, messaging, reviews, and payments are not implemented.
- SQLite is suitable only for a small, single-instance preview with persistent storage. Before a larger public launch, migrate to managed PostgreSQL and add authentication, authorization, rate limiting, privacy controls, backups, monitoring, and abuse prevention.

## Rollback

If a deployment fails, redeploy the previous known-good image/commit. Do not delete the persistent data volume as part of a routine rollback. Keep database backups before any schema migration.
