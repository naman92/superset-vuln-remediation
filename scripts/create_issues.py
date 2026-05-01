#!/usr/bin/env python3
"""Create vulnerability issues in the Superset fork for remediation demo.

Usage:
    export GITHUB_TOKEN=ghp_...
    python scripts/create_issues.py [--repo naman92/superset]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request

ISSUES = [
    {
        "title": "[Security] Insecure hardcoded SECRET_KEY in Docker config",
        "body": """## Description

The Docker development configuration file `docker/pythonpath_dev/superset_config.py` contains a hardcoded, weak `SECRET_KEY`:

```python
SECRET_KEY = "thisismysecretkey"  # noqa: S105
```

### Impact
- **Severity**: CRITICAL
- Session cookies can be forged by anyone who knows this key
- Encrypted database credentials stored via `EncryptedType` can be decrypted
- In production, this allows complete authentication bypass

### Expected Behavior
The `SECRET_KEY` should be loaded from an environment variable (`SUPERSET_SECRET_KEY`) with a cryptographically secure fallback value (minimum 32 characters).

### Remediation Steps
1. Replace the hardcoded string with `os.environ.get("SUPERSET_SECRET_KEY", "<generated-secure-key>")`
2. Generate a secure fallback using `python -c "import secrets; print(secrets.token_urlsafe(42))"`
3. Ensure the key is at least 32 characters long

### Files Affected
- `docker/pythonpath_dev/superset_config.py` (line 69)
""",
        "labels": ["vulnerability"],
    },
    {
        "title": "[Config] Invalid REDIS_PORT default causes connection failures",
        "body": """## Description

The default Redis port in `docker/pythonpath_dev/superset_config.py` is set to `99999`, which is outside the valid TCP port range (1-65535):

```python
REDIS_PORT = os.getenv("REDIS_PORT", "99999")
```

### Impact
- **Severity**: ERROR
- Superset cannot connect to Redis for caching, Celery task broker, or results backend
- All async operations (SQL Lab, alerts, reports) will fail
- Cache layer is completely non-functional

### Expected Behavior
The default Redis port should be `6379` (standard Redis port).

### Remediation Steps
1. Change the default value from `"99999"` to `"6379"`

### Files Affected
- `docker/pythonpath_dev/superset_config.py` (line 65)
""",
        "labels": ["vulnerability"],
    },
    {
        "title": "[Config] Typo in CACHE_TYPE causes cache initialization failure",
        "body": """## Description

The `CACHE_TYPE` in `docker/pythonpath_dev/superset_config.py` is set to `"RedisCahce"` (transposed letters) instead of `"RedisCache"`:

```python
CACHE_CONFIG = {
    "CACHE_TYPE": "RedisCahce",  # BUG: should be "RedisCache"
    ...
}
```

### Impact
- **Severity**: ERROR
- Flask-Caching cannot initialize the cache backend
- All cache operations fail, degrading performance significantly
- Dashboard and chart rendering becomes extremely slow

### Expected Behavior
The `CACHE_TYPE` should be `"RedisCache"` (correct spelling).

### Remediation Steps
1. Change `"RedisCahce"` to `"RedisCache"` in the `CACHE_CONFIG` dict

### Files Affected
- `docker/pythonpath_dev/superset_config.py` (line 74)
""",
        "labels": ["vulnerability"],
    },
    {
        "title": "[Config] Negative CACHE_DEFAULT_TIMEOUT and invalid feature flag",
        "body": """## Description

Two configuration issues in `docker/pythonpath_dev/superset_config.py`:

### 1. Negative CACHE_DEFAULT_TIMEOUT
```python
"CACHE_DEFAULT_TIMEOUT": -1,
```
A negative timeout causes cache entries to expire immediately, effectively disabling caching.

### 2. Unknown feature flag with non-boolean value
```python
FEATURE_FLAGS = {"ALERT_REPORTS": True, "DATASET_FOLDERS": True, "NONEXISTENT_FLAG": "yes"}
```
- `NONEXISTENT_FLAG` is not a recognized Superset feature flag
- The value `"yes"` is a string, but feature flags must be boolean (`True`/`False`)

### Impact
- **Severity**: ERROR / WARNING
- Cache is effectively disabled, causing severe performance degradation
- Unknown feature flag is silently ignored but indicates misconfiguration

### Remediation Steps
1. Change `CACHE_DEFAULT_TIMEOUT` from `-1` to `300` (5 minutes)
2. Remove the `NONEXISTENT_FLAG` entry from `FEATURE_FLAGS`

### Files Affected
- `docker/pythonpath_dev/superset_config.py` (lines 75, 110)
""",
        "labels": ["vulnerability"],
    },
]


def create_issue(repo: str, token: str, issue: dict) -> dict:
    """Create a GitHub issue via the REST API."""
    url = f"https://api.github.com/repos/{repo}/issues"
    data = json.dumps(issue).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github.v3+json",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def main() -> int:
    parser = argparse.ArgumentParser(description="Create vulnerability issues in Superset fork")
    parser.add_argument("--repo", default="naman92/superset", help="GitHub repo (owner/name)")
    args = parser.parse_args()

    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        print("ERROR: Set GITHUB_TOKEN environment variable")
        return 1

    print(f"Creating {len(ISSUES)} issues in {args.repo}...\n")

    for issue_data in ISSUES:
        try:
            result = create_issue(args.repo, token, issue_data)
            print(f"  Created #{result['number']}: {result['title']}")
            print(f"    URL: {result['html_url']}\n")
        except Exception as e:
            print(f"  FAILED: {issue_data['title']}")
            print(f"    Error: {e}\n")

    print("Done!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
