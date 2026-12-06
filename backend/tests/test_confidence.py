from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from models import Medicine, Pharmacy, StockReport, StockSource, StockStatus
from models.types import make_point_value
from services.confidence_service import check_crowd_rate_limit, compute_confidence

FIXED_NOW = datetime(2026, 12, 6, 12, 0, 0, tzinfo=timezone.utc)


def _rep(
    status: StockStatus,
    source: StockSource,
    hours_ago: float,
    session: str | None = None,
) -> StockReport:
    return StockReport(
        pharmacy_id=1,
        medicine_id=1,
        status=status,
        source=source,
        reporter_session=session,
        reported_at=FIXED_NOW - timedelta(hours=hours_ago),
    )


def test_no_reports_and_reports_older_than_48h_return_no_data():
    empty = compute_confidence([], now=FIXED_NOW)
    assert empty.status_code == "no_data"
    assert empty.label == "No data"
    assert empty.score is None
    assert empty.last_confirmed_at is None
    assert empty.freshness_label == "No data"
    assert empty.sources == []
    assert empty.is_stale is True

    expired = compute_confidence(
        [_rep(StockStatus.in_stock, StockSource.owner_dashboard, 49.0)],
        now=FIXED_NOW,
    )
    assert expired.status_code == "no_data"
    assert expired.label == "No data"


def test_likely_in_stock_owner_and_ping_freshness():
    res = compute_confidence(
        [_rep(StockStatus.in_stock, StockSource.owner_dashboard, 0.2)],  # 12 min ago
        now=FIXED_NOW,
    )
    assert res.status_code == "likely_in_stock"
    assert res.label == "Likely in stock"
    assert res.score == 1.0
    assert res.freshness_label == "Confirmed 12 min ago"
    assert res.sources == ["owner_dashboard"]
    assert res.is_stale is False


def test_likely_out_and_low_stock_unconfirmed():
    out_res = compute_confidence(
        [_rep(StockStatus.out_of_stock, StockSource.ping_reply, 2.0)],
        now=FIXED_NOW,
    )
    assert out_res.status_code == "likely_out"
    assert out_res.label == "Likely out"
    assert out_res.score == -1.0
    assert out_res.freshness_label == "Confirmed 2 hrs ago"

    low_res = compute_confidence(
        [_rep(StockStatus.low, StockSource.owner_dashboard, 1.0)],
        now=FIXED_NOW,
    )
    assert low_res.status_code == "unconfirmed"
    assert low_res.label == "Unconfirmed"
    assert low_res.score == 0.4
    assert low_res.freshness_label == "Confirmed 1 hr ago"


def test_time_decay_causes_newer_owner_report_to_beat_stale_opposite():
    # Old out_of_stock (24h ago, decay = 0.5^4 = 0.0625) vs fresh in_stock (1h ago, decay = 0.8909)
    reports = [
        _rep(StockStatus.out_of_stock, StockSource.csv_upload, 24.0),
        _rep(StockStatus.in_stock, StockSource.owner_dashboard, 1.0),
    ]
    res = compute_confidence(reports, now=FIXED_NOW)
    assert res.status_code == "likely_in_stock"
    assert res.score is not None and res.score > 0.8
    assert res.sources == ["csv_upload", "owner_dashboard"]


def test_not_updated_today_freshness_label_after_24h():
    res = compute_confidence(
        [_rep(StockStatus.in_stock, StockSource.csv_upload, 30.0)],
        now=FIXED_NOW,
    )
    assert res.freshness_label == "Not updated today"
    assert res.is_stale is True


def test_crowd_only_capped_below_likely_in_stock():
    # Even 5 fresh in_stock crowd reports cannot reach >= 0.6
    reports = [
        _rep(StockStatus.in_stock, StockSource.crowd, 0.1 * i, session=f"s-{i}")
        for i in range(1, 6)
    ]
    res = compute_confidence(reports, now=FIXED_NOW)
    assert res.score == 0.55
    assert res.status_code == "unconfirmed"
    assert res.label == "Unconfirmed"
    assert res.sources == ["crowd"]


def test_crowd_rate_limit_10_minutes(db_session: Session):
    med = Medicine(
        brand_name="Napa",
        generic_name="Paracetamol",
        strength="500 mg",
        dosage_form="Tablet",
        company="Beximco",
        rx_required=False,
        searchable_text="napa paracetamol 500 mg tablet beximco",
    )
    pharm = Pharmacy(
        name="Test Pharma",
        address="Gulshan",
        phone="+8801700000001",
        lat=23.7925,
        lng=90.4143,
        location=make_point_value(90.4143, 23.7925, for_postgres=False),
        opening_hours={"mon": "09:00-23:00"},
        is_24h=False,
        dashboard_token_hash="tok-hash-1",
    )
    db_session.add_all([med, pharm])
    db_session.flush()

    assert check_crowd_rate_limit(
        db_session,
        pharmacy_id=pharm.id,
        medicine_id=med.id,
        reporter_session="visitor-1",
        now=FIXED_NOW,
    ) is True

    db_session.add(
        StockReport(
            pharmacy_id=pharm.id,
            medicine_id=med.id,
            status=StockStatus.in_stock,
            source=StockSource.crowd,
            reporter_session="visitor-1",
            reported_at=FIXED_NOW - timedelta(minutes=5),
        )
    )
    db_session.commit()

    # Same session within 10 min -> blocked
    assert check_crowd_rate_limit(
        db_session,
        pharmacy_id=pharm.id,
        medicine_id=med.id,
        reporter_session="visitor-1",
        now=FIXED_NOW,
    ) is False

    # Different session -> allowed
    assert check_crowd_rate_limit(
        db_session,
        pharmacy_id=pharm.id,
        medicine_id=med.id,
        reporter_session="visitor-2",
        now=FIXED_NOW,
    ) is True

    # Same session after 11 min -> allowed
    assert check_crowd_rate_limit(
        db_session,
        pharmacy_id=pharm.id,
        medicine_id=med.id,
        reporter_session="visitor-1",
        now=FIXED_NOW + timedelta(minutes=6),
    ) is True
