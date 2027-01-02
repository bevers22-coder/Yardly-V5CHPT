from datetime import datetime, timezone
import re
import secrets
import sqlite3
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

from app.marketplace import (
    apply_to_job, authenticate_account, create_account, create_job,
    get_account_for_token, get_public_job, initialize_marketplace,
    list_my_applications, list_job_applications, list_my_jobs, list_public_jobs,
    moderate_account, review_job, decide_job_application, revoke_session, revoke_all_sessions, change_account_password,
    LoginRateLimitedError,
)

APP_VERSION = "0.5.0"
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "dist"
FRONTEND_INDEX = FRONTEND_DIST / "index.html"

app = FastAPI(
    title="Yardly API",
    description="Backend API for the Yardly local outdoor-services marketplace.",
    version=APP_VERSION,
)

def cors_configuration(origins_value: str | None = None) -> tuple[list[str], str | None]:
    """Use configured production origins or loopback-only local development origins."""
    configured_origins = [
        origin.strip()
        for origin in (origins_value or "").split(",")
        if origin.strip()
    ]
    if configured_origins:
        return configured_origins, None
    return (
        ["http://localhost:5173", "http://127.0.0.1:5173"],
        None,
    )


allowed_origins, allowed_origin_regex = cors_configuration(
    os.getenv("YARDLY_CORS_ORIGINS")
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=allowed_origin_regex,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Yardly-Admin-Key"],
)

# Initialize the development database and seed the service catalogue.
initialize_database()
initialize_marketplace()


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




class AccountCreate(BaseModel):
    display_name: str = Field(min_length=2, max_length=80, strip_whitespace=True)
    email: str = Field(min_length=6, max_length=254, pattern=r"^[^@]+@[^@]+[.][^@]+$")
    password: str = Field(min_length=10, max_length=128)
    role: str = Field(pattern=r"^(teen|household)$")
    guardian_email: str = Field(default="", max_length=254)

class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class LoginCreate(BaseModel):
    email: str = Field(min_length=6, max_length=254)
    password: str = Field(min_length=1, max_length=128)

class JobCreate(BaseModel):
    title: str = Field(min_length=5, max_length=100, strip_whitespace=True)
    description: str = Field(min_length=20, max_length=1200, strip_whitespace=True)
    category: str = Field(min_length=2, max_length=40, pattern=r"^[a-z-]+$")
    pay_cents: int = Field(ge=500, le=50000)
    estimated_minutes: int = Field(ge=15, le=480)
    zip_code: str = Field(pattern=r"^[0-9]{5}$")

class JobApplicationCreate(BaseModel):
    note: str = Field(default="", max_length=500)

class ModerationCreate(BaseModel):
    action: str = Field(pattern=r"^(verify_email|approve_guardian|suspend)$")

class JobReviewCreate(BaseModel):
    decision: str = Field(pattern=r"^(open|rejected)$")

class ApplicationDecisionCreate(BaseModel):
    decision: str = Field(pattern=r"^(accepted|declined)$")


def authenticated_account(authorization: str | None):
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    account = get_account_for_token(token)
    if account is None:
        raise HTTPException(status_code=401, detail="Your session is invalid or expired. Please sign in again.")
    if account["status"] == "suspended":
        raise HTTPException(status_code=403, detail="This account is suspended.")
    return account, token


def require_active_role(account: dict, role: str):
    if account["role"] != role:
        raise HTTPException(status_code=403, detail=f"This action requires a {role} account.")
    if account["status"] != "active":
        if account["role"] == "teen":
            raise HTTPException(status_code=403, detail="Teen accounts need verified email and guardian approval before applying.")
        raise HTTPException(status_code=403, detail="Verify your email before posting a job.")


@app.post("/api/accounts", status_code=201)
def register_account(payload: AccountCreate):
    if payload.role == "teen":
        if not payload.guardian_email or not re.fullmatch(r"[^@]+@[^@]+[.][^@]+", payload.guardian_email):
            raise HTTPException(status_code=422, detail="A valid parent or guardian email is required for teen accounts.")
        if payload.guardian_email.strip().lower() == payload.email.strip().lower():
            raise HTTPException(status_code=422, detail="Use a parent or guardian email different from the teen's email.")
    elif payload.guardian_email:
        raise HTTPException(status_code=422, detail="Guardian email is only used for teen accounts.")
    try:
        account = create_account(payload.display_name, payload.email, payload.password,
                                 payload.role, payload.guardian_email)
    except sqlite3.IntegrityError as error:
        raise HTTPException(status_code=409, detail="An account with that email already exists.") from error
    return {"account": account, "message": (
        "Account created. Email verification and guardian approval are required before teen applications are enabled."
        if payload.role == "teen" else
        "Account created. Email verification is required before job posting is enabled."
    )}


@app.post("/api/sessions")
def login(payload: LoginCreate):
    try:
        result = authenticate_account(payload.email, payload.password)
    except LoginRateLimitedError as error:
        raise HTTPException(
            status_code=429,
            detail="Too many unsuccessful sign-in attempts. Try again later.",
            headers={"Retry-After": str(error.retry_after_seconds)},
        ) from error
    if result is None:
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    account, token = result
    return {"account": account, "access_token": token, "token_type": "bearer", "expires_in_days": 14}


