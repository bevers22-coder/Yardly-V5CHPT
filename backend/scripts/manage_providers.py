"""Trusted local CLI for reviewing Yardly professional applications.

Run from backend/: python -m scripts.manage_providers list
"""
import argparse
from datetime import datetime, timezone

from app.database import (
    initialize_database,
    issue_provider_access_token,
    revoke_provider_access_tokens,
    list_pending_provider_applications,
    review_provider_application,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Review pending Yardly provider applications.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List pending applications and private contact details.")
    issue = commands.add_parser("issue-access", help="Issue a one-time-display profile access token to an approved professional.")
    issue.add_argument("provider_id", help="Approved provider ID.")
    revoke = commands.add_parser("revoke-access", help="Revoke all active profile access tokens for a professional.")
    revoke.add_argument("provider_id", help="Provider ID.")
    for decision in ("approve", "reject"):
        command = commands.add_parser(decision, help=f"{decision.title()} one pending application.")
        command.add_argument("provider_id", help="Application ID shown by the list command.")
    args = parser.parse_args()

    initialize_database()
    if args.command == "list":
        applications = list_pending_provider_applications()
        if not applications:
            print("No pending provider applications.")
            return 0
        for item in applications:
            print("-" * 72)
            for field in (
                "id", "business_name", "contact_name", "email", "phone",
                "primary_zip_code", "service_area_zip_codes", "services", "description", "created_at",
                "contact_consent_at",
            ):
                print(f"{field}: {item.get(field) or '-'}")
        return 0

    if args.command == "issue-access":
        token = issue_provider_access_token(args.provider_id, datetime.now(timezone.utc).isoformat())
        if token is None:
            print("No approved professional found for that ID.")
            return 1
        print("Copy this token now; it will not be displayed again:")
        print(token)
        return 0
    if args.command == "revoke-access":
        count = revoke_provider_access_tokens(args.provider_id, datetime.now(timezone.utc).isoformat())
        print(f"Revoked {count} active access token(s).")
        return 0

    decision = "approved" if args.command == "approve" else "rejected"
    changed = review_provider_application(args.provider_id, decision)
    if not changed:
        print("No pending application was changed. Check the ID and current status.")
        return 1
    print(f"Application {args.provider_id} marked {decision}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
