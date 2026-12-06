import re
from dataclasses import dataclass

from rapidfuzz import fuzz
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app.database import is_postgres
from models import Medicine

FORM_ALIASES: dict[str, str] = {
    "tab": "tablet",
    "tabs": "tablet",
    "tablet": "tablet",
    "tablets": "tablet",
    "cap": "capsule",
    "caps": "capsule",
    "capsule": "capsule",
    "capsules": "capsule",
    "syp": "syrup",
    "syrup": "syrup",
    "susp": "suspension",
    "suspension": "suspension",
    "inj": "injection",
    "injection": "injection",
    "inh": "inhaler",
    "inhaler": "inhaler",
    "drop": "drops",
    "drops": "drops",
    "pwdr": "powder",
    "powder": "powder",
    "sachet": "powder",
}

BANGLA_PHRASE_MAP: dict[str, str] = {
    "নাপা": "napa",
    "এইস": "ace",
    "প্যারাসিটামল": "paracetamol",
    "সার্জেল": "sergel",
    "সেকলো": "seclo",
    "ম্যাক্সপ্রো": "maxpro",
    "অ্যাজিথ্রোসিন": "azithrocin",
    "অ্যাজিথ্রোমাইসিন": "azithromycin",
    "জিম্যাক্স": "zimax",
    "ফেক্সো": "fexo",
    "অ্যালাট্রল": "alatrol",
    "ওমেপ্রাজল": "omeprazole",
    "ইসোমেপ্রাজল": "esomeprazole",
    "অ্যামোক্সিসিলিন": "amoxicillin",
    "মক্সাসিল": "moxacil",
    "সিপ্রোসিন": "ciprocin",
    "ফিলমেট": "filmet",
    "ওরস্যালাইন": "orsaline",
    "এন্টাসিড": "entacyd",
    "মোনাস": "monas",
    "সিভিট": "ceevit",
    "ট্যাবলেট": "tablet",
    "ট্যাব": "tab",
    "ক্যাপসুল": "capsule",
    "ক্যাপ": "cap",
    "সিরাপ": "syrup",
    "ইনজেকশন": "injection",
    "এমজি": "mg",
}

_BANGLA_CHAR_MAP: dict[str, str] = {
    "অ": "o", "আ": "a", "ই": "i", "ঈ": "i", "উ": "u", "ঊ": "u", "এ": "e", "ঐ": "oi",
    "ও": "o", "ঔ": "ou", "া": "a", "ি": "i", "ী": "i", "ু": "u", "ূ": "u", "ে": "e",
    "ৈ": "oi", "ো": "o", "ৌ": "ou", "ক": "k", "খ": "kh", "গ": "g", "ঘ": "gh", "ঙ": "ng",
    "চ": "ch", "ছ": "ch", "জ": "j", "ঝ": "jh", "ট": "t", "ঠ": "th", "ড": "d", "ঢ": "dh",
    "ণ": "n", "ত": "t", "থ": "th", "দ": "d", "ধ": "dh", "ন": "n", "প": "p", "ফ": "f",
    "ব": "b", "ভ": "bh", "ম": "m", "য": "j", "র": "r", "ল": "l", "শ": "sh", "ষ": "sh",
    "স": "s", "হ": "h", "ড়": "r", "ঢ়": "r", "য়": "y", "ং": "ng", "ঃ": "h", "্": "",
    "০": "0", "১": "1", "২": "2", "৩": "3", "৪": "4", "৫": "5", "৬": "6", "৭": "7",
    "৮": "8", "৯": "9",
}

_STRENGTH_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|iu)(?:\s*/\s*(\d*(?:\.\d+)?)\s*(ml|puff|sachet))?", re.IGNORECASE)
_SIG_NOISE_RE = re.compile(
    r"\b(rx|days?|daily|after|before|meal|meals|breakfast|dinner|lunch|morning|night|for|times?|bid|tid|qid|od|bd|hs|sos|stat)\b",
    re.IGNORECASE,
)
_DOSAGE_SCHEDULE_RE = re.compile(r"\b\d+\s*\+\s*\d+\s*\+\s*\d+\b")
_LEADING_NUM_RE = re.compile(r"^\s*\d+[\.\)]\s*")


