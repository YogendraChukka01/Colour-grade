from pathlib import Path

import cv2
from fastapi.staticfiles import StaticFiles

from backend.api import app

cv2.setNumThreads(2)
dist = Path(__file__).resolve().parents[1] / "frontend/dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
