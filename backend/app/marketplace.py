"""Account, session, and neighborhood-task persistence for Yardly."""
from __future__ import annotations
import hashlib, hmac, secrets, sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4
from app.database import DATABASE_PATH, connect

PASSWORD_ITERATIONS = 310_000
SESSION_DAYS = 14
LOGIN_ATTEMPT_LIMIT = 8
LOGIN_WINDOW_MINUTES = 15


class LoginRateLimitedError(Exception):
    def __init__(self, retry_after_seconds: int):
        self.retry_after_seconds = max(1, retry_after_seconds)
        super().__init__("Too many unsuccessful sign-in attempts.")

def _now():
    return datetime.now(timezone.utc)

def _stamp(value=None):
    return (value or _now()).isoformat()

def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256\u0024{PASSWORD_ITERATIONS}\u0024{salt.hex()}\u0024{digest.hex()}"

def _verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = encoded.split("\u0024", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False

def initialize_marketplace(database_path: Path = DATABASE_PATH) -> None:
    with connect(database_path) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS accounts (
          id TEXT PRIMARY KEY, display_name TEXT NOT NULL CHECK(length(display_name) BETWEEN 2 AND 80),
          email TEXT NOT NULL COLLATE NOCASE UNIQUE, password_hash TEXT NOT NULL,
          role TEXT NOT NULL CHECK(role IN ('teen','household')), guardian_email TEXT NOT NULL DEFAULT '',
          email_verified INTEGER NOT NULL DEFAULT 0, guardian_approved INTEGER NOT NULL DEFAULT 0,
          status TEXT NOT NULL DEFAULT 'pending_verification'
            CHECK(status IN ('pending_verification','pending_guardian','active','suspended')),
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS account_sessions (
          token_hash TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
          created_at TEXT NOT NULL, expires_at TEXT NOT NULL, revoked_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_account_sessions_account ON account_sessions(account_id);
        CREATE TABLE IF NOT EXISTS account_login_attempts (
          email_hash TEXT NOT NULL, attempted_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_login_attempts_email_time
          ON account_login_attempts(email_hash, attempted_at);
        CREATE INDEX IF NOT EXISTS idx_login_attempts_time ON account_login_attempts(attempted_at);
        CREATE TABLE IF NOT EXISTS jobs (
          id TEXT PRIMARY KEY, homeowner_id TEXT NOT NULL REFERENCES accounts(id),
          title TEXT NOT NULL CHECK(length(title) BETWEEN 5 AND 100),
          description TEXT NOT NULL CHECK(length(description) BETWEEN 20 AND 1200),
          category TEXT NOT NULL CHECK(length(category) BETWEEN 2 AND 40),
          pay_cents INTEGER NOT NULL CHECK(pay_cents BETWEEN 500 AND 50000),
          estimated_minutes INTEGER NOT NULL CHECK(estimated_minutes BETWEEN 15 AND 480),
          zip_code TEXT NOT NULL CHECK(length(zip_code) = 5),
          status TEXT NOT NULL DEFAULT 'pending_review'
            CHECK(status IN ('pending_review','open','filled','cancelled','rejected')),
          created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_jobs_public ON jobs(status,zip_code,created_at);
        CREATE TABLE IF NOT EXISTS job_applications (
          id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
          teen_id TEXT NOT NULL REFERENCES accounts(id), note TEXT NOT NULL DEFAULT '' CHECK(length(note)<=500),
          status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','declined','withdrawn')),
          created_at TEXT NOT NULL, UNIQUE(job_id,teen_id)
        );
        CREATE INDEX IF NOT EXISTS idx_job_applications_job ON job_applications(job_id,created_at);
        """)

def _public_account(row):
    return {"id":row["id"],"display_name":row["display_name"],"email":row["email"],
      "role":row["role"],"status":row["status"],"email_verified":bool(row["email_verified"]),
      "guardian_approved":bool(row["guardian_approved"]),"created_at":row["created_at"]}

def create_account(display_name,email,password,role,guardian_email="",database_path:Path=DATABASE_PATH):
    initialize_marketplace(database_path)
    account_id, created_at = str(uuid4()), _stamp()
    status = "pending_guardian" if role == "teen" else "pending_verification"
    with connect(database_path) as db:
        db.execute("""INSERT INTO accounts(id,display_name,email,password_hash,role,guardian_email,status,created_at)
          VALUES(?,?,?,?,?,?,?,?)""",(account_id,display_name.strip(),email.strip().lower(),
          _hash_password(password),role,guardian_email.strip().lower(),status,created_at))
        row=db.execute("SELECT * FROM accounts WHERE id=?",(account_id,)).fetchone()
    return _public_account(row)

def authenticate_account(email,password,database_path:Path=DATABASE_PATH):
    """Authenticate with an atomic, per-email limit on failed sign-in attempts."""
    initialize_marketplace(database_path)
    normalized_email = email.strip().lower()
    email_hash = hashlib.sha256(normalized_email.encode()).hexdigest()
    with connect(database_path) as db:
        # Serialize check + failure recording so concurrent requests cannot bypass the limit.
        db.execute("BEGIN IMMEDIATE")
        now = _now()
        cutoff = _stamp(now - timedelta(minutes=LOGIN_WINDOW_MINUTES))
        db.execute("DELETE FROM account_login_attempts WHERE attempted_at<=?", (cutoff,))
        attempts = db.execute(
            "SELECT COUNT(*) AS total, MIN(attempted_at) AS oldest "
            "FROM account_login_attempts WHERE email_hash=? AND attempted_at>?",
            (email_hash, cutoff),
        ).fetchone()
        if attempts["total"] >= LOGIN_ATTEMPT_LIMIT:
            oldest = datetime.fromisoformat(attempts["oldest"])
            retry_at = oldest + timedelta(minutes=LOGIN_WINDOW_MINUTES)
            retry_after = int((retry_at - now).total_seconds()) + 1
            raise LoginRateLimitedError(retry_after)

        row=db.execute("SELECT * FROM accounts WHERE email=? COLLATE NOCASE",(normalized_email,)).fetchone()
        if row is None or row["status"] == "suspended" or not _verify_password(password,row["password_hash"]):
            db.execute(
                "INSERT INTO account_login_attempts(email_hash,attempted_at) VALUES(?,?)",
                (email_hash, _stamp(now)),
            )
            return None

        db.execute("DELETE FROM account_login_attempts WHERE email_hash=?", (email_hash,))
        token=secrets.token_urlsafe(40)
        db.execute("INSERT INTO account_sessions VALUES(?,?,?,?,NULL)",
          (hashlib.sha256(token.encode()).hexdigest(),row["id"],_stamp(now),_stamp(now+timedelta(days=SESSION_DAYS))))
    return _public_account(row),token

def get_account_for_token(token,database_path:Path=DATABASE_PATH):
    initialize_marketplace(database_path)
    with connect(database_path) as db:
        row=db.execute("""SELECT a.* FROM account_sessions s JOIN accounts a ON a.id=s.account_id
          WHERE s.token_hash=? AND s.revoked_at IS NULL AND s.expires_at>?""",
          (hashlib.sha256(token.encode()).hexdigest(),_stamp())).fetchone()
    return _public_account(row) if row else None

def revoke_session(token,database_path:Path=DATABASE_PATH):
    initialize_marketplace(database_path)
    with connect(database_path) as db:
        cur=db.execute("UPDATE account_sessions SET revoked_at=? WHERE token_hash=? AND revoked_at IS NULL",
          (_stamp(),hashlib.sha256(token.encode()).hexdigest()))
    return cur.rowcount==1

def change_account_password(account_id, current_password, new_password,
                            database_path: Path = DATABASE_PATH):
    """Change a password and rotate all sessions, returning one fresh session token."""
    initialize_marketplace(database_path)
    with connect(database_path) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()
        if row is None or row["status"] == "suspended":
            return None
        if not _verify_password(current_password, row["password_hash"]):
            return None
        db.execute(
            "UPDATE accounts SET password_hash=? WHERE id=?",
            (_hash_password(new_password), account_id),
        )
        now = _now()
        db.execute(
            "UPDATE account_sessions SET revoked_at=? WHERE account_id=? AND revoked_at IS NULL",
            (_stamp(now), account_id),
        )
        token = secrets.token_urlsafe(40)
        db.execute(
            "INSERT INTO account_sessions VALUES(?,?,?,?,NULL)",
            (hashlib.sha256(token.encode()).hexdigest(), account_id,
             _stamp(now), _stamp(now + timedelta(days=SESSION_DAYS))),
        )
        updated = db.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()
    return _public_account(updated), token


def revoke_all_sessions(account_id, database_path: Path = DATABASE_PATH):
    """Revoke every active session belonging to one account."""
    initialize_marketplace(database_path)
    with connect(database_path) as db:
        cur = db.execute(
            "UPDATE account_sessions SET revoked_at=? WHERE account_id=? AND revoked_at IS NULL",
            (_stamp(), account_id),
        )
    return cur.rowcount


def moderate_account(account_id,action,database_path:Path=DATABASE_PATH):
    initialize_marketplace(database_path)
    with connect(database_path) as db:
        row=db.execute("SELECT * FROM accounts WHERE id=?",(account_id,)).fetchone()
        if row is None: return False
        if row["status"] == "suspended" and action != "suspend":
            return False
        if action=="verify_email": db.execute("UPDATE accounts SET email_verified=1 WHERE id=?",(account_id,))
        elif action=="approve_guardian" and row["role"]=="teen":
            db.execute("UPDATE accounts SET guardian_approved=1 WHERE id=?",(account_id,))
        elif action=="suspend":
            now = _stamp()
            db.execute("UPDATE accounts SET status='suspended' WHERE id=?",(account_id,))
            # Suspension immediately invalidates every device/session for this account.
            db.execute(
                "UPDATE account_sessions SET revoked_at=? WHERE account_id=? AND revoked_at IS NULL",
                (now, account_id),
            )
            return True
        else: raise ValueError("Unsupported account moderation action.")
        row=db.execute("SELECT * FROM accounts WHERE id=?",(account_id,)).fetchone()
        if row["email_verified"] and (row["role"]!="teen" or row["guardian_approved"]):
            db.execute("UPDATE accounts SET status='active' WHERE id=?",(account_id,))
    return True

def create_job(homeowner_id,title,description,category,pay_cents,estimated_minutes,zip_code,database_path:Path=DATABASE_PATH):
    initialize_marketplace(database_path)
    job_id,created_at=str(uuid4()),_stamp()
    with connect(database_path) as db:
        owner = db.execute("SELECT role,status FROM accounts WHERE id=?", (homeowner_id,)).fetchone()
        if owner is None or owner["role"] != "household" or owner["status"] != "active":
            raise ValueError("Only an active household account can post a job.")
        db.execute("""INSERT INTO jobs(id,homeowner_id,title,description,category,pay_cents,estimated_minutes,zip_code,created_at)
          VALUES(?,?,?,?,?,?,?,?,?)""",(job_id,homeowner_id,title.strip(),description.strip(),category,pay_cents,estimated_minutes,zip_code,created_at))
        row=db.execute("""SELECT id,title,description,category,pay_cents,estimated_minutes,zip_code,status,created_at
          FROM jobs WHERE id=?""",(job_id,)).fetchone()
    return dict(row)

def list_public_jobs(zip_code=None,category=None,database_path:Path=DATABASE_PATH):
    initialize_marketplace(database_path)
    clauses=["j.status='open'"]; params=[]
    if zip_code: clauses.append("j.zip_code=?"); params.append(zip_code)
    if category: clauses.append("j.category=?"); params.append(category)
    with connect(database_path) as db:
        rows=db.execute("""SELECT j.id,j.title,j.description,j.category,j.pay_cents,j.estimated_minutes,
          j.zip_code,j.created_at,SUBSTR(a.display_name,1,INSTR(a.display_name || ' ',' ')-1) AS homeowner_first_name FROM jobs j
          JOIN accounts a ON a.id=j.homeowner_id WHERE """+" AND ".join(clauses)+
          " ORDER BY j.created_at DESC LIMIT 100",params).fetchall()
    return [dict(row) for row in rows]

def get_public_job(job_id,database_path:Path=DATABASE_PATH):
    initialize_marketplace(database_path)
    with connect(database_path) as db:
        row=db.execute("""SELECT j.id,j.title,j.description,j.category,j.pay_cents,j.estimated_minutes,
          j.zip_code,j.created_at,SUBSTR(a.display_name,1,INSTR(a.display_name || ' ',' ')-1) AS homeowner_first_name FROM jobs j
          JOIN accounts a ON a.id=j.homeowner_id WHERE j.id=? AND j.status='open'""",(job_id,)).fetchone()
    return dict(row) if row else None

def review_job(job_id,decision,database_path:Path=DATABASE_PATH):
    if decision not in {"open","rejected"}: raise ValueError("Job decision must be open or rejected.")
    initialize_marketplace(database_path)
    with connect(database_path) as db:
        cur=db.execute("UPDATE jobs SET status=? WHERE id=? AND status='pending_review'",(decision,job_id))
    return cur.rowcount==1

def apply_to_job(job_id,teen_id,note="",database_path:Path=DATABASE_PATH):
    initialize_marketplace(database_path)
    application_id,created_at=str(uuid4()),_stamp()
    with connect(database_path) as db:
        # Serialize the job-state check with acceptance so an application cannot
        # slip in after another household has filled the job.
        db.execute("BEGIN IMMEDIATE")
        teen=db.execute("SELECT role,status FROM accounts WHERE id=?",(teen_id,)).fetchone()
        if teen is None or teen["role"]!="teen" or teen["status"]!="active":
            raise ValueError("Only an active, approved teen account can apply.")
        job=db.execute("SELECT status,homeowner_id FROM jobs WHERE id=?",(job_id,)).fetchone()
        if job is None or job["status"]!="open": raise ValueError("This job is not currently accepting applications.")
        if job["homeowner_id"] == teen_id: raise ValueError("You cannot apply to your own job.")
        db.execute("INSERT INTO job_applications(id,job_id,teen_id,note,created_at) VALUES(?,?,?,?,?)",
          (application_id,job_id,teen_id,note.strip(),created_at))
    return {"id":application_id,"job_id":job_id,"status":"pending","created_at":created_at}

def list_my_jobs(account_id,database_path:Path=DATABASE_PATH):
    initialize_marketplace(database_path)
    with connect(database_path) as db:
        rows=db.execute("""SELECT id,title,description,category,pay_cents,estimated_minutes,zip_code,status,created_at
          FROM jobs WHERE homeowner_id=? ORDER BY created_at DESC""",(account_id,)).fetchall()
    return [dict(row) for row in rows]


def list_my_applications(teen_id, database_path: Path = DATABASE_PATH):
    """Return a teen's own applications without exposing private homeowner details."""
    initialize_marketplace(database_path)
    with connect(database_path) as db:
        rows = db.execute(
            """SELECT a.id, a.job_id, a.status, a.note, a.created_at,
                      j.title AS job_title, j.category, j.pay_cents,
                      j.estimated_minutes, j.zip_code, j.status AS job_status
               FROM job_applications a
               JOIN jobs j ON j.id = a.job_id
               WHERE a.teen_id = ?
               ORDER BY a.created_at DESC
               LIMIT 100""",
            (teen_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def list_job_applications(job_id, homeowner_id, database_path: Path = DATABASE_PATH):
    """Return minimal applicant details only to the household that owns the job."""
    initialize_marketplace(database_path)
    with connect(database_path) as db:
        job = db.execute(
            "SELECT id FROM jobs WHERE id = ? AND homeowner_id = ?",
            (job_id, homeowner_id),
        ).fetchone()
        if job is None:
            return None
        rows = db.execute(
            """SELECT a.id, a.status, a.note, a.created_at,
                      SUBSTR(t.display_name,1,INSTR(t.display_name || ' ',' ')-1) AS teen_first_name
               FROM job_applications a
               JOIN accounts t ON t.id = a.teen_id
               WHERE a.job_id = ?
               ORDER BY a.created_at ASC
               LIMIT 100""",
            (job_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def decide_job_application(application_id, homeowner_id, decision,
                           database_path: Path = DATABASE_PATH):
    """Atomically accept or decline an application owned by this household."""
    if decision not in {"accepted", "declined"}:
        raise ValueError("Application decision must be accepted or declined.")
    initialize_marketplace(database_path)
    with connect(database_path) as db:
        db.execute("BEGIN IMMEDIATE")
        application = db.execute(
            """SELECT a.job_id FROM job_applications a
               JOIN jobs j ON j.id = a.job_id
               WHERE a.id = ? AND j.homeowner_id = ?
                 AND a.status = 'pending' AND j.status = 'open'""",
            (application_id, homeowner_id),
        ).fetchone()
        if application is None:
            return False
        job_id = application["job_id"]
        changed = db.execute(
            "UPDATE job_applications SET status = ? WHERE id = ? AND status = 'pending'",
            (decision, application_id),
        ).rowcount
        if changed != 1:
            return False
        if decision == "accepted":
            db.execute("UPDATE jobs SET status = 'filled' WHERE id = ? AND status = 'open'", (job_id,))
            db.execute(
                "UPDATE job_applications SET status = 'declined' "
                "WHERE job_id = ? AND id != ? AND status = 'pending'",
                (job_id, application_id),
            )
    return True
