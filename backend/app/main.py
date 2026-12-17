from datetime import datetime, timezone
import os
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.database import check_database, initialize_database, list_services, save_search

APP_VERSION = "0.3.0"
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "dist"
FRONTEND_INDEX = FRONTEND_DIST / "index.html"

app = FastAPI(
    title="Yardly API",
    description="Backend API for the Yardly local outdoor-services marketplace.",
    version=APP_VERSION,
)

configured_origins = [
    origin.strip()
    for origin in os.getenv("YARDLY_CORS_ORIGINS", "").split(",")
    if origin.strip()
]
allowed_origins = configured_origins or [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"https://.*\.app\.github\.dev",
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

# Initialize the development database and seed the service catalogue.
initialize_database()


class SearchCreate(BaseModel):
    service_id: str = Field(min_length=2, max_length=40, pattern=r"^[a-z0-9-]+$")
    zip_code: str = Field(pattern=r"^\d{5}$")
    project_details: str = Field(default="", max_length=500)
    timeframe: str = Field(default="flexible", pattern=r"^(flexible|this-week|next-week|this-month|planning-ahead)$")


@app.get("/")
def read_root():
    # In a container deployment, FastAPI serves the built React app as well.
    if FRONTEND_INDEX.is_file():
        return FileResponse(FRONTEND_INDEX)
    return {
        "name": "Yardly API",
        "status": "running",
        "docs": "/docs",
        "version": APP_VERSION,
    }


@app.get("/api/health")
def health_check():
    try:
        database = check_database()
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail="Yardly is running, but its database is not ready.",
        ) from error

    return {
        "status": "healthy",
        "service": "yardly-api",
        "version": APP_VERSION,
        "database": database,
        "frontend": FRONTEND_INDEX.is_file(),
    }


@app.get("/api/services")
def get_services():
    """Return the active service catalogue used by the Yardly frontend."""
    return {"services": list_services()}


@app.post("/api/searches", status_code=201)
def create_search(search: SearchCreate):
    """Save a homeowner's service and ZIP-code search intent."""
    service = next(
        (item for item in list_services() if item["id"] == search.service_id),
        None,
    )
    if service is None:
        raise HTTPException(status_code=404, detail="That Yardly service was not found.")

    search_id = str(uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    save_search(
        search_id,
        search.service_id,
        search.zip_code,
        created_at,
        project_details=search.project_details.strip(),
        timeframe=search.timeframe,
    )

    return {
        "id": search_id,
        "status": "saved",
        "service": service["name"],
        "zip_code": search.zip_code,
        "project_details": search.project_details.strip(),
        "timeframe": search.timeframe,
        "created_at": created_at,
        "message": "Your search was saved. Provider matching is not available yet, and no professionals have been contacted.",
    }


# Keep the API routes above this mount so /api requests are never handled as files.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