@app.get("/api/accounts/me")
def get_current_account(authorization: str | None = Header(default=None)):
    account, _ = authenticated_account(authorization)
    return {"account": account}


@app.patch("/api/accounts/me/password")
def update_my_password(
    payload: PasswordChange,
    authorization: str | None = Header(default=None),
):
    account, _ = authenticated_account(authorization)
    result = change_account_password(
        account["id"], payload.current_password, payload.new_password
    )
    if result is None:
        raise HTTPException(status_code=400, detail="Current password is incorrect or the account is unavailable.")
    updated_account, token = result
    return {
        "account": updated_account,
        "access_token": token,
        "token_type": "bearer",
        "expires_in_days": 14,
        "message": "Password updated. Other sessions have been signed out.",
    }


@app.delete("/api/sessions/current")
def logout(authorization: str | None = Header(default=None)):
    _, token = authenticated_account(authorization)
    revoke_session(token)
    return {"status": "signed_out"}

@app.delete("/api/sessions")
def logout_all_sessions(authorization: str | None = Header(default=None)):
    account, _ = authenticated_account(authorization)
    revoked_count = revoke_all_sessions(account["id"])
    return {"status": "signed_out_everywhere", "revoked_sessions": revoked_count}


@app.get("/api/jobs")
def browse_jobs(
    zip_code: str | None = Query(default=None, pattern=r"^\d{5}$"),
    category: str | None = Query(default=None, min_length=2, max_length=40, pattern=r"^[a-z-]+$"),
):
    return {"jobs": list_public_jobs(zip_code, category)}


@app.get("/api/jobs/{job_id}")
def read_job(job_id: str):
    job = get_public_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="That job was not found or is no longer open.")
    return {"job": job}


@app.post("/api/jobs", status_code=201)
def post_job(payload: JobCreate, authorization: str | None = Header(default=None)):
    account, _ = authenticated_account(authorization)
    require_active_role(account, "household")
    job = create_job(account["id"], payload.title, payload.description, payload.category,
                     payload.pay_cents, payload.estimated_minutes, payload.zip_code)
    return {"job": job, "message": "Your job was submitted for safety review. It will appear publicly after approval."}


@app.get("/api/account/jobs")
def my_jobs(authorization: str | None = Header(default=None)):
    account, _ = authenticated_account(authorization)
    require_active_role(account, "household")
    return {"jobs": list_my_jobs(account["id"])}



@app.get("/api/account/applications")
def my_applications(authorization: str | None = Header(default=None)):
    account, _ = authenticated_account(authorization)
    require_active_role(account, "teen")
    return {"applications": list_my_applications(account["id"])}


@app.get("/api/account/jobs/{job_id}/applications")
def applications_for_my_job(job_id: str, authorization: str | None = Header(default=None)):
    account, _ = authenticated_account(authorization)
    require_active_role(account, "household")
    applications = list_job_applications(job_id, account["id"])
    if applications is None:
        raise HTTPException(status_code=404, detail="That job was not found in your account.")
    return {"applications": applications}


@app.patch("/api/account/applications/{application_id}")
def update_my_job_application(
    application_id: str,
    payload: ApplicationDecisionCreate,
    authorization: str | None = Header(default=None),
):
    account, _ = authenticated_account(authorization)
    require_active_role(account, "household")
    if not decide_job_application(application_id, account["id"], payload.decision):
        raise HTTPException(status_code=404, detail="Pending application or open job not found.")
    return {"status": payload.decision, "application_id": application_id}


@app.post("/api/jobs/{job_id}/applications", status_code=201)
def apply_for_job(job_id: str, payload: JobApplicationCreate,
                  authorization: str | None = Header(default=None)):
    account, _ = authenticated_account(authorization)
    require_active_role(account, "teen")
    try:
        application = apply_to_job(job_id, account["id"], payload.note)
    except sqlite3.IntegrityError as error:
        raise HTTPException(status_code=409, detail="You have already applied to this job.") from error
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return {"application": application}


def require_admin(admin_key: str | None):
    configured = os.getenv("YARDLY_ADMIN_API_KEY", "")
    if not configured:
        raise HTTPException(status_code=503, detail="Staff moderation is not configured.")
    if not admin_key or not secrets.compare_digest(admin_key, configured):
        raise HTTPException(status_code=401, detail="A valid staff key is required.")


@app.post("/api/admin/accounts/{account_id}/moderation")
def admin_moderate_account(account_id: str, payload: ModerationCreate,
                           x_yardly_admin_key: str | None = Header(default=None)):
    require_admin(x_yardly_admin_key)
    if not moderate_account(account_id, payload.action):
        raise HTTPException(status_code=404, detail="Account not found.")
    return {"status": "updated", "account_id": account_id, "action": payload.action}


@app.post("/api/admin/jobs/{job_id}/review")
def admin_review_job(job_id: str, payload: JobReviewCreate,
                     x_yardly_admin_key: str | None = Header(default=None)):
    require_admin(x_yardly_admin_key)
    if not review_job(job_id, payload.decision):
        raise HTTPException(status_code=404, detail="Pending job not found.")
    return {"status": payload.decision, "job_id": job_id}


# Keep the API routes above this mount so /api requests are never handled as files.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
