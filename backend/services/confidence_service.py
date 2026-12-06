from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import StockReport, StockSource, StockStatus

SOURCE_WEIGHTS: dict[StockSource, float] = {
    StockSource.owner_dashboard: 1.0,
    StockSource.ping_reply: 0.9,
    StockSource.csv_upload: 0.85,
    StockSource.crowd: 0.5,
}

STATUS_SIGNS: dict[StockStatus, float] = {
    StockStatus.in_stock: 1.0,
    StockStatus.low: 0.4,
    StockStatus.out_of_stock: -1.0,
}

CONFIDENCE_WINDOW_HOURS = 48.0
HALF_LIFE_HOURS = 6.0
CROWD_ONLY_SCORE_CAP = 0.55
CROWD_RATE_LIMIT_MINUTES = 10


@dataclass(frozen=True)
class ConfidenceResult:
    status_code: str  # likely_in_stock | unconfirmed | likely_out | no_data
    label: str  # Likely in stock | Unconfirmed | Likely out | No data
    score: float | None
    last_confirmed_at: datetime | None
    freshness_label: str
    sources: list[str]
    is_stale: bool


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_freshness_label(last_confirmed_at: datetime | None, now: datetime) -> str:
    if last_confirmed_at is None:
        return "No data"
    delta = _ensure_utc(now) - _ensure_utc(last_confirmed_at)
    total_seconds = max(0.0, delta.total_seconds())
    minutes = int(total_seconds // 60)
    hours = int(total_seconds // 3600)

    if minutes < 1:
        return "Confirmed just now"
    if minutes < 60:
        return f"Confirmed {minutes} min ago"
    if hours < 24:
        unit = "hr" if hours == 1 else "hrs"
        return f"Confirmed {hours} {unit} ago"
    return "Not updated today"


def compute_confidence(
    reports: list[StockReport],
    *,
    now: datetime | None = None,
) -> ConfidenceResult:
    """Compute stock confidence from StockReport rows for a single (pharmacy, medicine)."""
    ref_now = _ensure_utc(now or datetime.now(timezone.utc))
    cutoff = ref_now - timedelta(hours=CONFIDENCE_WINDOW_HOURS)

    recent: list[StockReport] = []
    for r in reports:
        rep_at = _ensure_utc(r.reported_at)
        if rep_at >= cutoff:
            recent.append(r)

    if not recent:
        return ConfidenceResult(
            status_code="no_data",
            label="No data",
            score=None,
            last_confirmed_at=None,
            freshness_label="No data",
            sources=[],
            is_stale=True,
        )

    # For pharmacy-originated sources (owner_dashboard, ping_reply, csv_upload),
    # keep the most recent report per source so an owner toggling stock updates confidence immediately.
    latest_by_pharm_source: dict[StockSource, StockReport] = {}
    effective_reports: list[StockReport] = []
    for r in recent:
        if r.source == StockSource.crowd:
            effective_reports.append(r)
        else:
            prev = latest_by_pharm_source.get(r.source)
            if prev is None or _ensure_utc(r.reported_at) > _ensure_utc(prev.reported_at):
                latest_by_pharm_source[r.source] = r
    effective_reports.extend(latest_by_pharm_source.values())

    weighted_sum = 0.0
    weight_total = 0.0
    contributing_sources: set[str] = set()
    latest_ts: datetime | None = None

    for r in effective_reports:
        rep_at = _ensure_utc(r.reported_at)
        if latest_ts is None or rep_at > latest_ts:
            latest_ts = rep_at

        age_hours = max(0.0, (ref_now - rep_at).total_seconds() / 3600.0)
        base_weight = SOURCE_WEIGHTS[r.source]
        decay = 0.5 ** (age_hours / HALF_LIFE_HOURS)
        eff_weight = base_weight * decay
        sign = STATUS_SIGNS[r.status]

        weighted_sum += sign * eff_weight
        weight_total += eff_weight
        contributing_sources.add(r.source.value)

    if weight_total <= 0.0:
        return ConfidenceResult(
            status_code="no_data",
            label="No data",
            score=None,
            last_confirmed_at=None,
            freshness_label="No data",
            sources=[],
            is_stale=True,
        )

    raw_score = weighted_sum / weight_total

    # Anti-abuse: crowd-only reports can never produce high-confidence "Likely in stock"
    if contributing_sources == {StockSource.crowd.value}:
        raw_score = min(raw_score, CROWD_ONLY_SCORE_CAP)

    score = round(raw_score, 4)

    if score >= 0.6:
        status_code, label = "likely_in_stock", "Likely in stock"
    elif score <= -0.6:
        status_code, label = "likely_out", "Likely out"
    else:
        status_code, label = "unconfirmed", "Unconfirmed"

    age_latest_hours = max(0.0, (ref_now - latest_ts).total_seconds() / 3600.0) if latest_ts else 999.0
    is_stale = status_code in {"unconfirmed", "no_data"} or age_latest_hours >= 12.0

    return ConfidenceResult(
        status_code=status_code,
        label=label,
        score=score,
        last_confirmed_at=latest_ts,
        freshness_label=format_freshness_label(latest_ts, ref_now),
        sources=sorted(contributing_sources),
        is_stale=is_stale,
    )


def check_crowd_rate_limit(
    db: Session,
    *,
    pharmacy_id: int,
    medicine_id: int,
    reporter_session: str,
    now: datetime | None = None,
) -> bool:
    """Return True if a crowd report is allowed (no report from this session for pair in last 10 min)."""
    ref_now = _ensure_utc(now or datetime.now(timezone.utc))
    cutoff = ref_now - timedelta(minutes=CROWD_RATE_LIMIT_MINUTES)
    existing = db.execute(
        select(StockReport.id)
        .where(
            StockReport.pharmacy_id == pharmacy_id,
            StockReport.medicine_id == medicine_id,
            StockReport.source == StockSource.crowd,
            StockReport.reporter_session == reporter_session,
            StockReport.reported_at >= cutoff,
        )
        .limit(1)
    ).first()
    return existing is None