@dataclass
class ParsedMedicineQuery:
    cleaned_text: str
    name_tokens: str
    strength_mg: float | None
    strength_raw: str | None
    dosage_form: str | None


def transliterate_bangla(raw: str) -> str:
    text_val = raw.strip()
    for bn, en in BANGLA_PHRASE_MAP.items():
        text_val = text_val.replace(bn, f" {en} ")
    out_chars: list[str] = []
    for ch in text_val:
        if ch in _BANGLA_CHAR_MAP:
            out_chars.append(_BANGLA_CHAR_MAP[ch])
        else:
            out_chars.append(ch)
    return re.sub(r"\s+", " ", "".join(out_chars)).strip()


def normalize_strength_token(value: str) -> tuple[float | None, str | None]:
    """Convert strength expressions such as '0.5g' or '500mg' into canonical mg value + canonical string."""
    m = _STRENGTH_RE.search(value)
    if not m:
        return None, None
    num = float(m.group(1))
    unit = m.group(2).lower()
    denom_num = m.group(3)
    denom_unit = m.group(4).lower() if m.group(4) else None

    if denom_unit:
        denom_str = f"{denom_num or ''}{denom_unit}"
        return None, f"{num:g} {unit}/{denom_str}"

    if unit == "g":
        mg = num * 1000.0
        return mg, f"{mg:g} mg"
    if unit == "mg":
        return num, f"{num:g} mg"
    if unit == "mcg":
        return num / 1000.0, f"{num:g} mcg"
    return None, f"{num:g} {unit}"


def parse_medicine_text(raw_text: str) -> ParsedMedicineQuery:
    text_val = transliterate_bangla(raw_text)
    text_val = _LEADING_NUM_RE.sub("", text_val)
    text_val = _DOSAGE_SCHEDULE_RE.sub(" ", text_val)
    text_val = _SIG_NOISE_RE.sub(" ", text_val)

    strength_mg, strength_raw = normalize_strength_token(text_val)
    text_no_strength = _STRENGTH_RE.sub(" ", text_val)

    # Extract dosage form aliases
    detected_form: str | None = None
    kept_tokens: list[str] = []
    for raw_tok in re.split(r"[\s,;|/]+", text_no_strength):
        tok = raw_tok.strip(".:()[]{}").lower()
        if not tok:
            continue
        if tok in FORM_ALIASES and detected_form is None:
            detected_form = FORM_ALIASES[tok]
            continue
        kept_tokens.append(tok)

    name_tokens = " ".join(kept_tokens).strip()
    cleaned = " ".join(p for p in [name_tokens, strength_raw or "", detected_form or ""] if p).strip()
    return ParsedMedicineQuery(
        cleaned_text=cleaned or raw_text.strip().lower(),
        name_tokens=name_tokens,
        strength_mg=strength_mg,
        strength_raw=strength_raw,
        dosage_form=detected_form,
    )


def _score_candidate(parsed: ParsedMedicineQuery, med: Medicine) -> tuple[float, float]:
    """Return (raw_sort_score, display_score_0_to_100)."""
    q_name = parsed.name_tokens or parsed.cleaned_text
    if not q_name:
        return 0.0, 0.0

    brand_l = med.brand_name.lower()
    generic_l = med.generic_name.lower()

    if q_name == brand_l:
        name_score = 100.0
    elif q_name == generic_l:
        name_score = 94.0
    elif brand_l.startswith(q_name):
        name_score = 88.0
    elif generic_l.startswith(q_name):
        name_score = 84.0
    else:
        brand_ratio = max(
            fuzz.WRatio(q_name, brand_l),
            fuzz.partial_ratio(q_name, brand_l) * 0.88,
        )
        generic_ratio = max(
            fuzz.WRatio(q_name, generic_l),
            fuzz.partial_ratio(q_name, generic_l) * 0.86,
        )
        name_score = max(brand_ratio, generic_ratio * 0.95) * 0.85

    score = name_score

    # Strength match bonus / mismatch penalty
    med_mg, med_strength_norm = normalize_strength_token(med.strength)
    if parsed.strength_mg is not None and med_mg is not None:
        if abs(parsed.strength_mg - med_mg) < 1e-6:
            score += 8.0
        else:
            score -= 18.0
    elif parsed.strength_raw and med_strength_norm:
        if parsed.strength_raw.lower() == med_strength_norm.lower():
            score += 8.0
        else:
            score -= 12.0

    # Dosage form bonus / mismatch penalty
    if parsed.dosage_form:
        if med.dosage_form.lower() == parsed.dosage_form.lower():
            score += 6.0
        else:
            score -= 12.0

    raw = max(0.0, score)
    display = round(min(100.0, raw), 2)
    return raw, display


