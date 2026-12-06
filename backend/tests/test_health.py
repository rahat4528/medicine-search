from fastapi.testclient import TestClient

from app.main import create_app


def test_health_endpoint():
    app = create_app()
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["timezone"] == "Asia/Dhaka"
    assert body["distance_backend"] in {"postgis", "haversine"}
    assert body["default_center"] == {"lat": 23.7925, "lng": 90.4143}
    assert body["default_radius_m"] == 3000
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
