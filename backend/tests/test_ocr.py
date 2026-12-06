import io
import logging
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models import HoldRequest, Medicine, PingRequest, SearchEvent, StockReport
from seed.seed_data import seed_database
from services import ocr_service


def _png_bytes(width: int = 300, height: int = 120) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=(255, 255, 255)).save(buf, format="PNG")
    return buf.getvalue()


def test_scan_rejects_invalid_content_even_with_jpg_extension(client: TestClient):
    res = client.post(
        "/api/prescription/scan",
        files={"file": ("fake.jpg", b"not actually an image payload", "image/jpeg")},
    )
    assert res.status_code == 400


def test_scan_rejects_disallowed_image_format_gif(client: TestClient):
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(255, 255, 255)).save(buf, format="GIF")
    res = client.post(
        "/api/prescription/scan",
        files={"file": ("rx.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert res.status_code == 400


def test_scan_rejects_over_8mb_file(client: TestClient):
    oversized = b"\x89PNG\r\n\x1a\n" + (b"\x00" * (8 * 1024 * 1024 + 50))
    res = client.post(
        "/api/prescription/scan",
        files={"file": ("huge.png", oversized, "image/png")},
    )
    assert res.status_code == 413


def test_scan_sample_prescription_extracts_3_medicines_and_stores_nothing(
    client: TestClient,
    db_session: Session,
    monkeypatch,
    caplog,
):
    seed_database(db_session, demo_reset=True)
    sample_path = Path(__file__).resolve().parents[1] / "seed" / "sample_prescription.png"
    assert sample_path.exists()
    sample_bytes = sample_path.read_bytes()

    secret_rx_text = (
        "Gulshan Care Clinic (Sample Prescription)\n"
        "Dr. S. Rahman, MBBS\n"
        "Rx\n"
        "1. Tab. Napa 500 mg\n"
        "1+0+1 after meal for 3 days\n"
        "2. Cap. Sergel 20 mg\n"
        "1+0+0 before breakfast\n"
        "3. Tab. Azithrocin 500 mg\n"
        "0+0+1 daily for 3 days\n"
    )
    monkeypatch.setattr(ocr_service, "_run_tesseract", lambda _img: secret_rx_text)

    before_counts = {
        "stock": db_session.execute(select(func.count(StockReport.id))).scalar_one(),
        "holds": db_session.execute(select(func.count(HoldRequest.id))).scalar_one(),
        "pings": db_session.execute(select(func.count(PingRequest.id))).scalar_one(),
        "events": db_session.execute(select(func.count(SearchEvent.id))).scalar_one(),
        "meds": db_session.execute(select(func.count(Medicine.id))).scalar_one(),
    }

    with caplog.at_level(logging.DEBUG):
        res = client.post(
            "/api/prescription/scan",
            files={"file": ("sample_prescription.png", sample_bytes, "image/png")},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["llm_cleanup_used"] is False
    assert "unreliable for OCR" in body["honesty_notice"]

    matched_brands = {
        c["matched_medicine"]["brand_name"]
        for c in body["candidates"]
        if c["matched_medicine"] is not None
    }
    assert {"Napa", "Sergel", "Azithrocin"}.issubset(matched_brands)

    # Privacy proof 1: nothing written to database
    after_counts = {
        "stock": db_session.execute(select(func.count(StockReport.id))).scalar_one(),
        "holds": db_session.execute(select(func.count(HoldRequest.id))).scalar_one(),
        "pings": db_session.execute(select(func.count(PingRequest.id))).scalar_one(),
        "events": db_session.execute(select(func.count(SearchEvent.id))).scalar_one(),
        "meds": db_session.execute(select(func.count(Medicine.id))).scalar_one(),
    }
    assert after_counts == before_counts

    # Privacy proof 2: extracted prescription text or raw image bytes never logged
    combined_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    assert "Napa" not in combined_logs
    assert "Sergel" not in combined_logs
    assert "Azithrocin" not in combined_logs
    assert "Rahman" not in combined_logs
    assert "IHDR" not in combined_logs
