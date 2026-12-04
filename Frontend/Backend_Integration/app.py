"""
Deployment entry point kept at its original location so the existing Render
service (which runs `uvicorn app:app` from this folder) keeps working.

The real application lives in Backend/api; this file only loads it.

Render only redeploys when files in this folder change. If a Backend-only
change is not live, use "Manual Deploy -> Deploy latest commit" on Render.
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2] / "Backend"
sys.path.insert(0, str(BACKEND_DIR))

from api.main import app  # noqa: E402

__all__ = ["app"]
