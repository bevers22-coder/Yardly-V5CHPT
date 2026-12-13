#!/usr/bin/env python3
"""Small post-deployment smoke test for a running Yardly instance."""
from __future__ import annotations

import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def request(base_url: str, path: str, method: str = "GET", payload: dict | None = None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = Request(base_url.rstrip("/") + path, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=10) as response:
            return response.status, response.read().decode("utf-8")
    except HTTPError as error:
        return error.code, error.read().decode("utf-8")


def main() -> int:
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    checks = []

    try:
        status, body = request(base_url, "/api/health")
        health = json.loads(body)
        checks.append(("API health", status == 200 and health.get("status") == "healthy"))
        checks.append(("Database connected", health.get("database", {}).get("status") == "connected"))
        checks.append(("Frontend built and served", health.get("frontend") is True))

        status, body = request(base_url, "/")
        checks.append(("Homepage served", status == 200 and "html" in body.lower()))

        status, body = request(base_url, "/api/services")
        services = json.loads(body).get("services", [])
        expected = {"lawn-care", "landscaping", "yard-cleanup", "snow-removal"}
        checks.append(("Service catalogue", status == 200 and expected.issubset({s.get("id") for s in services})))

        status, _ = request(
            base_url,
            "/api/searches",
            method="POST",
            payload={"service_id": "lawn-care", "zip_code": "1234"},
        )
        checks.append(("Invalid ZIP rejected", status == 422))

    except (URLError, TimeoutError, ValueError, KeyError) as error:
        print(f"Could not complete smoke test: {error}")
        return 1

    for label, passed in checks:
        print(f"[{'PASS' if passed else 'FAIL'}] {label}")

    return 0 if all(passed for _, passed in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
