"""Devin API v3 client for creating and managing remediation sessions."""

from __future__ import annotations

import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

DEVIN_API_BASE = settings.devin_api_base


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.devin_api_key}",
        "Content-Type": "application/json",
    }


def _org_url(path: str = "") -> str:
    return f"{DEVIN_API_BASE}/v3/organizations/{settings.devin_org_id}{path}"


async def create_session(
    prompt: str,
    *,
    repos: list[str] | None = None,
    tags: list[str] | None = None,
) -> dict:
    """Create a new Devin session to remediate a vulnerability.

    Returns the session response dict with session_id, status, url, etc.
    """
    payload: dict = {"prompt": prompt}
    if repos:
        payload["repos"] = repos
    if tags:
        payload["tags"] = tags

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            _org_url("/sessions"),
            headers=_headers(),
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
        logger.info("Created Devin session: %s", data.get("session_id"))
        return data


async def get_session(devin_id: str) -> dict:
    """Get the current status of a Devin session."""
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            _org_url(f"/sessions/{devin_id}"),
            headers=_headers(),
        )
        resp.raise_for_status()
        return resp.json()


async def send_message(devin_id: str, message: str) -> dict:
    """Send a follow-up message to a running Devin session."""
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            _org_url(f"/sessions/{devin_id}/messages"),
            headers=_headers(),
            json={"message": message},
        )
        resp.raise_for_status()
        return resp.json()


async def list_sessions(
    *,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    """List recent Devin sessions."""
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            _org_url("/sessions"),
            headers=_headers(),
            params={"limit": limit, "offset": offset},
        )
        resp.raise_for_status()
        return resp.json()
