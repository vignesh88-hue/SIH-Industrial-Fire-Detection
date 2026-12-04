"""HTTP endpoints."""

from datetime import datetime, timezone
from typing import Literal

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from . import analytics
from .model_info import model_card
from .repository import DataUnavailableError, DetectionRepository, to_records
from .schemas import DailyStat, Detection, Health, Message, ModelCard, PriorityBand, RiskLevel, Site, Summary

router = APIRouter()

UNAVAILABLE = {503: {"model": Message, "description": "Prediction data not generated yet"}}


def get_repository(request: Request) -> DetectionRepository:
    return request.app.state.repository


def get_frame(repo: DetectionRepository = Depends(get_repository)):
    try:
        return repo.frame()
    except DataUnavailableError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@router.get("/", include_in_schema=False)
def root():
    return {"status": "online", "service": "SIH Industrial Fire Detection API", "docs": "/docs"}


@router.get("/health", response_model=Health, tags=["system"])
def health(repo: DetectionRepository = Depends(get_repository)):
    """Service status and freshness of the prediction data."""
    if not repo.available():
        return Health(status="no_data", detections=0)

    df = repo.frame()
    updated = repo.updated_at()
    now = datetime.now(timezone.utc)
    latest = pd.to_datetime(df["detected_at"], utc=True, errors="coerce").max() if len(df) else pd.NaT
    return Health(
        status="ok",
        detections=len(df),
        data_updated_at=updated.isoformat(),
        data_age_hours=round((now - updated).total_seconds() / 3600, 2),
        latest_detection_at=None if pd.isna(latest) else latest.isoformat(),
        latest_detection_age_hours=None if pd.isna(latest) else round((now - latest).total_seconds() / 3600, 2),
        first_date=df["acq_date"].min() if len(df) else None,
        last_date=df["acq_date"].max() if len(df) else None,
    )


@router.get("/api/detections", response_model=list[Detection], responses=UNAVAILABLE, tags=["detections"])
def list_detections(
    response: Response,
    df=Depends(get_frame),
    band: list[PriorityBand] | None = Query(None, description="Priority band(s)"),
    risk: list[RiskLevel] | None = Query(None, description="Legacy industrial-probability band(s)"),
    industrial: bool | None = Query(None, description="Filter by classifier prediction"),
    min_priority: float | None = Query(None, ge=0, le=100),
    start: str | None = Query(None, description="First acquisition date (YYYY-MM-DD)"),
    end: str | None = Query(None, description="Last acquisition date (YYYY-MM-DD)"),
    sort: Literal["time", "priority"] = Query("time", description="Newest first, or highest priority first"),
    limit: int | None = Query(None, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """Detections matching the filters. The total before paging is in the `X-Total-Count` header."""
    if band:
        df = df[df["priority_band"].isin(band)]
    if risk:
        df = df[df["risk_level"].isin(risk)]
    if industrial is not None:
        df = df[df["prediction"] == int(industrial)]
    if min_priority is not None:
        df = df[df["alert_priority"] >= min_priority]
    if start:
        df = df[df["acq_date"] >= start]
    if end:
        df = df[df["acq_date"] <= end]
    if sort == "priority":
        df = df.sort_values(["alert_priority", "detected_at"], ascending=False, kind="stable")

    response.headers["X-Total-Count"] = str(len(df))
    df = df.iloc[offset : offset + limit if limit else None]
    return to_records(df)


@router.get(
    "/api/detections/{detection_id}",
    response_model=Detection,
    responses={404: {"model": Message}, **UNAVAILABLE},
    tags=["detections"],
)
def get_detection(detection_id: str, df=Depends(get_frame)):
    match = df[df["id"] == detection_id]
    if match.empty:
        raise HTTPException(404, "Detection not found")
    return to_records(match)[0]


@router.get("/api/summary", response_model=Summary, responses=UNAVAILABLE, tags=["analytics"])
def get_summary(df=Depends(get_frame)):
    """Totals per class and priority band, plus FRP statistics."""
    return analytics.summary(df)


@router.get("/api/sites", response_model=list[Site], responses=UNAVAILABLE, tags=["analytics"])
def get_sites(
    df=Depends(get_frame),
    industrial_only: bool = Query(True, description="Only detections classified as industrial"),
):
    """Detections grouped into ~2 km sites, largest first."""
    return analytics.sites(df, industrial_only=industrial_only)


@router.get("/api/stats/daily", response_model=list[DailyStat], responses=UNAVAILABLE, tags=["analytics"])
def get_daily_stats(df=Depends(get_frame)):
    """Detections per day by class and priority band."""
    return analytics.daily(df)


@router.get("/api/model", response_model=ModelCard, tags=["model"])
def get_model(request: Request):
    """Classifier metadata, feature importances, evaluation metrics and the alert-priority formula."""
    return model_card(request.app.state.settings)
