"""
End-to-end pipeline runner.

    python -m pipeline                       # last 30 days ending today (UTC)
    python -m pipeline --days 10
    python -m pipeline --start 2026-08-27 --end 2026-09-25
    python -m pipeline --interval-hours 6    # keep running, refresh every 6 h
    python -m pipeline --rescore             # re-score saved features (e.g. after retraining)

The FIRMS key is read from FIRMS_MAP_KEY or Backend/.env.
"""

import argparse
import logging
import time

import pandas as pd

from . import config
from .firms import download_firms_data
from .osm import compute_osm_features
from .predict import predict
from .scoring import add_alert_priority
from .temporal import compute_temporal_features
from .utils import write_csv_atomic

log = logging.getLogger("pipeline")


def run_pipeline(start_date, end_date, download=download_firms_data, osm_cache=None):
    start, end = pd.Timestamp(start_date).normalize(), pd.Timestamp(end_date).normalize()
    if start > end:
        raise ValueError("start date must be on or before end date")

    config.DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Download extra look-back days so detections at the start of the window
    # have a full 30-day history.
    history_start = start - pd.Timedelta(days=config.TEMPORAL_WINDOW_DAYS - 1)
    history = download(history_start, end)
    if not history.empty:
        write_csv_atomic(history, config.FIRMS_HISTORY_FILE)

    if history.empty:
        targets = pd.DataFrame(columns=["latitude", "longitude", "acq_date", "frp"])
    else:
        target_mask = pd.to_datetime(history["acq_date"]).between(start, end)
        targets = history[target_mask].reset_index(drop=True)
    log.info("%d detections in target window %s -> %s", len(targets), start.date(), end.date())

    log.info("Computing temporal features...")
    temporal_df = compute_temporal_features(targets, history)

    log.info("Computing OSM infrastructure features...")
    osm_df = compute_osm_features(targets, cache=osm_cache)

    features = pd.concat([targets.reset_index(drop=True), temporal_df, osm_df], axis=1)
    write_csv_atomic(features, config.FINAL_FEATURES_FILE)

    log.info("Scoring detections...")
    predictions = add_alert_priority(predict(features))
    write_csv_atomic(predictions, config.PREDICTIONS_FILE)

    if not predictions.empty:
        log.info("Priority bands: %s", predictions["priority_band"].value_counts().to_dict())
    log.info("Wrote %d predictions to %s", len(predictions), config.PREDICTIONS_FILE)
    return predictions


def rescore():
    """Re-score the saved feature file with the current models (no downloads)."""
    features = pd.read_csv(config.FINAL_FEATURES_FILE)
    predictions = add_alert_priority(predict(features))
    write_csv_atomic(predictions, config.PREDICTIONS_FILE)
    log.info("Re-scored %d detections -> %s", len(predictions), config.PREDICTIONS_FILE)
    if not predictions.empty:
        log.info("Priority bands: %s", predictions["priority_band"].value_counts().to_dict())
    return predictions


def parse_args(argv=None):
    parser = argparse.ArgumentParser(prog="python -m pipeline", description="SIH industrial fire detection pipeline")
    parser.add_argument("--start", help="Target start date YYYY-MM-DD")
    parser.add_argument("--end", help="Target end date YYYY-MM-DD (default: today, UTC)")
    parser.add_argument(
        "--days", type=int, default=30, help="Window length ending at --end when --start is not given (default 30)"
    )
    parser.add_argument(
        "--interval-hours",
        type=float,
        default=0,
        help="Re-run continuously every N hours (rolling window). 0 = run once.",
    )
    parser.add_argument(
        "--rescore", action="store_true", help="Only re-score data/final_features.csv with the current models"
    )
    return parser.parse_args(argv)


def resolve_dates(args):
    end = pd.Timestamp(args.end) if args.end else pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    start = pd.Timestamp(args.start) if args.start else end - pd.Timedelta(days=args.days - 1)
    return start, end


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)

    if args.rescore:
        rescore()
        return 0

    if args.interval_hours <= 0:
        run_pipeline(*resolve_dates(args))
        return 0

    if args.start or args.end:
        log.warning("--start/--end are ignored in --interval-hours mode; using a rolling %d-day window.", args.days)
        args.start = args.end = None

    while True:
        try:
            run_pipeline(*resolve_dates(args))
        except Exception:
            log.exception("Pipeline run failed; keeping previous predictions.")
        log.info("Next run in %.1f hours.", args.interval_hours)
        time.sleep(args.interval_hours * 3600)
