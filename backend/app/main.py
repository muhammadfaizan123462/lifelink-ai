"""LifeLink AI — FastAPI app.

Mounts all routers under /api, serves the frontend build (backend/static/)
at /, exposes POST /api/upload and WS /ws/notifications.

WebSocket registry is in-memory (single process, demo-grade — not
multi-instance safe). On startup: init_db() then seed_demo_data() (the seed
is idempotent and only seeds an empty DB).
"""
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import (
    Depends,
    FastAPI,
    File,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app import models  # noqa: F401  (register tables)
from app.auth import SECRET_KEY, ALGORITHM, get_current_user
from app.database import db_kind, get_db, init_db
from app.seed import seed_demo_data
from app.utils import validate_upload

VERSION = "0.1.0"
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
# Uploads must live under /tmp on serverless (read-only bundle fs).
UPLOADS_DIR = Path(os.environ.get("UPLOADS_DIR", BASE_DIR / "uploads"))

# ---------------------------------------------------------------------------
# WebSocket notification registry (in-memory, demo-grade).
# Defined BEFORE the router imports below so routers can safely do
# `from app.main import broadcast` at module level.
# ---------------------------------------------------------------------------
# user_id -> set of live WebSocket connections
connections: dict[int, set[WebSocket]] = {}


async def broadcast(user_id: int, payload: dict) -> None:
    """Push a JSON payload to all live connections of one user."""
    dead = []
    for ws in list(connections.get(user_id, set())):
        try:
            await ws.send_json(payload)
        except Exception:
            dead.append(ws)
    for ws in dead:
        connections.get(user_id, set()).discard(ws)


async def broadcast_all(payload: dict) -> None:
    for user_id in list(connections):
        await broadcast(user_id, payload)


# Routers are written by the API worker; until they exist, placeholder
# modules (empty APIRouter) keep the app importable.
from app.routers import (  # noqa: E402
    admin,
    auth,
    blood,
    chat,
    community,
    disease_predict,
    ecosystem,
    health_lab,
    hospitals,
    intelligence,
    marketplace,
    matching,
    notifications,
    organ,
    trust,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    from app.database import SessionLocal as _SessionLocal

    session = _SessionLocal()
    try:
        seed_demo_data(session)
    finally:
        session.close()
    yield


app = FastAPI(title="LifeLink AI", version=VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for _router in (
    auth,
    blood,
    hospitals,
    community,
    chat,
    matching,
    admin,
    health_lab,
    disease_predict,
    marketplace,
    notifications,
    organ,
    trust,
    ecosystem,
    intelligence,
):
    app.include_router(_router.router, prefix="/api")


@app.get("/api/health")
def health():
    return {"ok": True, "version": VERSION, "db": db_kind()}


@app.post("/api/upload")
async def upload_file(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contents = await file.read()
    try:
        validate_upload(file.filename or "", len(contents), file.content_type or "")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "file").suffix.lower()
    safe_name = f"{uuid.uuid4().hex}{ext}"
    (UPLOADS_DIR / safe_name).write_bytes(contents)
    return {"url": f"/uploads/{safe_name}"}


@app.websocket("/ws/notifications")
async def notifications_ws(websocket: WebSocket, token: str | None = None):
    if not token:
        await websocket.close(code=1008)
        return
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        await websocket.close(code=1008)
        return
    await websocket.accept()
    connections.setdefault(user_id, set()).add(websocket)
    try:
        while True:
            # Keep the connection alive; clients do not need to send anything.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        connections.get(user_id, set()).discard(websocket)


# --- Static frontend + uploads ---------------------------------------------
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    # The Vite build references assets at /assets/*, so serve that dir too —
    # without this the SPA fallback returns index.html as JS and the page
    # renders blank (root cause of the blank page on the first Vercel deploy).
    _assets_dir = STATIC_DIR / "assets"
    if _assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    # PWA files must be served with their real content types, not the SPA
    # fallback's index.html — so they get explicit routes BEFORE the
    # catch-all below (Starlette matches routes in registration order).
    _pwa_files = {
        "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
        "/sw.js": ("sw.js", "application/javascript"),
        "/offline.html": ("offline.html", "text/html; charset=utf-8"),
    }

    def _pwa_route(filename: str, media_type: str):
        async def _serve():
            path = STATIC_DIR / filename
            if not path.exists():
                return JSONResponse({"detail": "Not found"}, status_code=404)
            return FileResponse(path, media_type=media_type)

        return _serve

    for _route, (_filename, _media_type) in _pwa_files.items():
        app.add_api_route(_route, _pwa_route(_filename, _media_type), methods=["GET"])

    _icons_dir = STATIC_DIR / "icons"
    if _icons_dir.exists():
        app.mount("/icons", StaticFiles(directory=str(_icons_dir)), name="icons")

    @app.get("/{full_path:path}")
    async def spa_fallback(full_path: str):
        if full_path.startswith("api"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        index = STATIC_DIR / "index.html"
        if index.exists():
            # index.html must never be cached: it carries the current
            # bundle hash, so a stale copy keeps serving the old JS/CSS
            # (returning visitors saw "15 screeners" after a redeploy).
            # Hashed /assets/* files keep their own long caching.
            return FileResponse(
                index,
                headers={
                    "Cache-Control": "no-cache, no-store, must-revalidate",
                    "Pragma": "no-cache",
                    "Expires": "0",
                },
            )
        return JSONResponse({"detail": "Not found"}, status_code=404)
