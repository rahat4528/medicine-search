from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from models import (
    HoldRequest,
    HoldStatus,
    Medicine,
    Pharmacy,
    PharmacyStatus,
    SearchEvent,
    StockReport,
    StockSource,
    StockStatus,
)
from schemas.search import (
    AlternativeStockOut,
    BestSplitOut,
    MedicineStockStatusOut,
    PharmacyDetailOut,
    PharmacySearchResultOut,
    SearchRequest,
    SearchResponse,
    SplitPharmacyStopOut,
)
from services.confidence_service import CONFIDENCE_WINDOW_HOURS, compute_confidence
from services.distance_service import DistanceBackend, round_area_cell
from services.medicine_service import normalize_strength_token

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
AVAILABILITY_NOTICE = "Availability may be outdated. Please confirm with the pharmacy."
EMERGENCY_NOTICE = "In an emergency call 999 or go to the nearest hospital."
ALT_DISCLAIMER = "Alternative: same generic. Ask the pharmacist to confirm."


def is_pharmacy_open_now(
    pharmacy: Pharmacy,
    *,
    now: datetime | None = None,
) -> tuple[bool, str]:
    settings = get_settings()
    ref_now = (now or datetime.now(timezone.utc)).astimezone(settings.tzinfo)
    if pharmacy.is_24h:
        return True, "24 hours"

    day_key = WEEKDAYS[ref_now.weekday()]
    hours_str = (pharmacy.opening_hours or {}).get(day_key, "09:00-23:00").strip().lower()
    if not hours_str or hours_str == "closed":
        return False, "Closed today"

    if hours_str in {"24h", "00:00-23:59", "00:00-24:00"}:
        return True, "24 hours"

    if "-" not in hours_str:
        return False, hours_str

    try:
        start_s, end_s = [p.strip() for p in hours_str.split("-", 1)]
        sh, sm = [int(x) for x in start_s.split(":", 1)]
        eh, em = [int(x) for x in end_s.split(":", 1)]
        now_mins = ref_now.hour * 60 + ref_now.minute
        start_mins = sh * 60 + sm
        end_mins = eh * 60 + em
        if end_mins >= start_mins:
            return start_mins <= now_mins <= end_mins, hours_str
        # Overnight window e.g. 18:00-02:00
        return (now_mins >= start_mins or now_mins <= end_mins), hours_str
    except (ValueError, TypeError):
        return False, hours_str


def compute_pharmacy_reliability(db: Session, pharmacy_ids: list[int]) -> dict[int, bool]:
    """Return {pharmacy_id: is_reliable} (>=80% agreement across >=10 verification points)."""
    if not pharmacy_ids:
        return {}

    reliability: dict[int, bool] = {pid: False for pid in pharmacy_ids}

    holds = db.execute(
        select(HoldRequest).where(
            HoldRequest.pharmacy_id.in_(pharmacy_ids),
            HoldRequest.status.in_([HoldStatus.accepted, HoldStatus.declined]),
        )
    ).scalars().all()

    crowd_reports = db.execute(
        select(StockReport).where(
            StockReport.pharmacy_id.in_(pharmacy_ids),
            StockReport.source == StockSource.crowd,
        )
    ).scalars().all()

    owner_reports = db.execute(
        select(StockReport).where(
            StockReport.pharmacy_id.in_(pharmacy_ids),
            StockReport.source.in_(
                [StockSource.owner_dashboard, StockSource.ping_reply, StockSource.csv_upload]
            ),
        )
    ).scalars().all()

    latest_owner_by_pair: dict[tuple[int, int], StockStatus] = {}
    for rep in sorted(owner_reports, key=lambda r: r.reported_at):
        latest_owner_by_pair[(rep.pharmacy_id, rep.medicine_id)] = rep.status

    tallies: dict[int, list[bool]] = defaultdict(list)

    for hold in holds:
        for mid in hold.medicine_ids:
            owner_status = latest_owner_by_pair.get((hold.pharmacy_id, mid))
            if owner_status is None:
                continue
            owner_positive = owner_status in {StockStatus.in_stock, StockStatus.low}
            tallies[hold.pharmacy_id].append(
                (hold.status == HoldStatus.accepted) == owner_positive
            )

    for crowd in crowd_reports:
        owner_status = latest_owner_by_pair.get((crowd.pharmacy_id, crowd.medicine_id))
        if owner_status is None:
            continue
        owner_positive = owner_status in {StockStatus.in_stock, StockStatus.low}
        crowd_positive = crowd.status in {StockStatus.in_stock, StockStatus.low}
        tallies[crowd.pharmacy_id].append(owner_positive == crowd_positive)

    for pid, outcomes in tallies.items():
        if len(outcomes) >= 10:
            ratio = sum(1 for ok in outcomes if ok) / len(outcomes)
            reliability[pid] = ratio >= 0.8

    return reliability


