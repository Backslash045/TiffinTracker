import logging
from typing import Any
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response, status
from fastapi.responses import PlainTextResponse
from sqlmodel import Session
from app.config import settings
from app.database import get_session
from app.models import User
from app.schemas import WebhookActionResult, WebhookSimulateRequest
from app.services.auth_service import find_user_by_phone, get_current_user
from app.services.dashboard_service import get_package_config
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


@router.post("/webhook/whatsapp", response_model=WebhookActionResult)
def receive_whatsapp_webhook(
    payload: dict[str, Any] = Body(...),
    session: Session = Depends(get_session),
) -> WebhookActionResult:
    sender = ""
    text_body = ""
    incoming_phone_number_id = ""
    try:
        entries = payload.get("entry", [])
        changes = entries[0].get("changes", []) if entries else []
        value = changes[0].get("value", {}) if changes else {}
        metadata = value.get("metadata", {}) or {}
        incoming_phone_number_id = str(metadata.get("phone_number_id", "") or "")
        messages = value.get("messages", [])
        if not messages:
            return WebhookActionResult(
                status="ignored",
                reply="No incoming user message in payload.",
                remaining_meals=0,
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
    except (IndexError, KeyError, TypeError, AttributeError) as exc:
        logger.warning("Malformed WhatsApp payload: %s", exc)
        return WebhookActionResult(
            status="ignored",
            reply="Malformed WhatsApp payload.",
            remaining_meals=0,
        )

    if not text_body.strip():
        return WebhookActionResult(
            status="ignored",
            reply="Unsupported or empty message type.",
            remaining_meals=0,
        )

    try:
        user = find_user_by_phone(session, sender)
        if user and incoming_phone_number_id:
            pkg = get_package_config(session, user.id)  # type: ignore[arg-type]
            if pkg.whatsapp_phone_number_id != incoming_phone_number_id:
                pkg.whatsapp_phone_number_id = incoming_phone_number_id
                session.add(pkg)
                session.commit()
        result = process_whatsapp_command(session, user, text_body)
        if sender and result.reply:
            sent, err = send_whatsapp_message(
                sender,
                result.reply,
                phone_number_id=incoming_phone_number_id or None,
            )
            result.whatsapp_sent = sent
            result.whatsapp_error = err
        return result
    except BaseException as exc:
        logger.exception("Unhandled error in receive_whatsapp_webhook")
        return WebhookActionResult(
            status="error",
            reply="Temporary server error.",
            whatsapp_sent=False,
            whatsapp_error=f"{type(exc).__name__}: {exc}",
            remaining_meals=0,
        )


@router.post("/api/webhook/simulate", response_model=WebhookActionResult)
def simulate_whatsapp_message(
    payload: WebhookSimulateRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> WebhookActionResult:
    """Local simulator endpoint for testing WhatsApp commands as the logged-in user."""
    return process_whatsapp_command(session, current_user, payload.message)
