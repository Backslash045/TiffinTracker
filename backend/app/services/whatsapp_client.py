import logging
import httpx
from app.config import settings

logger = logging.getLogger(__name__)


async def send_whatsapp_message(to_phone: str, text: str) -> bool:
    """Send a reply via Meta WhatsApp Cloud API. Returns True if sent, False if mocked/skipped."""
    if not settings.whatsapp_configured:
        logger.info("[WhatsApp Mock Reply -> %s]: %s", to_phone, text)
        return False

    url = f"https://graph.facebook.com/v21.0/{settings.PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "text",
        "text": {"body": text},
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(url, json=payload, headers=headers)
        if response.status_code >= 400:
            logger.error("WhatsApp API error (%s): %s", response.status_code, response.text)
            return False
        return True
