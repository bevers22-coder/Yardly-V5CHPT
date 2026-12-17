from datetime import datetime, timezone
import os
import re
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.database import check_database, create_professional, find_professionals, initialize_database, list_services, save_search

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


class ProfessionalCreate(BaseModel):
    contact_name: str = Field(min_length=2, max_length=80)
    business_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=6, max_length=254, pattern=r"^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$")
    service_id: str = Field(min_length=2, max_length=40, pattern=r"^[a-z0-9-]+$")
    zip_code: str = Field(pattern=r"^\\d{5}$")
    description: str = Field(default="", max_length=500)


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
        "professionals": find_professionals(search.service_id, search.zip_code),
        "message": "Your request draft was saved. Matching profiles are early-access previews and are not verified. No professionals have been contacted.",
    }


@app.post("/api/professionals", status_code=201)
def register_professional(profile: ProfessionalCreate):
    service = next((item for item in list_services() if item["id"] == profile.service_id), None)
    if service is None:
        raise HTTPException(status_code=404, detail="That Yardly service was not found.")
    profile_id = str(uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    try:
        create_professional(
            profile_id, profile.contact_name.strip(), profile.business_name.strip(),
            profile.email.strip(), profile.service_id, profile.zip_code,
            profile.description.strip(), created_at,
        )
    except Exception as error:
        if "UNIQUE constraint failed" in str(error):
            raise HTTPException(status_code=409, detail="That email already has a profile for this service and ZIP code.") from error
        raise
    return {
        "id": profile_id, "status": "published_preview",
        "business_name": profile.business_name.strip(), "service": service["name"],
        "zip_code": profile.zip_code,
        "message": "Your preview profile is now visible for this service and ZIP code. Yardly has not verified this business.",
    }


@app.get("/api/professionals")
def get_professionals(zip_code: str, service_id: str):
    if not re.fullmatch(r"\\d{5}", zip_code):
        raise HTTPException(status_code=422, detail="Enter a valid five-digit ZIP code.")
    service = next((item for item in list_services() if item["id"] == service_id), None)
    if service is None:
        raise HTTPException(status_code=404, detail="That Yardly service was not found.")
    return {
        "professionals": find_professionals(service_id, zip_code),
        "service": service["name"], "zip_code": zip_code, "verified": False,
        "message": "These are early-access preview profiles, not screened or verified providers.",
    }


# Keep the API routes above this mount so /api requests are never handled as files.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
