"""
SIH Industrial Fire Detection API.

    uvicorn api.main:app --reload          (run from the Backend/ directory)

Serves the predictions written by `python -m pipeline`.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings
from .repository import DetectionRepository
from .routers import router

DESCRIPTION = """
Satellite fire detections over Gujarat (NASA FIRMS VIIRS), enriched with
persistence and OpenStreetMap infrastructure features, classified as
industrial / non-industrial sources and ranked by **alert priority**.
"""


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    app = FastAPI(
        title="SIH Industrial Fire Detection API",
        version="2.0.0",
        description=DESCRIPTION,
    )
    app.state.settings = settings
    app.state.repository = DetectionRepository(settings.predictions_file)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET"],
        allow_headers=["*"],
        expose_headers=["X-Total-Count"],
    )
    app.include_router(router)
    return app


app = create_app()
