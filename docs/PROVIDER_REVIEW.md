# Reviewing Yardly professional applications

Yardly deliberately has no public approval endpoint. New professional applications stay private with status `pending`, and the public provider directory returns only records marked `approved`.

## List pending applications

From the repository root, enter the backend environment:

```bash
cd backend
source .venv/bin/activate
python -m scripts.manage_providers list
```

On Windows PowerShell, activate with `.venv\\Scripts\\Activate.ps1` instead.

The list command displays private contact details and all submitted service-area ZIP codes. Only run it in a trusted development or operations environment. Review each business using an appropriate verification process before approving it.

## Approve or reject an application

Copy the application ID from the list output:

```bash
python -m scripts.manage_providers approve APPLICATION_ID
python -m scripts.manage_providers reject APPLICATION_ID
```

A decision can only change a pending application. A previously approved or rejected application cannot be changed with this command. There is no public API for these actions.

## Docker deployment

The container includes the same CLI and uses `YARDLY_DATABASE_PATH=/data/yardly.sqlite3`. With the Yardly Compose service running:

```bash
docker compose exec yardly python -m scripts.manage_providers list
docker compose exec yardly python -m scripts.manage_providers approve APPLICATION_ID
docker compose exec yardly python -m scripts.manage_providers reject APPLICATION_ID
```

Keep access to the host/container shell restricted to trusted operators. Never expose an admin shell or database credentials to browser users.

## Verify directory visibility

After approving a real application, query its exact service and ZIP:

```bash
curl "http://localhost:8000/api/providers?service_id=lawn-care&zip_code=60540"
```

Only approved profiles with both the requested service and a matching submitted ZIP code are returned. Providers may submit a primary ZIP plus up to 9 additional service-area ZIP codes. Public results omit contact email and phone.

## Current limitations

- This is a local operator workflow, not a multi-user admin dashboard.
- The intake form is an early-access application, not a verified account or business identity check.
- Before public applications at scale, add authentication for staff tools, a privacy policy, rate limiting, abuse prevention, email verification, and audit logging.
- Do not approve test or unverified businesses for a live directory.
