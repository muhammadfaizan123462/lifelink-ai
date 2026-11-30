"""Vercel serverless entry point: exposes the FastAPI app.

The app package lives in backend/, so backend/ is added to sys.path.
Vercel env vars required (set in the project dashboard):
  DATABASE_URL=sqlite:////tmp/lifelink.db   (serverless fs is read-only
                                              except /tmp; seeded on cold start)
  UPLOADS_DIR=/tmp/uploads
  SECRET_KEY=<random string>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app  # noqa: E402,F401
