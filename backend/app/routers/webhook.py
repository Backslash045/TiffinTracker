import logging
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import PlainTextResponse
from sqlmodel import Session
from app.config import settings
from app.database import get_session
from app.schemas import WebhookActionResult, WebhookSimulateRequest
from app.services.dashboard_service import get_package_config, get_remaining_meals
from app.services.whatsapp_client import send_whatsapp_message
from app.services.whatsapp_parser import process_whatsapp_command

logger = logging.getLogger(__name__)
router = APIRouter(tags=["whatsapp"])


@router.get("/webhook/whatsapp")
def verify_whatsapp_webhook(
    hub_mode: str = Query(default="", alias="hub.mode"),
    hub_verify_token: str = Query(default="", alias="hub.verify_token"),
    hub_challenge: str = Query(default="", alias="hub.challenge"),
) -> Response:
    if hub_mode == "subscribe" and hub_verify_token == settings.VERIFY_TOKEN:
        return PlainTextResponse(content=hub_challenge, status_code=status.HTTP_200_OK)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verification token mismatch.")


def _normalize_phone(phone: str) -> str:
    return "".join(ch for ch in phone if ch.isdigit())


@router.post("/webhook/whatsapp", response_model=WebhookActionResult)
async def receive_whatsapp_webhook(
    request: Request,
    session: Session = Depends(get_session),
) -> WebhookActionResult:
    payload: dict[str, Any] = await request.json()

    # Extract message from Meta Cloud API webhook envelope
    sender = ""
    text_body = ""
    try:
        entries = payload.get("entry", [])
        changes = entries[0].get("changes", []) if entries else []
        value = changes[0].get("value", {}) if changes else {}
        messages = value.get("messages", [])
        if not messages:
            # Delivery/read status callbacks have no "messages" array
            return WebhookActionResult(
                status="ignored",
                reply="No incoming user message in payload.",
                remaining_meals=get_remaining_meals(session),
            )
        msg = messages[0]
        sender = str(msg.get("from", ""))
        msg_type = msg.get("type")
        if msg_type == "text":
            text_body = str(msg.get("text", {}).get("body", ""))
        elif msg_type == "button":
            text_body = str(msg.get("button", {}).get("text", ""))
        elif msg_type == "interactive":
            interactive = msg.get("interactive", {})
            if interactive.get("type") == "button_reply":
                btn_reply = interactive.get("button_reply", {})
                text_body = str(btn_reply.get("id") or btn_reply.get("title") or "")
            elif interactive.get("type") == "list_reply":
                list_reply = interactive.get("list_reply", {})
                text_body = str(list_reply.get("id") or list_reply.get("title") or "")
    except (IndexError, KeyError, TypeError) as exc:
        logger.warning("Malformed WhatsApp payload: %s", exc)
        return WebhookActionResult(
            status="ignored",
            reply="Malformed WhatsApp payload.",
            remaining_meals=get_remaining_meals(session),
        )

    if not text_body.strip():
        return WebhookActionResult(
            status="ignored",
            reply="Unsupported or empty message type.",
            remaining_meals=get_remaining_meals(session),
        )

    if settings.ALLOWED_PHONE_NUMBER:
        allowed = _normalize_phone(settings.ALLOWED_PHONE_NUMBER)
        incoming = _normalize_phone(sender)
        if allowed and incoming != allowed:
            logger.warning("Rejected WhatsApp message from unauthorized sender: %s", sender)
            return WebhookActionResult(
                status="unauthorized",
                reply="Unauthorized sender.",
                remaining_meals=get_remaining_meals(session),
            )

    if sender:
        pkg = get_package_config(session)
        if pkg.whatsapp_phone != sender:
            pkg.whatsapp_phone = sender
            session.add(pkg)
            session.commit()

    result = process_whatsapp_command(session, text_body)
    if sender and result.reply:
        result.whatsapp_sent = await send_whatsapp_message(sender, result.reply)
    return result


@router.post("/api/webhook/simulate", response_model=WebhookActionResult)
def simulate_whatsapp_message(
    payload: WebhookSimulateRequest,
    session: Session = Depends(get_session),
) -> WebhookActionResult:
    """Local simulator endpoint for testing WhatsApp natural text commands without Meta credentials."""
    return process_whatsapp_command(session, payload.message)
