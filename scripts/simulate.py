#!/usr/bin/env python3
"""Simulate the webhook flow by sending issue events to the local server.

Usage:
    python scripts/simulate.py [--base-url http://localhost:8000]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request

SIMULATED_ISSUES = [
    {
        "number": 3,
        "title": "[Security] Insecure hardcoded SECRET_KEY in Docker config",
        "body": (
            "The Docker config file `docker/pythonpath_dev/superset_config.py` "
            "contains `SECRET_KEY = \"thisismysecretkey\"`. Replace with "
            "`os.environ.get(\"SUPERSET_SECRET_KEY\", \"<secure-generated-key>\")`. "
            "Generate a secure fallback using `secrets.token_urlsafe(42)`. "
            "File: docker/pythonpath_dev/superset_config.py line 69."
        ),
    },
    {
        "number": 4,
        "title": "[Config] Invalid REDIS_PORT default causes connection failures",
        "body": (
            "In `docker/pythonpath_dev/superset_config.py`, the default REDIS_PORT "
            "is `\"99999\"` which is outside valid TCP port range (1-65535). "
            "Change to `\"6379\"`. "
            "File: docker/pythonpath_dev/superset_config.py line 65."
        ),
    },
    {
        "number": 5,
        "title": "[Config] Typo in CACHE_TYPE causes cache initialization failure",
        "body": (
            "In `docker/pythonpath_dev/superset_config.py`, CACHE_TYPE is set to "
            "`\"RedisCahce\"` (transposed letters). Change to `\"RedisCache\"`. "
            "File: docker/pythonpath_dev/superset_config.py line 74."
        ),
    },
    {
        "number": 6,
        "title": "[Config] Negative CACHE_DEFAULT_TIMEOUT and invalid feature flag",
        "body": (
            "Two issues in `docker/pythonpath_dev/superset_config.py`: "
            "1) CACHE_DEFAULT_TIMEOUT is -1 (should be 300). "
            "2) FEATURE_FLAGS contains unknown flag `NONEXISTENT_FLAG: \"yes\"` "
            "(remove it). "
            "File: docker/pythonpath_dev/superset_config.py lines 75, 110."
        ),
    },
]


def send_simulate(base_url: str, issue: dict) -> dict:
    """Send a simulated issue event to the server."""
    url = f"{base_url}/simulate/issue"
    data = json.dumps(issue).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def check_metrics(base_url: str) -> dict:
    """Get current metrics from the server."""
    url = f"{base_url}/api/metrics"
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def main() -> int:
    parser = argparse.ArgumentParser(description="Simulate vulnerability remediation flow")
    parser.add_argument("--base-url", default="http://localhost:8000")
    args = parser.parse_args()

    print(f"Simulating webhook events against {args.base_url}\n")

    for issue in SIMULATED_ISSUES:
        try:
            result = send_simulate(args.base_url, issue)
            status = result.get("status", "unknown")
            print(f"  Issue #{issue['number']}: {status}")
            if result.get("task_id"):
                print(f"    Task ID: {result['task_id']}")
        except Exception as e:
            print(f"  Issue #{issue['number']}: FAILED - {e}")

        time.sleep(1)

    print("\n--- Current Metrics ---")
    try:
        metrics = check_metrics(args.base_url)
        print(json.dumps(metrics, indent=2))
    except Exception as e:
        print(f"Could not fetch metrics: {e}")

    print(f"\nDashboard: {args.base_url}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
