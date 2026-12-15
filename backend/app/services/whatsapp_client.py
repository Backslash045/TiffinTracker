import logging
from typing import Optional
import httpx
from app.config import settings

logger = logging.getLogger(__name__)


async def _post_whatsapp(payload: dict) -> tuple[bool, Optional[str]]:
    token = settings.WHATSAPP_TOKEN.strip()
    phone_id = settings.PHONE_NUMBER_ID.strip()
    url = f"https://graph.facebook.com/v21.0/{phone_id}/messages"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            if response.status_code >= 400:
                err = f"WhatsApp API error ({response.status_code}): {response.text}"
                logger.error(err)
                return False, err
            return True, None
    except Exception as exc:
        err = f"WhatsApp request exception: {type(exc).__name__}: {exc}"
        logger.exception(err)
        return False, err


async def send_whatsapp_message(to_phone: str, text: str) -> tuple[bool, Optional[str]]:
    """Send a plain text reply via Meta WhatsApp Cloud API."""
    if not settings.whatsapp_configured:
        logger.info("[WhatsApp Mock Reply -> %s]: %s", to_phone, text)
        return False, "WhatsApp credentials not configured"

    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "text",
        "text": {"body": text},
    }
    return await _post_whatsapp(payload)


async def send_whatsapp_buttons(
    to_phone: str,
    body_text: str,
    buttons: list[tuple[str, str]],
) -> tuple[bool, Optional[str]]:
    """Send an interactive quick-reply button message (max 3 buttons, 20-char titles)."""
    if not settings.whatsapp_configured:
        logger.info("[WhatsApp Mock Buttons -> %s]: %s | %s", to_phone, body_text, buttons)
        return False, "WhatsApp credentials not configured"

    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": body_text},
            "action": {
                "buttons": [
                    {
                        "type": "reply",
                        "reply": {"id": btn_id, "title": title[:20]},
                    }
                    for btn_id, title in buttons[:3]
                ]
            },
        },
    }
    return await _post_whatsapp(payload)