def normalize(raw_text: str, db: Session, limit: int = 5, min_score: float = 45.0) -> list[tuple[Medicine, float]]:
    """Normalize raw medicine text into ranked (Medicine, score) candidates."""
    cleaned = raw_text.strip()
    if not cleaned:
        return []

    parsed = parse_medicine_text(cleaned)
    all_meds = list(db.execute(select(Medicine)).scalars().all())
    scored: list[tuple[Medicine, float, float]] = []

    for med in all_meds:
        raw, display = _score_candidate(parsed, med)
        if display >= min_score:
            scored.append((med, raw, display))

    scored.sort(key=lambda item: (-item[1], item[0].brand_name.lower()))
    return [(med, display) for med, _raw, display in scored[:limit]]


def suggest_medicines(query: str, db: Session, limit: int = 10) -> list[Medicine]:
    """Autocomplete medicines by brand or generic using prefix + trigram (PG) + rapidfuzz."""
    q = query.strip()
    if not q:
        return list(db.execute(select(Medicine).order_by(Medicine.brand_name).limit(limit)).scalars().all())

    parsed = parse_medicine_text(q)
    q_norm = (parsed.name_tokens or transliterate_bangla(q)).lower()

    # Fast SQL prefilter (prefix + ILIKE + pg_trgm similarity when on PostgreSQL)
    prefix_pat = f"{q_norm}%"
    like_pat = f"%{q_norm}%"
    if is_postgres(db) and len(q_norm) >= 3:
        stmt = (
            select(Medicine)
            .where(
                or_(
                    func.lower(Medicine.brand_name).like(prefix_pat),
                    func.lower(Medicine.generic_name).like(prefix_pat),
                    Medicine.searchable_text.ilike(like_pat),
                    text("similarity(searchable_text, :q) > 0.15").bindparams(q=q_norm),
                )
            )
            .limit(40)
        )
        candidates = list(db.execute(stmt).scalars().all())
    else:
        stmt = (
            select(Medicine)
            .where(
                or_(
                    func.lower(Medicine.brand_name).like(prefix_pat),
                    func.lower(Medicine.generic_name).like(prefix_pat),
                    Medicine.searchable_text.ilike(like_pat),
                )
            )
            .limit(40)
        )
        candidates = list(db.execute(stmt).scalars().all())

    # If prefix/substring yields too few hits (e.g., typo), score across catalog with rapidfuzz
    if len(candidates) < limit:
        candidates = list(db.execute(select(Medicine)).scalars().all())

    scored = [(med, *_score_candidate(parsed, med)) for med in candidates]
    # Keep matches with meaningful relevance
    filtered = [item for item in scored if item[2] >= 45.0]
    filtered.sort(key=lambda item: (-item[1], item[0].brand_name.lower()))
    return [med for med, _raw, _disp in filtered[:limit]]


def alternatives(medicine_id: int, db: Session) -> tuple[Medicine | None, list[Medicine]]:
    """Return other brands with the EXACT same generic_name + strength + dosage_form."""
    target = db.get(Medicine, medicine_id)
    if target is None:
        return None, []

    _, target_strength = normalize_strength_token(target.strength)
    target_strength_key = (target_strength or target.strength).strip().lower()
    target_generic_key = target.generic_name.strip().lower()
    target_form_key = target.dosage_form.strip().lower()

    candidates = list(
        db.execute(
            select(Medicine)
            .where(
                Medicine.id != target.id,
                func.lower(Medicine.generic_name) == target_generic_key,
                func.lower(Medicine.dosage_form) == target_form_key,
            )
            .order_by(Medicine.brand_name)
        )
        .scalars()
        .all()
    )

    exact_matches: list[Medicine] = []
    for med in candidates:
        _, med_strength = normalize_strength_token(med.strength)
        med_strength_key = (med_strength or med.strength).strip().lower()
        if med_strength_key == target_strength_key:
            exact_matches.append(med)

    return target, exact_matches
