from datetime import datetime, timezone
import os
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.database import (
    DATABASE_PATH,
    check_database,
    get_public_provider_profile,
    get_provider_id_for_access_token,
    initialize_database,
    list_providers,
    list_services,
    save_provider_application,
    save_search,
    update_provider_profile,
)

APP_VERSION = "0.4.0"
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "dist"
FRONTEND_INDEX = FRONTEND_DIST / "index.html"

app = FastAPI(
    title="Yardly API",
    description="Backend API for the Yardly local outdoor-services marketplace.",
    version=APP_VERSION,
)

def cors_configuration(origins_value: str | None = None) -> tuple[list[str], str | None]:
    """Use explicit production origins; allow Codespaces only in local development."""
    configured_origins = [
        origin.strip()
        for origin in (origins_value or "").split(",")
        if origin.strip()
    ]
    if configured_origins:
        return configured_origins, None
    return (
        ["http://localhost:5173", "http://127.0.0.1:5173"],
        r"https://.*\.app\.github\.dev",
    )


allowed_origins, allowed_origin_regex = cors_configuration(
    os.getenv("YARDLY_CORS_ORIGINS")
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=allowed_origin_regex,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# Initialize the development database and seed the service catalogue.
initialize_database()


class SearchCreate(BaseModel):
    service_id: str = Field(min_length=2, max_length=40, pattern=r"^[a-z0-9-]+$")
    zip_code: str = Field(pattern=r"^\d{5}$")


class ProviderProfileUpdate(BaseModel):
    business_name: str = Field(min_length=2, max_length=100, strip_whitespace=True)
    description: str = Field(default="", max_length=500)
    primary_zip_code: str = Field(pattern=r"^\d{5}$")
    additional_zip_codes: list[str] = Field(default_factory=list, max_length=9)
    service_ids: list[str] = Field(min_length=1, max_length=4)
    availability_note: str = Field(default="", max_length=240)
    accepting_new_work: bool = True


class ProviderApplicationCreate(BaseModel):
    business_name: str = Field(min_length=2, max_length=100, strip_whitespace=True)
    contact_name: str = Field(min_length=2, max_length=100, strip_whitespace=True)
    email: str = Field(
        min_length=6,
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    phone: str = Field(
        min_length=7,
        max_length=25,
        pattern=r"^\+?[0-9][0-9()\-\s.]{5,23}$",
    )
    description: str = Field(default="", max_length=500)
    zip_code: str = Field(pattern=r"^\d{5}$")
    service_ids: list[str] = Field(min_length=1, max_length=4)
    service_area_zip_codes: list[str] = Field(default_factory=list, max_length=9)
    contact_consent: bool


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

    # Render free filesystems are ephemeral; production SQLite should live under /data.
    try:
        persistent_storage = DATABASE_PATH.resolve().is_relative_to(Path("/data"))
    except OSError:
        persistent_storage = False

    return {
        "status": "healthy",
        "service": "yardly-api",
        "version": APP_VERSION,
        "database": database,
        "frontend": FRONTEND_INDEX.is_file(),
        "storage": {
            "mode": "persistent_mount" if persistent_storage else "ephemeral_or_unmanaged",
            "warning": None if persistent_storage else (
                "SQLite is not configured under /data. Data may be lost when the service "
                "restarts or redeploys; configure a persistent disk before collecting real customer information."
            ),
        },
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
    save_search(search_id, search.service_id, search.zip_code, created_at)

    return {
        "id": search_id,
        "status": "saved",
        "service": service["name"],
        "zip_code": search.zip_code,
        "created_at": created_at,
        "message": "Your search was saved. Provider matching is not available yet, and no professionals have been contacted.",
    }


@app.post("/api/provider-applications", status_code=201)
def create_provider_application(application: ProviderApplicationCreate):
    """Accept a professional application; new profiles remain private and pending review."""
    if not application.contact_consent:
        raise HTTPException(status_code=422, detail="Please confirm the contact and data-use notice.")
    service_ids = list(dict.fromkeys(application.service_ids))
    service_area_zips = application.service_area_zip_codes
    all_service_zips = [application.zip_code, *service_area_zips]
    if (
        len(set(all_service_zips)) != len(all_service_zips)
        or any(not zip_code.isdigit() or len(zip_code) != 5 for zip_code in service_area_zips)
    ):
        raise HTTPException(
            status_code=422,
            detail="Use unique five-digit ZIP codes. Do not repeat your primary ZIP code.",
        )
    if len(service_ids) != len(application.service_ids):
        raise HTTPException(status_code=422, detail="Choose each service only once.")

    available_ids = {service["id"] for service in list_services()}
    if not set(service_ids).issubset(available_ids):
        raise HTTPException(status_code=422, detail="One or more selected services are unavailable.")

    application_id = str(uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    try:
        save_provider_application(
            application_id,
            application.business_name,
            application.contact_name,
            application.email.lower(),
            application.phone.strip(),
            application.description.strip(),
            application.zip_code,
            service_ids,
            created_at,
            service_area_zip_codes=service_area_zips,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    return {
        "id": application_id,
        "status": "pending_review",
        "message": "Your application was received. It will not appear in homeowner search until it has been reviewed and approved.",
    }


@app.get("/api/providers")
def get_providers(
    service_id: str = Query(min_length=2, max_length=40, pattern=r"^[a-z0-9-]+$"),
    zip_code: str = Query(pattern=r"^\d{5}$"),
):
    """Find approved professionals covering the exact ZIP code and selected service."""
    return {"providers": list_providers(service_id, zip_code)}


@app.get("/api/providers/{provider_id}")
def get_provider_profile(provider_id: str):
    """Return a public profile only after the professional has been approved."""
    profile = get_public_provider_profile(provider_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="That professional profile was not found.")
    return {"provider": profile}


@app.get("/api/provider/profile")
def get_own_provider_profile(authorization: str | None = Header(default=None)):
    """Return the authenticated professional's own public profile for editing."""
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="A valid professional access token is required.")
    provider_id = get_provider_id_for_access_token(token)
    if provider_id is None:
        raise HTTPException(status_code=401, detail="That professional access token is invalid or revoked.")
    profile = get_public_provider_profile(provider_id)
    if profile is None:
        raise HTTPException(status_code=403, detail="Only approved professionals can manage a public profile.")
    return {"provider": profile}


@app.patch("/api/provider/profile")
def update_own_provider_profile(
    profile: ProviderProfileUpdate,
    authorization: str | None = Header(default=None),
):
    """Update a professional's public profile using their private access token."""
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="A valid professional access token is required.")
    provider_id = get_provider_id_for_access_token(token)
    if provider_id is None:
        raise HTTPException(status_code=401, detail="That professional access token is invalid or revoked.")
    all_zips = [profile.primary_zip_code, *profile.additional_zip_codes]
    if (
        len(set(all_zips)) != len(all_zips)
        or any(not zip_code.isdigit() or len(zip_code) != 5 for zip_code in all_zips)
    ):
        raise HTTPException(status_code=422, detail="Use unique five-digit ZIP codes.")
    available_ids = {service["id"] for service in list_services()}
    if len(set(profile.service_ids)) != len(profile.service_ids) or not set(profile.service_ids).issubset(available_ids):
        raise HTTPException(status_code=422, detail="Choose available services without duplicates.")
    try:
        updated = update_provider_profile(
            provider_id,
            profile.business_name,
            profile.description.strip(),
            profile.primary_zip_code,
            profile.additional_zip_codes,
            profile.service_ids,
            profile.availability_note.strip(),
            profile.accepting_new_work,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not updated:
        raise HTTPException(status_code=403, detail="Only approved professionals can edit a public profile.")
    return {"status": "updated", "message": "Your public professional profile was updated."}


# Keep the API routes above this mount so /api requests are never handled as files.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
