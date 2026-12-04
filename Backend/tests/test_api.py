PRIORITY_KEYS = {"Critical", "High", "Watch", "Routine"}


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["detections"] == 390
    assert body["first_date"] == "2026-08-27"
    assert body["latest_detection_at"].startswith("2026-09-25")
    assert body["latest_detection_age_hours"] > 0


def test_detections_have_stable_unique_ids(client):
    first = client.get("/api/detections").json()
    second = client.get("/api/detections").json()
    ids = [d["id"] for d in first]
    assert len(ids) == len(set(ids)) == 390
    assert ids == [d["id"] for d in second]
    assert all(d["priority_band"] in PRIORITY_KEYS for d in first)


def test_default_order_is_newest_first(client):
    times = [d["detected_at"] for d in client.get("/api/detections").json()]
    assert times == sorted(times, reverse=True)


def test_priority_sort_filters_and_paging(client):
    response = client.get("/api/detections", params={"sort": "priority", "band": ["Critical", "High"], "limit": 5})
    body = response.json()
    assert len(body) == 5
    assert int(response.headers["X-Total-Count"]) >= 5
    scores = [d["alert_priority"] for d in body]
    assert scores == sorted(scores, reverse=True)
    assert {d["priority_band"] for d in body} <= {"Critical", "High"}


def test_date_and_industrial_filters(client):
    body = client.get("/api/detections", params={"start": "2026-09-20", "industrial": True}).json()
    assert body
    assert all(d["acq_date"] >= "2026-09-20" and d["prediction"] == 1 for d in body)


def test_invalid_filter_is_422(client):
    assert client.get("/api/detections", params={"band": "Severe"}).status_code == 422


def test_get_one_and_404(client):
    first = client.get("/api/detections", params={"limit": 1}).json()[0]
    assert client.get(f"/api/detections/{first['id']}").json()["id"] == first["id"]
    assert client.get("/api/detections/FIRMS-NOPE").status_code == 404


def test_summary(client):
    body = client.get("/api/summary").json()
    assert body["total"] == 390
    assert sum(body["priority"].values()) == 390
    assert body["industrial"] + body["non_industrial"] == 390


def test_sites(client):
    sites = client.get("/api/sites").json()
    assert sites
    assert sites == sorted(sites, key=lambda s: -s["detections"])
    assert sum(s["detections"] for s in sites) == client.get("/api/summary").json()["industrial"]


def test_daily_stats(client):
    days = client.get("/api/stats/daily").json()
    assert [d["date"] for d in days] == sorted(d["date"] for d in days)
    assert sum(d["total"] for d in days) == 390


def test_model_card(client):
    body = client.get("/api/model").json()
    assert body["model"]["algorithm"] == "RandomForestClassifier"
    assert body["model"]["feature_importances"]
    assert body["osm_blind_model"]["features"]
    assert "latitude" not in body["model"]["features"]
    assert body["metrics"]["samples"]["labelled"] > 0
    assert len(body["metrics"]["ablation"]) == 4
    assert [b["band"] for b in body["alert_priority"]["bands"]] == ["Critical", "High", "Watch", "Routine"]


def test_cors_preflight(client):
    response = client.options(
        "/api/detections",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_empty_predictions_file(client_factory, tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("latitude,longitude,acq_date,acq_time,frp,probability_industrial,prediction,risk_level\n")
    client = client_factory(path)
    assert client.get("/api/detections").json() == []
    assert client.get("/api/summary").json()["total"] == 0
    assert client.get("/api/sites").json() == []
    assert client.get("/health").json()["detections"] == 0


def test_missing_predictions_file(client_factory, tmp_path):
    client = client_factory(tmp_path / "missing.csv")
    assert client.get("/api/detections").status_code == 503
    assert client.get("/health").json()["status"] == "no_data"


def test_reloads_when_file_changes(client_factory, tmp_path):
    import os

    path = tmp_path / "p.csv"
    header = "latitude,longitude,acq_date,acq_time,frp,probability_industrial\n"
    path.write_text(header + "21.1,72.6,2026-09-01,100,5.0,0.1\n")
    client = client_factory(path)
    assert len(client.get("/api/detections").json()) == 1

    path.write_text(header + "21.1,72.6,2026-09-01,100,5.0,0.1\n21.2,72.7,2026-09-02,200,6.0,0.9\n")
    stat = path.stat()
    os.utime(path, (stat.st_atime, stat.st_mtime + 5))
    assert len(client.get("/api/detections").json()) == 2