def _medicine_equivalence_key(med: Medicine) -> tuple[str, str, str]:
    _, norm_strength = normalize_strength_token(med.strength)
    return (
        med.generic_name.strip().lower(),
        (norm_strength or med.strength).strip().lower(),
        med.dosage_form.strip().lower(),
    )


def _compute_best_split(
    results: list[PharmacySearchResultOut],
    requested_meds: list[Medicine],
) -> BestSplitOut | None:
    if len(requested_meds) < 2 or not results:
        return None
    if any(r.covers_all for r in results):
        return None

    med_name_map = {m.id: m.brand_name for m in requested_meds}
    target_ids = {m.id for m in requested_meds}

    # Prefer open pharmacies first; if none are open with coverage, allow all nearby
    pool = [r for r in results if r.open_now] or results

    covered_by_pharm: dict[int, set[int]] = {}
    for r in pool:
        covered_by_pharm[r.pharmacy_id] = {
            m.medicine_id
            for m in r.medicines
            if m.status_code == "likely_in_stock" or m.covered_by_alternative
        }

    # Greedy set cover (at most 2 pharmacies, nearest first on coverage ties)
    remaining = set(target_ids)
    chosen: list[tuple[PharmacySearchResultOut, list[int]]] = []
    used_ids: set[int] = set()

    for _ in range(2):
        if not remaining:
            break
        best_candidate: PharmacySearchResultOut | None = None
        best_gain: list[int] = []
        for r in pool:
            if r.pharmacy_id in used_ids:
                continue
            gain = [m.id for m in requested_meds if m.id in remaining and m.id in covered_by_pharm[r.pharmacy_id]]
            if not gain:
                continue
            if (
                best_candidate is None
                or len(gain) > len(best_gain)
                or (len(gain) == len(best_gain) and r.distance_m < best_candidate.distance_m)
            ):
                best_candidate = r
                best_gain = gain
        if best_candidate is None:
            break
        used_ids.add(best_candidate.pharmacy_id)
        chosen.append((best_candidate, best_gain))
        remaining -= set(best_gain)

    if len(chosen) < 2:
        return None

    total_covered = len(target_ids) - len(remaining)
    if total_covered <= max((r.coverage_count for r in results), default=0):
        return None

    stops = [
        SplitPharmacyStopOut(
            pharmacy_id=r.pharmacy_id,
            name=r.name,
            address=r.address,
            distance_m=r.distance_m,
            open_now=r.open_now,
            covered_medicine_ids=gain,
            covered_medicine_names=[med_name_map[mid] for mid in gain],
        )
        for r, gain in chosen
    ]
    explanation = (
        f"No single nearby pharmacy covers all {len(requested_meds)} medicines. "
        f"Visiting {stops[0].name} ({len(stops[0].covered_medicine_ids)}) and "
        f"{stops[1].name} ({len(stops[1].covered_medicine_ids)}) covers "
        f"{total_covered} of {len(requested_meds)}."
    )
    return BestSplitOut(
        stops=stops,
        total_covered=total_covered,
        total_requested=len(requested_meds),
        explanation=explanation,
    )


