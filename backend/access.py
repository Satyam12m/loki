"""Validate Supabase sessions and bound expensive work per signed-in user."""
import os
from collections import deque
from contextvars import ContextVar
from time import monotonic
from uuid import UUID

import httpx
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware

owner = ContextVar("owner", default="local")


def configure_access(app, local=False):
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
    usage = {}

    @app.middleware("http")
    async def authenticate(request, call_next):
        if local or not request.url.path.startswith("/api/"):
            return await call_next(request)
        if not url.startswith("https://") or not key:
            return JSONResponse({"detail": "Sign-in service is not configured."}, 503)
        header = request.headers.get("authorization", "")
        if not header.startswith("Bearer "):
            return JSONResponse({"detail": "Sign in with GitHub."}, 401)
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                result = await client.get(url + "/auth/v1/user", headers={
                    "Authorization": header, "apikey": key})
            if result.status_code in (401, 403):
                return JSONResponse({"detail": "Sign in again."}, 401)
            result.raise_for_status()
            user = result.json()
            if "github" not in user["app_metadata"].get("providers", []):
                return JSONResponse({"detail": "A GitHub account is required."}, 403)
            uid = str(UUID(user["id"]))
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return JSONResponse({"detail": "Sign-in verification is unavailable."}, 503)
        if request.method == "POST":
            now = monotonic()
            for subject in list(usage):
                times = usage[subject]
                while times and times[0] <= now - 60:
                    times.popleft()
                if not times:
                    del usage[subject]
            times = usage.setdefault(uid, deque())
            if len(times) >= 10:
                return JSONResponse({"detail": "Please try again in a minute."}, 429)
            times.append(now)
        token = owner.set(uid)
        try:
            return await call_next(request)
        finally:
            owner.reset(token)

    origin = os.getenv("LOKI_WEB_ORIGIN")
    if origin:
        app.add_middleware(CORSMiddleware, allow_origins=[origin],
                           allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])
