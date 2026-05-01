# Superset Vulnerability Remediation System

An **event-driven automation system** that detects security and configuration vulnerabilities in [Apache Superset](https://github.com/apache/superset) and automatically remediates them using [Devin AI](https://devin.ai).

## How It Works

```
GitHub Issue Created        Webhook Event          Devin Session          Pull Request
(labeled "vulnerability") ──────────────────> FastAPI Server ──────> Devin AI ──────> Fix PR
                                                    │
                                                    ▼
                                          Observability Dashboard
                                          (status, metrics, logs)
```

### Flow

1. **Trigger**: A GitHub issue is created or labeled with `vulnerability` in the Superset fork
2. **Webhook**: GitHub sends an `issues` webhook event to the FastAPI server
3. **Session Creation**: The server uses the Devin API (v3) to create a new session with a remediation prompt
4. **Monitoring**: The server polls the Devin session status and tracks progress
5. **Output**: Devin creates a PR that fixes the vulnerability, referencing the original issue
6. **Observability**: A dashboard shows real-time status of all remediation tasks

## Architecture

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Webhook Receiver | FastAPI | Receives GitHub webhook events |
| Devin Client | httpx + Devin API v3 | Creates and monitors AI remediation sessions |
| Task Store | In-memory (dict) | Tracks remediation task lifecycle |
| Dashboard | Jinja2 HTML | Real-time observability for eng leadership |
| Simulation | Python scripts | Demo/testing without live webhooks |

## Quick Start

### Prerequisites

- Docker and Docker Compose
- A [Devin AI](https://devin.ai) account with API access
- A GitHub account with a fork of Apache Superset

### 1. Clone and configure

```bash
git clone https://github.com/naman92/superset-vuln-remediation.git
cd superset-vuln-remediation

# Copy and fill in your credentials
cp .env.example .env
# Edit .env with your DEVIN_API_KEY, DEVIN_ORG_ID, and GITHUB_TOKEN
```

### 2. Get your credentials

| Variable | Where to find it |
|----------|-----------------|
| `DEVIN_API_KEY` | [Devin Settings → Service Users](https://app.devin.ai/settings) → Generate API key (starts with `cog_`) |
| `DEVIN_ORG_ID` | [Devin Settings → Service Users](https://app.devin.ai/settings) → shown on the page (starts with `org-`) |
| `GITHUB_TOKEN` | [GitHub Settings → Developer settings → Personal access tokens](https://github.com/settings/tokens) |

### 3. Run with Docker

```bash
docker compose up --build
```

The server starts at `http://localhost:8000`.

### 4. Set up the GitHub webhook (for live events)

1. Go to your Superset fork → **Settings → Webhooks → Add webhook**
2. **Payload URL**: Your server's public URL + `/webhook/github` (e.g., `https://your-server.com/webhook/github`)
3. **Content type**: `application/json`
4. **Secret**: (optional) set `GITHUB_WEBHOOK_SECRET` in `.env` to match
5. **Events**: Select **Issues** only

> **Tip**: For local development, use [ngrok](https://ngrok.com) or [smee.io](https://smee.io) to expose localhost.

### 5. Create issues to trigger remediation

```bash
# Option A: Use the provided script to create all demo issues
export GITHUB_TOKEN=ghp_your_token
python scripts/create_issues.py --repo naman92/superset

# Option B: Simulate webhook events locally (no GitHub needed)
python scripts/simulate.py --base-url http://localhost:8000
```

## Observability

### Dashboard

Open `http://localhost:8000` in your browser to see:

- **Total Issues** processed
- **Completed** / **In Progress** / **Failed** counts
- **Success Rate** percentage
- Per-task detail: issue link, Devin session link, PR link, status badge

The dashboard auto-refreshes every 10 seconds.

### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `GET /` | GET | Observability dashboard (HTML) |
| `GET /health` | GET | Health check |
| `POST /webhook/github` | POST | GitHub webhook receiver |
| `GET /api/tasks` | GET | List all remediation tasks |
| `GET /api/tasks/{id}` | GET | Get specific task details |
| `GET /api/metrics` | GET | System metrics (JSON) |
| `POST /simulate/issue` | POST | Simulate a webhook event |

### Metrics Response Example

```json
{
  "total_issues_processed": 4,
  "success_rate_percent": 75.0,
  "completed": 3,
  "failed": 1,
  "in_progress": 0,
  "average_remediation_time_seconds": 245.3,
  "by_status": {
    "completed": 3,
    "failed": 1
  },
  "uptime_seconds": 1823.5
}
```

## Project Structure

```
superset-vuln-remediation/
├── app/
│   ├── main.py           # FastAPI app: webhook + dashboard + API
│   ├── config.py          # Environment-based configuration
│   ├── models.py          # Task data models and in-memory store
│   ├── devin_client.py    # Devin API v3 client
│   ├── webhook.py         # GitHub webhook processing + session orchestration
│   └── templates/
│       └── dashboard.html # Observability dashboard
├── scripts/
│   ├── create_issues.py   # Create demo issues in Superset fork
│   └── simulate.py        # Simulate webhook flow locally
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example
└── README.md
```

## Running Without Docker

```bash
# Install dependencies
pip install .

# Set environment variables
export DEVIN_API_KEY=cog_...
export DEVIN_ORG_ID=org-...

# Start the server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Superset Fork

The companion Superset fork ([naman92/superset](https://github.com/naman92/superset)) contains:

1. **Intentionally introduced configuration errors** in `docker/pythonpath_dev/superset_config.py`:
   - Insecure hardcoded `SECRET_KEY`
   - Invalid `REDIS_PORT` (99999)
   - Typo in `CACHE_TYPE` ("RedisCahce")
   - Negative `CACHE_DEFAULT_TIMEOUT`
   - Unknown feature flag with wrong type

2. **A standalone remediation script** at `scripts/remediate_config.py` that can detect and auto-fix these issues locally

3. **GitHub Issues** documenting each vulnerability for Devin to remediate

## Why Devin?

Devin is uniquely qualified for this task because:

1. **Full development environment**: Devin gets its own VM with shell, browser, and file system — it can clone repos, run tests, and validate fixes end-to-end
2. **Context-aware**: Devin reads project documentation (README, AGENTS.md, CLAUDE.md) and follows repo-specific conventions automatically
3. **PR-native**: Devin creates properly formatted PRs with conventional commit messages, runs pre-commit hooks, and waits for CI
4. **Programmable**: The Devin API allows fully automated session creation and monitoring — no human in the loop required
5. **Scalable**: Multiple issues can be remediated in parallel across different Devin sessions

## Future Improvements

- **Persistent storage**: Replace in-memory task store with PostgreSQL/SQLite
- **Slack/Teams notifications**: Alert the security team when remediation completes
- **SAST integration**: Trigger from Snyk/Semgrep/CodeQL scan results instead of manual issues
- **Auto-merge**: Automatically merge PRs that pass CI and security review
- **Multi-repo support**: Extend to monitor multiple repositories
- **Retry logic**: Automatically retry failed sessions with refined prompts