def search_pharmacies(
    db: Session,
    payload: SearchRequest,
    *,
    now: datetime | None = None,
    distance_backend: DistanceBackend | None = None,
    log_event: bool = True,
) -> SearchResponse:
    settings = get_settings()
    ref_now = now or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)

    center_lat = payload.lat if payload.lat is not None else settings.default_center_lat
    center_lng = payload.lng if payload.lng is not None else settings.default_center_lng
    radius_m = min(
        payload.radius_m if payload.radius_m is not None else settings.default_radius_m,
        settings.max_radius_m,
    )

    # Preserve input order while deduplicating medicine_ids
    unique_med_ids = list(dict.fromkeys(payload.medicine_ids))
    meds_by_id = {
        m.id: m
        for m in db.execute(select(Medicine).where(Medicine.id.in_(unique_med_ids))).scalars().all()
    }
    requested_meds = [meds_by_id[mid] for mid in unique_med_ids if mid in meds_by_id]
    if not requested_meds:
        return SearchResponse(
            center={"lat": center_lat, "lng": center_lng},
            radius_m=radius_m,
            distance_backend=(distance_backend or DistanceBackend()).mode,
            total_results=0,
            page=payload.page,
            page_size=payload.page_size,
            notice=AVAILABILITY_NOTICE,
            emergency_notice=EMERGENCY_NOTICE,
            best_split=None,
            results=[],
        )

    backend = distance_backend or DistanceBackend()
    nearby = backend.find_nearby(db, lat=center_lat, lng=center_lng, radius_m=radius_m)

    # Filter open/24h upfront when requested
    filtered_nearby = []
    open_map: dict[int, tuple[bool, str]] = {}
    for item in nearby:
        pharm = item.pharmacy
        if payload.only_24h and not pharm.is_24h:
            continue
        open_now, today_hours = is_pharmacy_open_now(pharm, now=ref_now)
        if payload.open_now_only and not open_now:
            continue
        open_map[pharm.id] = (open_now, today_hours)
        filtered_nearby.append(item)

    # Preload alternatives map when include_alternatives=True
    alt_meds_by_req_id: dict[int, list[Medicine]] = {m.id: [] for m in requested_meds}
    all_relevant_med_ids: set[int] = {m.id for m in requested_meds}
    if payload.include_alternatives:
        all_meds = list(db.execute(select(Medicine)).scalars().all())
        by_equiv: dict[tuple[str, str, str], list[Medicine]] = defaultdict(list)
        for m in all_meds:
            by_equiv[_medicine_equivalence_key(m)].append(m)
        for req_m in requested_meds:
            alts = [
                cand
                for cand in by_equiv[_medicine_equivalence_key(req_m)]
                if cand.id != req_m.id
            ]
            alt_meds_by_req_id[req_m.id] = alts
            for a in alts:
                all_relevant_med_ids.add(a.id)

    # Load all stock reports in the 48h window for candidate pharmacies & medicines
    pharm_ids = [item.pharmacy.id for item in filtered_nearby]
    reports_by_pair: dict[tuple[int, int], list[StockReport]] = defaultdict(list)
    if pharm_ids:
        cutoff = ref_now - timedelta(hours=CONFIDENCE_WINDOW_HOURS)
        reps = db.execute(
            select(StockReport).where(
                StockReport.pharmacy_id.in_(pharm_ids),
                StockReport.medicine_id.in_(all_relevant_med_ids),
                StockReport.reported_at >= cutoff,
            )
        ).scalars().all()
        for r in reps:
            reports_by_pair[(r.pharmacy_id, r.medicine_id)].append(r)

    reliability_map = compute_pharmacy_reliability(db, pharm_ids)

    evaluated: list[PharmacySearchResultOut] = []
    med_found_any: dict[int, bool] = {m.id: False for m in requested_meds}

    for item in filtered_nearby:
        pharm = item.pharmacy
        open_now, today_hours = open_map[pharm.id]

        med_statuses: list[MedicineStockStatusOut] = []
        direct_coverage = 0
        total_coverage = 0
        conf_scores: list[float] = []
        any_stale = False

        for med in requested_meds:
            conf = compute_confidence(reports_by_pair.get((pharm.id, med.id), []), now=ref_now)
            if conf.is_stale:
                any_stale = True
            if conf.status_code == "likely_in_stock":
                direct_coverage += 1
                med_found_any[med.id] = True

            alt_outputs: list[AlternativeStockOut] = []
            covered_by_alt = False
            if payload.include_alternatives and conf.status_code != "likely_in_stock":
                for alt_med in alt_meds_by_req_id.get(med.id, []):
                    alt_conf = compute_confidence(
                        reports_by_pair.get((pharm.id, alt_med.id), []), now=ref_now
                    )
                    if alt_conf.status_code == "likely_in_stock":
                        covered_by_alt = True
                        alt_outputs.append(
                            AlternativeStockOut(
                                medicine_id=alt_med.id,
                                brand_name=alt_med.brand_name,
                                generic_name=alt_med.generic_name,
                                strength=alt_med.strength,
                                dosage_form=alt_med.dosage_form,
                                company=alt_med.company,
                                rx_required=alt_med.rx_required,
                                status_code=alt_conf.status_code,
                                label=alt_conf.label,
                                score=alt_conf.score,
                                last_confirmed_at=alt_conf.last_confirmed_at,
                                freshness_label=alt_conf.freshness_label,
                                sources=alt_conf.sources,
                                disclaimer=ALT_DISCLAIMER,
                            )
                        )

            if conf.status_code == "likely_in_stock" or covered_by_alt:
                total_coverage += 1

            conf_scores.append(conf.score if conf.score is not None else 0.0)
            med_statuses.append(
                MedicineStockStatusOut(
                    medicine_id=med.id,
                    brand_name=med.brand_name,
                    generic_name=med.generic_name,
                    strength=med.strength,
                    dosage_form=med.dosage_form,
                    rx_required=med.rx_required,
                    status_code=conf.status_code,
                    label=conf.label,
                    score=conf.score,
                    last_confirmed_at=conf.last_confirmed_at,
                    freshness_label=conf.freshness_label,
                    sources=conf.sources,
                    is_stale=conf.is_stale,
                    covered_by_alternative=covered_by_alt,
                    alternatives=alt_outputs,
                )
            )

        avg_conf = round(sum(conf_scores) / len(conf_scores), 4)
        evaluated.append(
            PharmacySearchResultOut(
                pharmacy_id=pharm.id,
                name=pharm.name,
                address=pharm.address,
                phone=pharm.phone,
                lat=pharm.lat,
                lng=pharm.lng,
                distance_m=item.distance_m,
                is_24h=pharm.is_24h,
                is_verified=pharm.is_verified,
                is_reliable=reliability_map.get(pharm.id, False),
                open_now=open_now,
                today_hours=today_hours,
                coverage_count=total_coverage,
                direct_coverage_count=direct_coverage,
                total_requested=len(requested_meds),
                covers_all=(total_coverage == len(requested_meds)),
                avg_confidence=avg_conf,
                has_stale_items=any_stale,
                medicines=med_statuses,
            )
        )

    # Ranking:
    # (1) covers ALL requested medicines with "Likely in stock" (direct before alt-assisted)
    # (2) highest coverage count
    # (3) higher average confidence
    # (4) open now
    # (5) nearest
    evaluated.sort(
        key=lambda r: (
            -(1 if r.direct_coverage_count == r.total_requested else 0),
            -(1 if r.covers_all else 0),
            -r.coverage_count,
            -r.avg_confidence,
            -(1 if r.open_now else 0),
            r.distance_m,
        )
    )

    capped = evaluated[:30]
    best_split = _compute_best_split(capped, requested_meds)

    start_idx = (payload.page - 1) * payload.page_size
    end_idx = start_idx + payload.page_size
    paged = capped[start_idx:end_idx]

    if log_event:
        cell = round_area_cell(center_lat, center_lng)
        for med in requested_meds:
            db.add(
                SearchEvent(
                    medicine_id=med.id,
                    area_cell=cell,
                    found_any=med_found_any[med.id],
                    created_at=ref_now,
                )
            )
        db.commit()

    return SearchResponse(
        center={"lat": center_lat, "lng": center_lng},
        radius_m=radius_m,
        distance_backend=backend.mode,
        total_results=len(capped),
        page=payload.page,
        page_size=payload.page_size,
        notice=AVAILABILITY_NOTICE,
        emergency_notice=EMERGENCY_NOTICE,
        best_split=best_split,
        results=paged,
    )


