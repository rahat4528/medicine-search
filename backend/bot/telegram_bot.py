import hashlib
import hmac
import logging

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from models import Medicine, Pharmacy, PharmacyStatus

logger = logging.getLogger("medicine_search.bot")


def _telegram_api_url(method: str) -> str | None:
    token = get_settings().telegram_bot_token.strip()
    if not token:
        return None
    return f"https://api.telegram.org/bot{token}/{method}"


def send_telegram_message(
    chat_id: int,
    text: str,
    reply_markup: dict | None = None,
) -> bool:
    """Send a Telegram message if TELEGRAM_BOT_TOKEN is configured. Safe no-op otherwise."""
    url = _telegram_api_url("sendMessage")
    if not url:
        return False

    payload: dict = {"chat_id": chat_id, "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup

    try:
        resp = httpx.post(url, json=payload, timeout=5.0)
        return resp.status_code == 200
    except Exception:
        logger.warning("telegram_send_failed", exc_info=True)
        return False


def send_ping_to_telegram(
    pharmacy: Pharmacy,
    ping_id: int,
    medicines: list[Medicine],
) -> bool:
    if not pharmacy.telegram_chat_id:
        return False

    med_lines = "\n".join(f"- {m.brand_name} ({m.strength})" for m in medicines)
    text = f"Oushudh Khoj Stock Check (#{ping_id}):\nDo you have:\n{med_lines}?"

    keyboard = []
    for m in medicines:
        keyboard.append(
            [
                {
                    "text": f"Yes: {m.brand_name}",
                    "callback_data": f"ping:{ping_id}:{m.id}:yes",
                },
                {
                    "text": f"No: {m.brand_name}",
                    "callback_data": f"ping:{ping_id}:{m.id}:no",
                },
            ]
        )

    return send_telegram_message(
        pharmacy.telegram_chat_id,
        text,
        reply_markup={"inline_keyboard": keyboard},
    )


def send_hold_to_telegram(
    pharmacy: Pharmacy,
    hold_id: int,
    patient_first_name: str,
    medicines: list[Medicine],
) -> bool:
    if not pharmacy.telegram_chat_id:
        return False

    med_list = ", ".join(f"{m.brand_name} {m.strength}" for m in medicines)
    text = (
        f"Hold Request #{hold_id} from {patient_first_name}:\n"
        f"{med_list}\nPlease confirm if you can hold this for 30 minutes."
    )
    keyboard = [
        [
            {"text": "Accept Hold", "callback_data": f"hold:{hold_id}:accept"},
            {"text": "Decline", "callback_data": f"hold:{hold_id}:decline"},
        ]
    ]
    return send_telegram_message(
        pharmacy.telegram_chat_id,
        text,
        reply_markup={"inline_keyboard": keyboard},
    )


def link_telegram_chat_by_token(db: Session, chat_id: int, raw_token: str) -> Pharmacy | None:
    candidate_hash = hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()
    pharmacies = db.execute(
        select(Pharmacy).where(Pharmacy.status == PharmacyStatus.approved)
    ).scalars().all()
    matched: Pharmacy | None = None
    for pharm in pharmacies:
        if hmac.compare_digest(pharm.dashboard_token_hash, candidate_hash):
            matched = pharm
    if matched is None:
        return None
    matched.telegram_chat_id = chat_id
    db.commit()
    db.refresh(matched)
    return matched
