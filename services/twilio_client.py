import asyncio
import logging

from config import TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM

logger = logging.getLogger(__name__)

# Twilio client is heavyweight; create once per process
_client = None


def _get_client():
    global _client
    if _client is None:
        from twilio.rest import Client
        _client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
    return _client


def _send_sync(to: str, body: str, media_url: str = None):
    to_wa = f"whatsapp:{to}" if not to.startswith("whatsapp:") else to
    kwargs = {"from_": TWILIO_WHATSAPP_FROM, "to": to_wa, "body": body}
    if media_url:
        kwargs["media_url"] = [media_url]
    _get_client().messages.create(**kwargs)


async def send_message(phone: str, body: str):
    try:
        await asyncio.to_thread(_send_sync, phone, body)
    except Exception as e:
        logger.error("Twilio send failed to %s: %s", phone, e)


async def send_media_message(phone: str, body: str, media_url: str):
    try:
        await asyncio.to_thread(_send_sync, phone, body, media_url)
    except Exception as e:
        logger.error("Twilio media send failed to %s: %s", phone, e)
