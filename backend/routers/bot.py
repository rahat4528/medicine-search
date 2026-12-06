import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.limiter import limiter
from bot.telegram_bot import link_telegram_chat_by_token, send_telegram_message
from schemas.pharmacy import PingAnswerItem
from services.hold_service import respond_to_hold
from services.ping_service import answer_ping

router = APIRouter(prefix="/api/bot", tags=["telegram-bot"])


class TelegramUpdate(BaseModel):
    update_id: int | None = None
    message: dict | None = None
    callback_query: dict | None = None


@router.post("/webhook")
@limiter.limit("60/minute")
def telegram_webhook(
    request: Request,
    update: TelegramUpdate,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    del request
    secret = get_settings().telegram_webhook_secret.strip()
    if secret:
        if not x_telegram_bot_api_secret_token or not hmac.compare_digest(
            x_telegram_bot_api_secret_token, secret
        ):
            raise HTTPException(status_code=401, detail="Invalid Telegram webhook secret")

    if update.message:
        text = str(update.message.get("text") or "").strip()
        chat_id = (update.message.get("chat") or {}).get("id")
        if text.startswith("/start ") and isinstance(chat_id, int):
            raw_token = text.split(" ", 1)[1].strip()
            pharm = link_telegram_chat_by_token(db, chat_id, raw_token)
            if pharm:
                send_telegram_message(chat_id, f"Linked to {pharm.name}!")
                return {"status": "linked"}
            send_telegram_message(chat_id, "Invalid pharmacy token.")
            return {"status": "invalid_token"}

    if update.callback_query:
        data = str(update.callback_query.get("data") or "")
        parts = data.split(":")
        if len(parts) == 4 and parts[0] == "ping":
            ping_id = int(parts[1])
            med_id = int(parts[2])
            available = parts[3] == "yes"
            answer_ping(
                db,
                ping_id,
                [PingAnswerItem(medicine_id=med_id, available=available)],
            )
            return {"status": "ping_answered"}
        if len(parts) == 3 and parts[0] == "hold":
            hold_id = int(parts[1])
            decision = "accept" if parts[2] == "accept" else "decline"
            respond_to_hold(db, hold_id, decision=decision)
            return {"status": "hold_responded"}

    return {"status": "ignored"}