def get_pharmacy_detail(
    db: Session,
    pharmacy_id: int,
    medicine_ids: list[int] | None = None,
    *,
    now: datetime | None = None,
) -> PharmacyDetailOut | None:
    pharm = db.get(Pharmacy, pharmacy_id)
    if pharm is None or pharm.status != PharmacyStatus.approved:
        return None

    ref_now = now or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)
    open_now, today_hours = is_pharmacy_open_now(pharm, now=ref_now)

    cutoff = ref_now - timedelta(hours=CONFIDENCE_WINDOW_HOURS)
    reps_stmt = select(StockReport).where(
        StockReport.pharmacy_id == pharm.id,
        StockReport.reported_at >= cutoff,
    )
    if medicine_ids:
        reps_stmt = reps_stmt.where(StockReport.medicine_id.in_(medicine_ids))
    reps = db.execute(reps_stmt).scalars().all()

    reports_by_med: dict[int, list[StockReport]] = defaultdict(list)
    for r in reps:
        reports_by_med[r.medicine_id].append(r)

    if medicine_ids:
        meds = list(
            db.execute(select(Medicine).where(Medicine.id.in_(medicine_ids))).scalars().all()
        )
    else:
        med_ids_with_reports = list(reports_by_med.keys())
        meds = (
            list(
                db.execute(
                    select(Medicine).where(Medicine.id.in_(med_ids_with_reports)).order_by(Medicine.brand_name)
                )
                .scalars()
                .all()
            )
            if med_ids_with_reports
            else []
        )

    med_items: list[MedicineStockStatusOut] = []
    for med in meds:
        conf = compute_confidence(reports_by_med.get(med.id, []), now=ref_now)
        med_items.append(
            MedicineStockStatusOut(
                medicine_id=med.id,
                brand_name=med.brand_name,
                generic_name=med.generic_name,
                strength=med.strength,
                dosage_form=med.dosage_form,
                rx_required=med.rx_required,
                status_code=conf.status_code,
                label=conf.label,
                score=conf.score,
                last_confirmed_at=conf.last_confirmed_at,
                freshness_label=conf.freshness_label,
                sources=conf.sources,
                is_stale=conf.is_stale,
            )
        )

    reliability = compute_pharmacy_reliability(db, [pharm.id]).get(pharm.id, False)
    return PharmacyDetailOut(
        pharmacy_id=pharm.id,
        name=pharm.name,
        address=pharm.address,
        phone=pharm.phone,
        lat=pharm.lat,
        lng=pharm.lng,
        is_24h=pharm.is_24h,
        is_verified=pharm.is_verified,
        is_reliable=reliability,
        open_now=open_now,
        today_hours=today_hours,
        opening_hours=pharm.opening_hours or {},
        notice=AVAILABILITY_NOTICE,
        emergency_notice=EMERGENCY_NOTICE,
        medicines=med_items,
    )
