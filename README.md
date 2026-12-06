# Yardly

Yardly is a local outdoor-services marketplace connecting homeowners with independent yard-care professionals.

The project is being rebuilt with a React + Vite frontend and a Python FastAPI backend. The long-term product direction is a national marketplace with a commission-based revenue model and a responsive web experience that works well on phones.

## Project structure

- `src/` — React frontend
- `backend/app/` — FastAPI backend
- `backend/requirements.txt` — Python dependencies

## Run the frontend

From the repository root:

```bash
npm install
npm run dev -- --host 0.0.0.0
```

## Run the backend

In a second terminal:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

On Windows PowerShell, activate the backend environment with `.venv\\Scripts\\Activate.ps1`.

The API documentation is available at `/docs`, and the health endpoint is `/api/health`.

## Development roadmap

1. Build the responsive React experience.
2. Establish the API and database foundation.
3. Add homeowner and professional accounts.
4. Build job posting, discovery, applications, and hiring.
5. Add messaging, notifications, reviews, and profiles.
6. Integrate payments and the marketplace commission workflow.
7. Add production security, testing, monitoring, and deployment.

Never commit real passwords, API keys, or `.env` files.
