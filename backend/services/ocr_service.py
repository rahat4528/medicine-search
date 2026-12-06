import io
import json
import logging
import re

import httpx
import pytesseract
from fastapi import HTTPException
from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError
from pytesseract import TesseractError, TesseractNotFoundError
from sqlalchemy.orm import Session

from app.config import get_settings
from schemas.medicine import MedicineOut
from schemas.ocr import PrescriptionScanResponse, ScanCandidateOut
from services.medicine_service import normalize

logger = logging.getLogger("medicine_search.ocr")

MAX_UPLOAD_BYTES = 8 * 1024 * 1024  # 8 MB
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
HONESTY_NOTICE = (
    "Handwritten prescriptions are unreliable for OCR. "
    "Please review and confirm every medicine below before searching."
)

# Lines clearly unrelated to medicine names (clinic headers, signatures, disclaimers)
_NON_MEDICINE_LINE_RE = re.compile(
    r"^(rx|dr\.?\s|doctor|patient|age|date|reg|clinic|hospital|notice|always\s+confirm|sample\s+only|\d+\+\d+\+\d+)$",
    re.IGNORECASE,
)
_ONLY_SIG_LINE_RE = re.compile(
    r"^\d+\s*\+\s*\d+\s*\+\s*\d+|^(after|before)\s+(meal|meals|breakfast|dinner|lunch)",
    re.IGNORECASE,
)
_HEADER_KEYWORDS = (
    "clinic",
    "hospital",
    "mbbs",
    "patient:",
    "sample prescription",
    "pharmacist",
    "notice:",
    "oushuth",
    "oushudh",
)


def validate_and_preprocess_image(image_bytes: bytes) -> Image.Image:
    """Validate image by magic bytes/content (not filename) and preprocess in memory."""
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image is empty")
    if len(image_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 8 MB limit")

    # Verify content format strictly via Pillow
    try:
        with Image.open(io.BytesIO(image_bytes)) as probe:
            img_format = (probe.format or "").upper()
            probe.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid image file. Only JPG, PNG, and WEBP images are allowed.",
        ) from exc

    if img_format not in ALLOWED_IMAGE_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image format '{img_format}'. Allowed: JPG, PNG, WEBP.",
        )

    # Re-open in memory for EXIF rotation, grayscale, denoise, and adaptive thresholding
    with Image.open(io.BytesIO(image_bytes)) as src:
        oriented = ImageOps.exif_transpose(src)
        gray = ImageOps.grayscale(oriented)

        # Upscale small prescriptions slightly to improve Tesseract accuracy
        if gray.width < 900:
            scale = max(1.5, 900 / max(1, gray.width))
            gray = gray.resize(
                (int(gray.width * scale), int(gray.height * scale)),
                Image.Resampling.LANCZOS,
            )

        denoised = gray.filter(ImageFilter.MedianFilter(size=3))
        contrasted = ImageOps.autocontrast(denoised)

        # Local adaptive threshold (compare pixel to blurred neighborhood)
        local_bg = contrasted.filter(ImageFilter.BoxBlur(radius=15))
        src_px = contrasted.load()
        bg_px = local_bg.load()
        out = Image.new("L", contrasted.size)
        out_px = out.load()
        width, height = contrasted.size
        for y in range(height):
            for x in range(width):
                val = src_px[x, y]
                bg = bg_px[x, y]
                out_px[x, y] = 0 if val < (bg - 12) and val < 200 else 255

        return out


def _run_tesseract(img: Image.Image) -> str:
    settings = get_settings()
    if settings.tesseract_cmd.strip():
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd.strip()

    langs = settings.ocr_languages.strip() or "eng+ben"
    try:
        return pytesseract.image_to_string(img, lang=langs, config="--psm 6")
    except TesseractError:
        # Fall back to English if 'ben' traineddata is absent on a local machine
        if langs != "eng":
            return pytesseract.image_to_string(img, lang="eng", config="--psm 6")
        raise


def _optional_llm_cleanup(lines: list[str]) -> tuple[list[str], bool]:
    settings = get_settings()
    if not (settings.llm_cleanup and settings.llm_api_key.strip()):
        return lines, False

    try:
        endpoint = f"{settings.llm_api_base_url.rstrip('/')}/chat/completions"
        prompt = (
            "Extract only medicine names with strengths/forms from these OCR lines as JSON array of strings. "
            "Do not invent medicines."
        )
        resp = httpx.post(
            endpoint,
            headers={"Authorization": f"Bearer {settings.llm_api_key.strip()}"},
            json={
                "model": settings.llm_model,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": json.dumps(lines)},
                ],
                "temperature": 0,
            },
            timeout=8.0,
        )
        if resp.status_code == 200:
            content = resp.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            if isinstance(parsed, list) and all(isinstance(x, str) for x in parsed):
                return [x.strip() for x in parsed if x.strip()], True
    except Exception:
        logger.warning("llm_cleanup_skipped")
    return lines, False


def _is_candidate_line(line: str) -> bool:
    s = line.strip()
    if len(s) < 3:
        return False
    low = s.lower()
    if _NON_MEDICINE_LINE_RE.match(low) or _ONLY_SIG_LINE_RE.search(low):
        return False
    if any(kw in low for kw in _HEADER_KEYWORDS):
        return False
    return any(ch.isalpha() for ch in s)


def scan_prescription_bytes(db: Session, image_bytes: bytes) -> PrescriptionScanResponse:
    """Process prescription image strictly in memory without persisting or logging content."""
    processed_img = validate_and_preprocess_image(image_bytes)

    try:
        raw_ocr_text = _run_tesseract(processed_img)
    except TesseractNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail="OCR engine (Tesseract) is not available on this host. Please type medicine names or run via Docker.",
        ) from exc

    raw_lines = [ln.strip() for ln in raw_ocr_text.splitlines() if _is_candidate_line(ln)]
    lines, llm_used = _optional_llm_cleanup(raw_lines)

    best_by_med_id: dict[int, ScanCandidateOut] = {}
    unmatched_candidates: list[ScanCandidateOut] = []

    for line in lines:
        matches = normalize(line, db, limit=1, min_score=65.0)
        if matches:
            med, score = matches[0]
            existing = best_by_med_id.get(med.id)
            if existing is None or score > existing.match_score:
                best_by_med_id[med.id] = ScanCandidateOut(
                    raw_text=line,
                    matched_medicine=MedicineOut.model_validate(med),
                    match_score=score,
                )
        else:
            unmatched_candidates.append(
                ScanCandidateOut(raw_text=line, matched_medicine=None, match_score=0.0)
            )

    candidates = sorted(
        best_by_med_id.values(),
        key=lambda c: -c.match_score,
    )
    # Include up to 3 unmatched lines only if nothing matched, so UI can show clear guidance
    if not candidates and unmatched_candidates:
        candidates = unmatched_candidates[:3]

    msg = None
    if not any(c.matched_medicine is not None for c in candidates):
        msg = "Could not confidently read any medicine names. Please type or edit the list manually."

    return PrescriptionScanResponse(
        candidates=candidates,
        honesty_notice=HONESTY_NOTICE,
        llm_cleanup_used=llm_used,
        message=msg,
    )
