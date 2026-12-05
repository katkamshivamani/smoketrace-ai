"""SmokeTrace AI — FastAPI Single-Port Application Entrypoint.

Serves all /api/* routes, WebSocket/SSE streams, Swagger docs at /docs,
and the React production build (frontend/dist) with SPA fallback at http://localhost:8000.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    analytics,
    data,
    editions,
    health,
    incidents,
    map as map_api,
    ml,
    notifications,
    scoring,
    simulation,
    v1_live,
    ws,
)
from app.config import FRONTEND_DIST_DIR, settings
from app.db.database import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="SmokeTrace AI — Live Environmental Intelligence Platform",
    description="Live environmental intelligence powered by NASA FIRMS and OpenAQ v3.",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(health.router)
app.include_router(simulation.router)
app.include_router(data.router)
app.include_router(data.sensors_router)
app.include_router(ml.router)
app.include_router(incidents.router)
app.include_router(scoring.router)
app.include_router(notifications.router)
app.include_router(editions.router)
app.include_router(analytics.router)
app.include_router(map_api.router)
app.include_router(v1_live.router)
app.include_router(ws.router)


# Single-Link Architecture: mount frontend/dist and provide SPA fallback
if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def spa_fallback(full_path: str):
    """Serve static files from frontend/dist or fall back to index.html for React Router."""
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="API endpoint not found")

    if FRONTEND_DIST_DIR.exists():
        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        try:
            candidate.relative_to(FRONTEND_DIST_DIR.resolve())
        except ValueError:
            raise HTTPException(status_code=404, detail="Not found")

        if full_path and candidate.is_file():
            return FileResponse(str(candidate))

        index_file = FRONTEND_DIST_DIR / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))

    return {
        "message": "SmokeTrace AI Backend Running (frontend/dist not built yet)",
        "disclosure": settings.DEMO_DISCLOSURE,
        "docs": "/docs",
    }
