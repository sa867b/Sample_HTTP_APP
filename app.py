import os
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Path

GITHUB_API_BASE = "https://api.github.com"
DEFAULT_TIMEOUT = 10.0

app = FastAPI(title="GitHub User Gists API")


def _build_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "gists-api-service",
    }
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _simplify_gist(raw: dict[str, Any]) -> dict[str, Any]:
    files = raw.get("files") or {}
    return {
        "id": raw.get("id"),
        "description": raw.get("description") or "",
        "html_url": raw.get("html_url"),
        "public": raw.get("public", True),
        "created_at": raw.get("created_at"),
        "updated_at": raw.get("updated_at"),
        "files": list(files.keys()),
    }


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/{username}")
async def list_user_gists(
    username: str = Path(..., min_length=1, max_length=39, pattern=r"^[A-Za-z0-9-]+$")
) -> dict[str, Any]:
    url = f"{GITHUB_API_BASE}/users/{username}/gists"

    try:
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
            resp = await client.get(url, headers=_build_headers())
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to reach GitHub API: {exc}",
        ) from exc

    if resp.status_code == 404:
        raise HTTPException(status_code=404, detail=f"User '{username}' not found")

    if resp.status_code == 403:
        raise HTTPException(
            status_code=429,
            detail="GitHub API rate limit exceeded or access forbidden",
        )

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=502,
            detail=f"Unexpected GitHub API response ({resp.status_code})",
        )

    payload = resp.json()
    gists = [_simplify_gist(item) for item in payload if isinstance(item, dict)]

    return {
        "username": username,
        "count": len(gists),
        "gists": gists,
    }